import re
import os
import logging
from difflib import get_close_matches
from flask_login import current_user
from modals import get_db, MenuItem, CartItem, Order, OrderItem, InboxMessage, Rating, Reservation, User, TableInventory
from key_manager import KeyManager
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage

logger = logging.getLogger(__name__)

# socketio is injected by app.py at startup via set_socketio() to avoid a circular import.
_socketio = None


def set_socketio(sio):
    """Called once from app.py after the socketio instance is created."""
    global _socketio
    _socketio = sio


def _invoke_gemini(system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
    """
    Call Gemini, automatically cycling through all available API keys on
    rate-limit / quota errors (429 / resource_exhausted).  Raises only when
    every key in the pool has been tried and all failed.
    """
    km = KeyManager()
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

    last_exc: Exception | None = None
    for key in km.iter_keys():
        try:
            llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=key,
                temperature=temperature,
            )
            response = llm.invoke(messages)
            km.mark_success(key)          # remember the key that worked
            return response.content.strip()
        except Exception as e:
            err = str(e).lower()
            if any(t in err for t in ("429", "quota", "resource_exhausted", "rate")):
                logger.warning("_invoke_gemini: key index %d hit quota, trying next. (%s)", km._current_index, e)
                last_exc = e
                continue   # try next key
            raise          # non-quota error — surface immediately

    raise RuntimeError(
        f"All {km.key_count()} Gemini API key(s) exhausted. Last error: {last_exc}"
    )



def send_inbox_message(user_id, subject, message):
    """Helper to send an inbox message to a user."""
    InboxMessage.create(user_id=user_id, subject=subject, message=message)


def notify_admin_about_order(order):
    """Notify admins about a new order via Socket.IO."""
    if _socketio is not None:
        try:
            _socketio.emit('new_order', order.to_dict(), room='admins_room')
        except Exception as e:
            logger.warning("Failed to emit new_order: %s", e)
    else:
        logger.warning("notify_admin_about_order: socketio not initialised yet.")


def get_full_menu() -> str:
    """Returns the entire menu as a formatted string."""
    items = MenuItem.get_all()
    if not items:
        return "The menu is currently empty."
    return "Here is our menu:\n" + "\n".join(
        [f"- {item.name} (₹{item.price:.2f}): {item.description} ({item.diet}, {item.calories} cal)" for item in items]
    )


def search_menu(query: str) -> str:
    """Searches for menu items based on a query string."""
    query = query.lower().strip()

    # 1. Semantic Search (RAG)
    from agents.memory import AgentMemory
    memory = AgentMemory()
    semantic_matches = []
    try:
        results = memory.query_knowledge(query, n_results=5)
        for res in results:
            name = res['meta'].get('name')
            if name:
                item = MenuItem.get_by_name(name)
                if item and item.id not in [i.id for i in semantic_matches]:
                    semantic_matches.append(item)
    except Exception as e:
        logger.warning("Semantic search failed: %s", e)

    # 2. Keyword Search
    all_items = MenuItem.get_all()
    all_names = {item.name.lower(): item for item in all_items}
    keyword_matches = []

    for item in all_items:
        name_lower = (item.name or "").lower()
        desc_lower = (item.description or "").lower()
        ingredients_lower = (item.ingredients or "").lower()
        diet_lower = (item.diet or "").lower()
        category_lower = (item.category or "").lower()

        if (query in name_lower or query in desc_lower or query in ingredients_lower
                or query in diet_lower or query in category_lower):
            keyword_matches.append(item)

        if "spicy" in query:
            spicy_terms = ["chilli", "chili", "masala", "curry", "vindaloo", "schezwan", "peppercorn", "tikka", "hot"]
            if any(term in name_lower or term in desc_lower or term in ingredients_lower for term in spicy_terms):
                if item not in keyword_matches:
                    keyword_matches.append(item)

    # 3. Fuzzy Search
    fuzzy_matches = []
    if len(keyword_matches) < 3:
        matches = get_close_matches(query, all_names.keys(), n=5, cutoff=0.5)
        for m in matches:
            item = all_names[m]
            if item not in keyword_matches:
                fuzzy_matches.append(item)

    # 4. Combine & Deduplicate
    seen_ids = set()
    all_results = []
    for item in semantic_matches + keyword_matches + fuzzy_matches:
        if item.id not in seen_ids:
            seen_ids.add(item.id)
            all_results.append(item)

    if not all_results:
        return f"I couldn't find any items matching '{query}' on our menu."

    return "\n".join([
        f"- {item.name} (₹{item.price:.2f}): {item.description}. Ingredients: {item.ingredients}. Diet: {item.diet}. Category: {item.category}"
        for item in all_results
    ])


def get_nutritional_info(item_name: str) -> str:
    """Returns detailed nutritional info for a specific item."""
    item_name = item_name.lower().strip()
    all_items = {i.name.lower(): i for i in MenuItem.get_all()}
    matches = get_close_matches(item_name, all_items.keys(), n=1, cutoff=0.6)
    if not matches:
        return f"I couldn't find an item called '{item_name}'."
    item = all_items[matches[0]]
    return (f"{item.name} Nutrition:\n"
            f"- Calories: {item.calories}\n"
            f"- Protein: {item.protein}g\n"
            f"- Carbs: {item.carbs}g\n"
            f"- Fat: {item.fat}g\n"
            f"- Diet: {item.diet}\n"
            f"- Ingredients: {item.ingredients}")


def add_to_cart(item_name: str, quantity: int = 1, confirm_allergy: bool = False) -> str:
    """Adds an item to the user's cart."""
    if int(quantity) < 1 or int(quantity) > 100:
        return "❌ Quantity must be between 1 and 100."
    item_name = item_name.lower().strip()
    all_items = {i.name.lower(): i for i in MenuItem.get_all()}
    matches = get_close_matches(item_name, all_items.keys(), n=1, cutoff=0.6)
    if not matches:
        return f"I couldn't find '{item_name}' to add to your cart."

    real_item = all_items[matches[0]]

    # Allergy Check — read from user_profiles (the live source of truth) to avoid
    # the stale User.allergies field that never gets updated after registration.
    if not confirm_allergy:
        from db_helpers import _get_user_profile
        profile = _get_user_profile(current_user.id)
        allergies_str = profile.get("allergies", "") or current_user.allergies or ""
        if allergies_str:
            user_allergies = [a.strip().lower() for a in allergies_str.split(",") if a.strip()]
            item_ingredients = (real_item.ingredients or "").lower()
            detected_allergens = [allergen for allergen in user_allergies if allergen in item_ingredients]
            if detected_allergens:
                return f"WARNING: I cannot add {real_item.name} to your cart because it contains {', '.join(detected_allergens)}, which matches your allergy profile. Please confirm if you really want this."

    CartItem.upsert(current_user.id, real_item.name, quantity, real_item.price)
    # Notify frontend to refresh cart badge
    if _socketio is not None:
        try:
            _socketio.emit('cart_updated', {})
        except Exception as e:
            logger.warning("Failed to emit cart_updated: %s", e)
    return f"Added {quantity}x {real_item.name} to your cart."


def view_cart() -> str:
    """Returns the current user's cart contents."""
    cart_items = CartItem.get_by_user(current_user.id)
    if not cart_items:
        return "Your cart is empty."
    total = sum(item.quantity * item.unit_price for item in cart_items)
    lines = [f"- {item.quantity}x {item.item_name} (₹{item.quantity * item.unit_price:.2f})" for item in cart_items]
    return "Your Cart:\n" + "\n".join(lines) + f"\nTotal: ₹{total:.2f}"


def remove_from_cart(item_name: str) -> str:
    """Removes an item from the cart."""
    cart_items = CartItem.get_by_user(current_user.id)
    target = None
    for item in cart_items:
        if item_name.lower() in item.item_name.lower():
            target = item
            break
    if target:
        target.delete()
        if _socketio is not None:
            try:
                _socketio.emit('cart_updated', {})
            except Exception as e:
                logger.warning("Failed to emit cart_updated: %s", e)
        return f"Removed {target.item_name} from your cart."
    return f"Could not find {item_name} in your cart."


def update_user_profile(preferences: str = None, allergies: str = None) -> str:
    """Updates user preferences or allergies."""
    from db_helpers import _get_user_profile, _save_user_profile
    profile = _get_user_profile(current_user.id)
    if preferences:
        profile["preferences"] = preferences
    if allergies:
        profile["allergies"] = allergies
    _save_user_profile(current_user.id, profile)
    return "Profile updated successfully."


def learn_user_preference(preference: str) -> str:
    """Learns a new user preference."""
    if not preference:
        return "No preference provided."
    from db_helpers import _get_user_profile, _save_user_profile
    profile = _get_user_profile(current_user.id)
    current_prefs = profile.get("preferences", "")
    if preference.lower() in current_prefs.lower():
        return f"I already know you like {preference}."
    new_prefs = f"{current_prefs}, {preference}" if current_prefs else preference
    profile["preferences"] = new_prefs
    _save_user_profile(current_user.id, profile)
    return f"I've noted that you like {preference}."


def place_order() -> str:
    """Finalizes the order and clears the cart."""
    cart_items = CartItem.get_by_user(current_user.id)
    if not cart_items:
        return "Cannot place order: Cart is empty."

    total = sum(item.quantity * item.unit_price for item in cart_items)
    new_order = Order.create(user_id=current_user.id, total_price=total)

    for item in cart_items:
        OrderItem.create(order_id=new_order.id, item_name=item.item_name, quantity=item.quantity, unit_price=item.unit_price)

    CartItem.clear_by_user(current_user.id)

    bill_msg = f"Order #{new_order.id} confirmed. Total: ₹{total:.2f}"
    InboxMessage.create(user_id=current_user.id, subject="Order Confirmation", message=bill_msg)

    notify_admin_about_order(new_order)
    return f"Order #{new_order.id} placed successfully! Total: ₹{total:.2f}."


def get_cooking_tips(item_name: str) -> str:
    """Generate cooking tips for a menu item using Gemini and verified menu data."""
    item_name = item_name.lower().strip()
    all_items = {i.name.lower(): i for i in MenuItem.get_all()}
    matches = get_close_matches(item_name, all_items.keys(), n=1, cutoff=0.6)

    if not matches:
        return f"I couldn't find a dish called '{item_name}'."

    item = all_items[matches[0]]

    system_prompt = """You are a restaurant food assistant.
Give practical, concise cooking tips for the requested dish.
Use ONLY the menu information supplied by the application; do not invent
ingredients or claim that a technique is authentic unless the supplied data supports it.
Return 3-5 short bullet points. Mention dietary information only if useful.
This is a recommendation/explanation task, not a database operation."""

    user_prompt = f"""Dish: {item.name}
Description: {item.description or 'Not specified'}
Ingredients: {item.ingredients or 'Not specified'}
Diet: {item.diet or 'Not specified'}
Flavor profile: {item.flavor_profile or 'Not specified'}"""

    try:
        response = _invoke_gemini(system_prompt, user_prompt, temperature=0.3)
        return f"Cooking Tips for {item.name}:\n{response}"
    except Exception as e:
        logger.warning("LLM cooking tips failed: %s", e)
        return (
            f"Cooking Tips for {item.name}:\n"
            f"- Main ingredients: {item.ingredients or 'Not specified'}\n"
            f"- Diet type: {item.diet or 'Not specified'}\n"
            "- Follow the preparation method recommended by the restaurant."
        )


def submit_rating(item_name: str, rating: int, comment: str = "") -> str:
    """Submits a rating (1-5) for a dish."""
    if not 1 <= rating <= 5:
        return "Rating must be between 1 and 5 stars."
    item_name = item_name.lower().strip()
    all_items = {i.name.lower(): i for i in MenuItem.get_all()}
    matches = get_close_matches(item_name, all_items.keys(), n=1, cutoff=0.6)
    if not matches:
        return f"I couldn't find a dish called '{item_name}'."
    real_item = all_items[matches[0]]
    Rating.upsert(current_user.id, real_item.id, rating)
    if comment:
        feedback_msg = f"Rating for {real_item.name}: {'⭐' * rating} ({rating}/5)\nComment: {comment}"
        InboxMessage.create(user_id=current_user.id, subject=f"Feedback Submitted: {real_item.name}", message=feedback_msg)
    return f"Thank you! Your {rating}-star rating for {real_item.name} has been recorded."


def get_item_ratings(item_name: str) -> str:
    """Return actual database rating statistics for a menu item."""
    from modals import Rating
    item_name = (item_name or "").strip()
    item = MenuItem.find_ilike(item_name)
    if not item:
        return f"I couldn't find a dish called '{item_name}'."
    ratings = Rating.get_by_item(item.id)
    if not ratings:
        return f"{item.name} has no ratings yet."
    values = [r.rating for r in ratings if 1 <= r.rating <= 5]
    avg = sum(values) / len(values)
    distribution = {str(n): sum(1 for v in values if v == n) for n in range(1, 6)}
    return f"{item.name}: {avg:.1f}/5 from {len(values)} rating(s). Distribution: {distribution}."


def get_pairings(item_name: str) -> str:
    """Returns drink pairings for a dish using LLM and available beverages."""
    item_name = item_name.lower().strip()
    all_items = {i.name.lower(): i for i in MenuItem.get_all()}
    matches = get_close_matches(item_name, all_items.keys(), n=1, cutoff=0.6)
    if not matches:
        return f"I couldn't find a dish called '{item_name}'."
    item = all_items[matches[0]]
    import re as _re
    beverages = [i for i in MenuItem.get_all({"category": _re.compile("^beverages?$", _re.IGNORECASE)})]

    if not beverages:
        name = item.name.lower()
        desc_lower = (item.description or "").lower()
        if "spicy" in desc_lower or "vindaloo" in name:
            return f"Pairing for {item.name}: A sweet Mango Lassi helps cool the spice."
        elif "creamy" in desc_lower or "makhani" in name:
            return f"Pairing for {item.name}: A cold Kingfisher beer or refreshing soda cuts through the richness."
        else:
            return f"Pairing for {item.name}: A refreshing Masala Lemonade or Sparkling Water is always a good choice."

    bev_list = "\n".join(
        [f"- {b.name}: {b.description} (Flavor: {b.flavor_profile})" for b in beverages]
    )
    system_msg = """You are a professional restaurant sommelier specializing in Indian cuisine pairings.
Given a dish and ONLY the available beverages in our menu, recommend the most harmonious pairing:
- Spicy / fiery dishes (like Biryani, Tikka, Rogan Josh, Fish Fry) pair best with cooling yogurt drinks like Mango Lassi or Sweet Lassi to tame the heat.
- Rich & buttery gravies (like Butter Chicken, Dal Makhani, Malai Kofta) pair well with Salted Lassi (tangy digestive) or Fresh Lime Soda to cut through richness.
- Tandoori starters & savory fried snacks (like Samosa Plate, Kebab, Pakora) pair wonderfully with Fresh Lime Soda or aromatic Masala Chai.
- Desserts (Gulab Jamun, Ras Malai, Kulfi) pair wonderfully with a warm cup of Masala Chai.
Do not default to the same drink for every dish. Pick the beverage that genuinely balances the specific flavors, spices, and texture of the dish.
Keep the response concise (1-2 sentences): name the beverage in bold and give a brief culinary reason why it complements the dish."""
    user_msg = (
        f"Dish: {item.name}\n"
        f"Description: {item.description}\n"
        f"Flavor Profile: {item.flavor_profile}\n"
        f"Category: {item.category}\n\n"
        f"Available Beverages:\n{bev_list}"
    )

    try:
        response = _invoke_gemini(system_msg, user_msg, temperature=0.7)
        return f"🍷 Sommelier Recommendation for {item.name}: {response}"
    except Exception as e:
        logger.warning("LLM pairing failed: %s", e)
        import random
        # Use already-fetched beverages list; re-query if empty
        fallback_bevs = beverages
        if not fallback_bevs:
            fallback_bevs = [i for i in MenuItem.get_all({"category": _re.compile("^beverages?$", _re.IGNORECASE)})]
        if fallback_bevs:
            name_lower = (item.name or "").lower()
            desc_lower = (item.description or "").lower()
            flavor_lower = (item.flavor_profile or "").lower()
            cat_lower = (item.category or "").lower()
            bev_map = {b.name.lower(): b for b in fallback_bevs}

            chosen = None
            if "dessert" in cat_lower or "sweet" in flavor_lower:
                chosen = bev_map.get("masala chai")
            elif "spicy" in desc_lower or "spicy" in flavor_lower or any(w in name_lower for w in ["biryani", "rogan", "kadai", "tikka", "fry", "kebab"]):
                chosen = random.choice([b for b in [bev_map.get("mango lassi"), bev_map.get("sweet lassi")] if b] or fallback_bevs)
            elif "creamy" in desc_lower or any(w in name_lower for w in ["makhani", "butter", "kofta", "shahi", "paneer"]):
                chosen = random.choice([b for b in [bev_map.get("salted lassi"), bev_map.get("fresh lime soda")] if b] or fallback_bevs)
            elif any(w in name_lower for w in ["samosa", "roti", "naan", "bhalla"]):
                chosen = random.choice([b for b in [bev_map.get("masala chai"), bev_map.get("fresh lime soda")] if b] or fallback_bevs)
            
            if not chosen:
                chosen = random.choice(fallback_bevs)

            reason = chosen.description or f"a delightful complement to {item.name}"
            return f"🍷 Sommelier Pick for {item.name}: We recommend our **{chosen.name}** — {reason}."
        return f"🍷 We recommend pairing {item.name} with a refreshing Mango Lassi or Masala Chai."


def check_table_availability(date: str, time: str, table_type: str = None) -> str:
    """Check which tables are available at a specific date and time."""
    all_table_keys = ['intimate', 'small', 'family', 'large', 'banquet']
    inventory = {ti.table_type: ti.total_quantity for ti in TableInventory.get_all()}
    for k in all_table_keys:
        if k not in inventory:
            inventory[k] = 5

    availability_info = []
    for k in all_table_keys:
        total = inventory[k]
        used = Reservation.count_confirmed(k, date, time)
        remaining = max(0, total - used)
        availability_info.append({'type': k, 'total': total, 'used': used, 'remaining': remaining, 'status': 'AVAILABLE' if remaining > 0 else 'FULL'})

    if table_type:
        table_type = table_type.lower()
        info = next((i for i in availability_info if i['type'] == table_type), None)
        if info:
            if info['remaining'] > 0:
                return f"✅ {table_type.title()} Table is AVAILABLE. {info['remaining']} of {info['total']} tables remaining for {date} at {time}."
            else:
                return f"❌ {table_type.title()} Table is FULLY BOOKED for {date} at {time}."
        else:
            return f"Invalid table type. Choose from: {', '.join(all_table_keys)}"

    result = f"📅 Table Availability for {date} at {time}:\n\n"
    for i in availability_info:
        status_icon = "✅" if i['remaining'] > 0 else "❌"
        result += f"{status_icon} {i['type'].title()}: {i['remaining']}/{i['total']} available\n"
    return result


def get_reservation_quote(table_type: str, party_size: int, table_quantity: int = 1,
                          seating_preference: str = "indoor", occasion_type: str = "none") -> dict:
    """Returns the estimated cost for a reservation."""
    from pricing import calc_reservation_cost, TABLE_CAPACITY
    tt = (table_type or 'small').lower()
    max_cap = TABLE_CAPACITY.get(tt, 4) * table_quantity
    if party_size > max_cap:
        return {"error": f"A {tt} table seats up to {TABLE_CAPACITY.get(tt, 4)} guests. "
                         f"Requested {party_size} for {table_quantity} table(s) (max {max_cap})."}
    cost = calc_reservation_cost(
        table_type=tt,
        table_quantity=table_quantity,
        seating_preference=seating_preference,
        occasion_type=occasion_type,
    )
    return {
        "base_cost":    cost['base_cost'],
        "extras_cost":  cost['extras_cost'],
        "bulk_discount": cost['bulk_discount'],
        "total_quote":  cost['total_cost'],
        "currency":     "INR",
        "breakdown":    f"Table: ₹{cost['base_cost']}, Extras: ₹{cost['extras_cost']}, Discount: -₹{cost['bulk_discount']}",
    }


def book_table(table_type: str, party_size: int, date: str, time: str,
               seating_preference: str = "indoor", occasion_type: str = "none",
               special_requests: str = "", table_quantity: int = 1,
               discount_code: str = None, total_cost: float = None) -> str:
    """Create a new table reservation if available."""
    import string, random
    if not current_user or not current_user.is_authenticated:
        return "❌ Error: You must be logged in to make a reservation."

    user_id = current_user.id

    # Check availability
    inv_item = TableInventory.get_by_type(table_type.lower())
    total_tables = inv_item.total_quantity if inv_item else 5
    existing_count = Reservation.count_confirmed(table_type.lower(), date, time)

    if existing_count + table_quantity > total_tables:
        remaining = max(0, total_tables - existing_count)
        if remaining == 0:
            return f"❌ {table_type.title()} Table is fully booked for {date} at {time}."
        else:
            return f"❌ Only {remaining} {table_type} table(s) available for {date} at {time}, but you requested {table_quantity}."

    # Discount code check
    if discount_code:
        discount_code = discount_code.upper().strip()
        valid_codes = ['FIRST10', 'BULK20', 'VIP25']
        if discount_code not in valid_codes:
            return f"❌ Invalid discount code: {discount_code}"
        used_before = Reservation.find_by_discount_code_and_user(user_id, discount_code)
        if used_before:
            return f"❌ The discount code '{discount_code}' can only be used once."

    # Calculate cost if not provided
    if total_cost is None:
        from pricing import calc_reservation_cost
        cost = calc_reservation_cost(
            table_type=table_type.lower(),
            table_quantity=table_quantity,
            seating_preference=seating_preference,
            occasion_type=occasion_type,
            discount_code=discount_code,
        )
        total_cost = cost['total_cost']

    confirmation_code = 'RES-' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    reservation = Reservation.create(
        user_id=user_id,
        table_type=table_type.lower(),
        table_quantity=table_quantity,
        party_size=party_size,
        reservation_date=date,
        reservation_time=time,
        seating_preference=seating_preference.lower(),
        occasion_type=occasion_type.lower(),
        special_requests=special_requests,
        total_cost=total_cost,
        discount_code=discount_code,
        status='confirmed',
        confirmation_code=confirmation_code
    )

    user = User.get_by_id(user_id)
    if user:
        message = f"""🎉 TABLE RESERVATION CONFIRMED!

Confirmation Code: {confirmation_code}

📅 Date: {date}
🕐 Time: {time}
🪑 Table: {table_type.title()} x {table_quantity}
👥 Party Size: {party_size} {'person' if party_size == 1 else 'people'}
📍 Seating: {seating_preference.title()}
"""
        if occasion_type != 'none':
            message += f"🎉 Occasion: {occasion_type.title()} Package\n"
        if special_requests:
            message += f"\n📝 Special Requests: {special_requests}\n"
        message += f"\n💰 Total Cost: ₹{int(total_cost)}\n\nWe look forward to serving you!"
        InboxMessage.create(user_id=user.id, subject="Table Reservation Confirmed", message=message)

    return f"✅ Reservation confirmed! Confirmation code: {confirmation_code}. Total cost: ₹{int(total_cost)}. Details sent to inbox."


def add_menu_item(name: str, price: float, category: str, diet: str, description: str,
                  ingredients: str, **kwargs) -> str:
    """Add a new menu item. ADMIN ONLY."""
    if not current_user or current_user.role != 'admin':
        return "❌ Access denied. Only administrators can add menu items."
    existing = MenuItem.get_by_name(name)
    if existing:
        return f"❌ Menu item '{name}' already exists."
    MenuItem.create(
        name=name, price=price, category=category.lower(), diet=diet.lower(),
        description=description, ingredients=ingredients,
        calories=kwargs.get('calories', 0.0), protein=kwargs.get('protein', 0.0),
        carbs=kwargs.get('carbs', 0.0), fat=kwargs.get('fat', 0.0),
        flavor_profile=kwargs.get('flavor_profile', ''), image_url=kwargs.get('image_url', '')
    )
    return f"✅ Successfully added '{name}' to the menu! Price: ₹{price}, Category: {category}, Diet: {diet}"


def delete_menu_item(item_name: str = None, item_id: int = None) -> str:
    """Delete a menu item by name or ID. ADMIN ONLY."""
    if not current_user or current_user.role != 'admin':
        return "❌ Access denied. Only administrators can delete menu items."
    if item_id:
        item = MenuItem.get_by_id(str(item_id))
    elif item_name:
        item = MenuItem.get_by_name(item_name)
    else:
        return "❌ Please provide either item_name or item_id"
    if not item:
        return f"❌ Menu item not found: {item_name or f'ID {item_id}'}"
    name_deleted = item.name
    item.delete()
    return f"✅ Successfully deleted '{name_deleted}' from the menu."


def get_user_favorites() -> str:
    """Retrieve the current user's favorite dishes."""
    if not current_user or not current_user.is_authenticated:
        return "You are not currently logged in, so I can't see your favorites."
    try:
        from modals import Favorite
        favorites = Favorite.get_by_user(current_user.id)
        if not favorites:
            return "You haven't added any dishes to your favorites yet! ❤️ Click the heart icon on the menu to save items you like."
        items = []
        for fav in favorites:
            item = MenuItem.get_by_id(fav.item_id)
            if item:
                items.append(f"• {item.name} ({item.category})")
        summary = "Based on your favorites, you really like:\n" + "\n".join(items)
        summary += "\n\nWould you like me to recommend something similar or add one of these to your cart?"
        return summary
    except Exception as e:
        return f"Error retrieving favorites: {str(e)}"
