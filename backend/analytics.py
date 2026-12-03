"""
analytics.py - Data analysis and visualization service for DineSmartAI Admin.
Uses PyMongo for aggregations, and Matplotlib/Seaborn for data visualization.
"""

import io
import base64
from datetime import datetime, timedelta, date
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server generation
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
try:
    import seaborn as sns
except ImportError:
    sns = None
import numpy as np
from modals import get_db, _oid

# Color palette for modern dark cyber/neon theme
DARK_BG = '#0b0f19'
PANEL_BG = '#131c31'
TEXT_COLOR = '#e2e8f0'
MUTED_TEXT = '#94a3b8'
GRID_COLOR = '#1e293b'
ACCENT_CYAN = '#00f3ff'
ACCENT_PURPLE = '#b026ff'
ACCENT_GREEN = '#39ff14'
ACCENT_PINK = '#ff3b7f'
ACCENT_ORANGE = '#ff9100'
ACCENT_GOLD = '#ffd700'

PALETTE = [ACCENT_CYAN, ACCENT_PURPLE, ACCENT_PINK, ACCENT_GREEN, ACCENT_ORANGE, ACCENT_GOLD, '#38bdf8', '#a855f7']


def _apply_dark_style(fig, ax):
    """Applies a consistent sleek dark aesthetic to matplotlib axes."""
    fig.patch.set_facecolor(DARK_BG)
    if isinstance(ax, np.ndarray):
        axes = ax.flatten()
    elif isinstance(ax, (list, tuple)):
        axes = ax
    else:
        axes = [ax]

    for a in axes:
        a.set_facecolor(PANEL_BG)
        a.tick_params(colors=MUTED_TEXT, which='both', labelsize=9)
        a.xaxis.label.set_color(TEXT_COLOR)
        a.yaxis.label.set_color(TEXT_COLOR)
        a.title.set_color(TEXT_COLOR)
        for spine in a.spines.values():
            spine.set_color('#334155')
            spine.set_linewidth(0.8)
        a.grid(True, linestyle='--', alpha=0.3, color=GRID_COLOR)


def _fig_to_base64_and_bytes(fig):
    """Converts a matplotlib figure to base64 data URI and raw bytes buffer."""
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format='png', dpi=130, facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    img_bytes = buf.getvalue()
    b64_str = f"data:image/png;base64,{base64.b64encode(img_bytes).decode('utf-8')}"
    return b64_str, img_bytes


# ===========================================================================
# 1. CORE DATA AGGREGATION
# ===========================================================================

def get_analytics_data(target_date=None, days_range=30):
    """
    Computes all analytical summaries from MongoDB:
    - KPIs (Revenue, Bookings, Orders, Customers, AOV)
    - Top dishes & category breakdown
    - Daily sales & booking trends
    - Specific date hourly velocity (if target_date provided or defaulted)
    - Customer growth stats
    """
    db = get_db()
    if db is None:
        return {"error": "Database connection not initialized"}

    # Fetch all records
    orders = list(db.orders.find())
    order_items = list(db.order_items.find())
    reservations = list(db.reservations.find())
    users = list(db.users.find())
    menu_items = {str(m["_id"]): m for m in db.menu_items.find()}

    # --- KPI: Customers ---
    total_customers = sum(1 for u in users if u.get("role") != "admin")
    total_users = len(users)

    # --- KPI: Orders & Revenue ---
    total_orders = len(orders)
    total_order_revenue = 0.0
    orders_by_status = defaultdict(int)
    daily_order_revenue = defaultdict(float)
    daily_order_counts = defaultdict(int)
    hourly_orders_map = defaultdict(lambda: {"revenue": 0.0, "count": 0})

    for o in orders:
        price = float(o.get("total_price", 0.0) or 0.0)
        total_order_revenue += price
        status = o.get("status", "pending")
        orders_by_status[status] += 1

        ts = o.get("timestamp")
        if isinstance(ts, str):
            try:
                ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except Exception:
                ts = None
        
        if isinstance(ts, datetime):
            d_str = ts.strftime("%Y-%m-%d")
            daily_order_revenue[d_str] += price
            daily_order_counts[d_str] += 1

            # Check if matching target_date
            if target_date and d_str == target_date:
                hourly_orders_map[ts.hour]["revenue"] += price
                hourly_orders_map[ts.hour]["count"] += 1
            elif not target_date:
                # also record for general hour analysis
                hourly_orders_map[ts.hour]["revenue"] += price
                hourly_orders_map[ts.hour]["count"] += 1

    # --- KPI: Reservations ---
    total_bookings = len(reservations)
    booking_revenue = 0.0
    reservations_by_status = defaultdict(int)
    daily_booking_counts = defaultdict(int)
    daily_booking_revenue = defaultdict(float)
    table_type_distribution = defaultdict(int)
    occasion_distribution = defaultdict(int)
    hourly_bookings_map = defaultdict(lambda: {"revenue": 0.0, "count": 0})

    for r in reservations:
        st = r.get("status", "confirmed").lower()
        reservations_by_status[st] += 1
        
        cost = float(r.get("total_cost", 0.0) or 0.0)
        booking_revenue += cost
        
        tt = r.get("table_type", "standard")
        table_type_distribution[tt] += 1

        occ = r.get("occasion_type", "none")
        if occ and occ != "none":
            occasion_distribution[occ] += 1

        # Date and time of reservation
        r_date = r.get("reservation_date")
        r_time = r.get("reservation_time")
        if r_date:
            daily_booking_counts[r_date] += 1
            daily_booking_revenue[r_date] += cost

            # Parse hour for reservation slot
            r_hour = None
            if r_time and isinstance(r_time, str):
                try:
                    time_clean = r_time.strip().lower()
                    if ":" in time_clean:
                        parts = time_clean.split(":")
                        h_val = int(parts[0].strip())
                        if "pm" in time_clean and h_val < 12:
                            h_val += 12
                        elif "am" in time_clean and h_val == 12:
                            h_val = 0
                        if 0 <= h_val <= 23:
                            r_hour = h_val
                except Exception:
                    r_hour = None

            if r_hour is not None:
                if target_date and r_date == target_date:
                    hourly_bookings_map[r_hour]["revenue"] += cost
                    hourly_bookings_map[r_hour]["count"] += 1
                elif not target_date:
                    hourly_bookings_map[r_hour]["revenue"] += cost
                    hourly_bookings_map[r_hour]["count"] += 1

    total_combined_revenue = total_order_revenue + booking_revenue
    avg_order_value = (total_order_revenue / total_orders) if total_orders > 0 else 0.0

    # --- Most Ordered Dishes ---
    dish_stats = defaultdict(lambda: {"count": 0, "quantity": 0, "revenue": 0.0, "category": "General"})
    for item in order_items:
        name = item.get("item_name", "Unknown Item")
        qty = int(item.get("quantity", 1) or 1)
        unit_p = float(item.get("unit_price", 0.0) or 0.0)
        dish_stats[name]["count"] += 1
        dish_stats[name]["quantity"] += qty
        dish_stats[name]["revenue"] += (qty * unit_p)

    # Attach categories if found in menu_items
    for dish_name, stat in dish_stats.items():
        matched = next((m for m in menu_items.values() if m.get("name", "").strip().lower() == dish_name.strip().lower()), None)
        if matched:
            stat["category"] = matched.get("category", "General")

    top_dishes = [
        {
            "name": name,
            "quantity": data["quantity"],
            "orders_count": data["count"],
            "revenue": round(data["revenue"], 2),
            "category": data["category"]
        }
        for name, data in sorted(dish_stats.items(), key=lambda x: (x[1]["quantity"], x[1]["revenue"]), reverse=True)
    ]

    # --- Category Breakdown ---
    category_revenue = defaultdict(float)
    category_quantities = defaultdict(int)
    for td in top_dishes:
        cat = td["category"] or "Other"
        category_revenue[cat] += td["revenue"]
        category_quantities[cat] += td["quantity"]

    # --- Daily Trend Series (Combined timeline) ---
    all_dates = sorted(set(list(daily_order_revenue.keys()) + list(daily_booking_counts.keys())))
    daily_trends = []
    for d in all_dates:
        daily_trends.append({
            "date": d,
            "order_revenue": round(daily_order_revenue[d], 2),
            "booking_revenue": round(daily_booking_revenue[d], 2),
            "total_revenue": round(daily_order_revenue[d] + daily_booking_revenue[d], 2),
            "order_count": daily_order_counts[d],
            "booking_count": daily_booking_counts[d]
        })

    # --- Customer Registration Trend ---
    customer_signups_by_date = defaultdict(int)
    for u in users:
        cat = u.get("created_at")
        if isinstance(cat, datetime):
            customer_signups_by_date[cat.strftime("%Y-%m-%d")] += 1
        elif isinstance(cat, str):
            customer_signups_by_date[cat[:10]] += 1

    # --- Hourly breakdown for target_date (both food orders & table reservations) ---
    hourly_breakdown = []
    for h in range(24):
        o_data = hourly_orders_map[h]
        b_data = hourly_bookings_map[h]
        hourly_breakdown.append({
            "hour": f"{h:02d}:00",
            "hour_num": h,
            "order_revenue": round(o_data["revenue"], 2),
            "booking_revenue": round(b_data["revenue"], 2),
            "revenue": round(o_data["revenue"] + b_data["revenue"], 2),
            "orders": o_data["count"],
            "bookings": b_data["count"],
            "total_activity": o_data["count"] + b_data["count"]
        })

    return {
        "kpis": {
            "total_revenue": round(total_combined_revenue, 2),
            "order_revenue": round(total_order_revenue, 2),
            "booking_revenue": round(booking_revenue, 2),
            "total_orders": total_orders,
            "total_bookings": total_bookings,
            "confirmed_bookings": reservations_by_status.get("confirmed", 0),
            "cancelled_bookings": reservations_by_status.get("cancelled", 0),
            "completed_bookings": reservations_by_status.get("completed", 0),
            "total_customers": total_customers,
            "total_users": total_users,
            "average_order_value": round(avg_order_value, 2),
            "orders_by_status": dict(orders_by_status),
            "reservations_by_status": dict(reservations_by_status)
        },
        "target_date": target_date,
        "hourly_breakdown": hourly_breakdown,
        "top_dishes": top_dishes[:10],
        "category_breakdown": [
            {"category": k, "revenue": round(v, 2), "quantity": category_quantities[k]}
            for k, v in sorted(category_revenue.items(), key=lambda x: x[1], reverse=True)
        ],
        "table_types": dict(table_type_distribution),
        "occasions": dict(occasion_distribution),
        "daily_trends": daily_trends,
        "customer_signups_by_date": dict(customer_signups_by_date),
    }


# ===========================================================================
# 2. MATPLOTLIB / SEABORN VISUALIZATION GENERATORS
# ===========================================================================

def generate_sales_chart(date_str=None, chart_type='bar'):
    """
    Generates high-resolution Sales Chart.
    chart_type: 'bar' | 'line' | 'area' | 'scatter' | 'pie' | 'donut'
    - If date_str is provided: Hourly Sales & Order Velocity for that particular day.
    - If date_str is None or empty: Multi-day Sales & Booking Revenue Trend.
    Returns (base64_data_uri, raw_bytes).
    """
    data = get_analytics_data(target_date=date_str)
    chart_type = (chart_type or 'bar').lower()

    if date_str:
        hourly = data["hourly_breakdown"]
        hours = [h["hour"] for h in hourly]
        order_rev = np.array([h.get("order_revenue", h.get("revenue", 0.0)) for h in hourly])
        booking_rev = np.array([h.get("booking_revenue", 0.0) for h in hourly])
        total_rev = np.array([h.get("revenue", 0.0) for h in hourly])
        orders = [h["orders"] for h in hourly]
        bookings = [h.get("bookings", 0) for h in hourly]
        x = np.arange(len(hours))
        title = f'Hourly Food Sales & Table Reservations: {date_str}'

        if chart_type in ('pie', 'donut'):
            total_food = float(sum(order_rev))
            total_tables = float(sum(booking_rev))
            labels = ['Food Orders (₹)', 'Table Bookings (₹)']
            values = [total_food, total_tables]
            if sum(values) == 0:
                values = [1, 0]
            fig, ax = plt.subplots(figsize=(8, 6), dpi=130)
            _apply_dark_style(fig, ax)
            wedge_props = {'linewidth': 2, 'edgecolor': DARK_BG}
            if chart_type == 'donut':
                wedge_props['width'] = 0.55
            wedges, texts, autotexts = ax.pie(
                values, labels=labels, autopct='%1.1f%%',
                colors=[ACCENT_CYAN, ACCENT_PURPLE], startangle=140,
                wedgeprops=wedge_props, pctdistance=0.8
            )
            for t in texts: t.set_color(TEXT_COLOR); t.set_fontsize(10)
            for at in autotexts: at.set_color('#ffffff'); at.set_fontsize(10); at.set_fontweight('bold')
            ax.set_title(f'Revenue Split (Food vs Tables): {date_str}', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
            return _fig_to_base64_and_bytes(fig)

        fig, ax1 = plt.subplots(figsize=(10, 4.5), dpi=130)
        _apply_dark_style(fig, ax1)
        ax1.set_ylabel('Revenue (₹)', color=TEXT_COLOR, fontsize=10, fontweight='bold')
        ax1.set_xlabel('Time of Day (Hours)', color=TEXT_COLOR, fontsize=10)
        ax1.set_title(title, fontsize=12, fontweight='bold', pad=14, color='#ffffff')

        if chart_type == 'bar':
            width = 0.38
            ax1.bar(x - width/2, order_rev, width=width, color=ACCENT_CYAN, alpha=0.85,
                    label='Food Orders (₹)', edgecolor='#00d4ff', linewidth=1)
            ax1.bar(x + width/2, booking_rev, width=width, color=ACCENT_PURPLE, alpha=0.85,
                    label='Table Bookings (₹)', edgecolor='#b026ff', linewidth=1)
            if max(total_rev) > 0 and (max(order_rev) > 0 and max(booking_rev) > 0):
                ax1.plot(x, total_rev, color=ACCENT_GREEN, marker='s', linewidth=1.8, markersize=3.5, label='Combined (₹)')
        elif chart_type == 'line':
            ax1.plot(x, order_rev, color=ACCENT_CYAN, marker='o', linewidth=2.5,
                     markersize=5, label='Food Orders (₹)')
            ax1.plot(x, booking_rev, color=ACCENT_PURPLE, marker='s', linewidth=2.5,
                     markersize=5, label='Table Bookings (₹)')
            if max(total_rev) > 0:
                ax1.plot(x, total_rev, color=ACCENT_GREEN, marker='^', linewidth=1.8,
                         markersize=4, label='Total (₹)')
        elif chart_type == 'area':
            ax1.fill_between(x, order_rev, alpha=0.35, color=ACCENT_CYAN, label='Food Orders (₹)')
            ax1.fill_between(x, booking_rev, alpha=0.35, color=ACCENT_PURPLE, label='Table Bookings (₹)')
            ax1.plot(x, total_rev, color=ACCENT_GREEN, linewidth=2, label='Total (₹)')
        elif chart_type == 'scatter':
            sizes_o = [max(40, r * 2.5) for r in order_rev]
            sizes_b = [max(40, r * 2.5) for r in booking_rev]
            ax1.scatter(x, order_rev, c=ACCENT_CYAN, s=sizes_o, alpha=0.85,
                        edgecolors='#00d4ff', linewidth=1, label='Food Orders (₹)', zorder=3)
            ax1.scatter(x, booking_rev, c=ACCENT_PURPLE, s=sizes_b, alpha=0.85,
                        edgecolors='#b026ff', linewidth=1, label='Table Bookings (₹)', zorder=3)

        # Right axis for counts (Orders count & Table bookings count)
        ax2 = ax1.twinx()
        ax2.set_facecolor('none')
        for spine in ax2.spines.values(): spine.set_color('#334155')
        ax2.plot(x, orders, color=ACCENT_PINK, marker='o', linewidth=2.0,
                 markersize=4, label='Food Orders Count', linestyle='--')
        ax2.plot(x, bookings, color=ACCENT_ORANGE, marker='D', linewidth=2.0,
                 markersize=4, label='Table Bookings Count', linestyle=':')
        ax2.set_ylabel('Activity Count', color=ACCENT_PINK, fontsize=10, fontweight='bold')
        ax2.tick_params(colors=MUTED_TEXT, labelsize=9)
        ax2.grid(False)

        step = 2
        ax1.set_xticks(x[::step])
        ax1.set_xticklabels(hours[::step], rotation=30, ha='right')
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1+lines2, labels1+labels2, loc='upper left',
                   framealpha=0.45, facecolor=DARK_BG, edgecolor='#334155', fontsize=8)

    else:
        trends = data["daily_trends"]
        if not trends:
            trends = [{"date": (date.today()-timedelta(days=i)).strftime("%Y-%m-%d"),
                       "order_revenue": 0, "booking_revenue": 0, "total_revenue": 0, "order_count": 0}
                      for i in range(7, -1, -1)]

        dates = [t["date"] for t in trends]
        order_rev = np.array([t["order_revenue"] for t in trends])
        booking_rev = np.array([t["booking_revenue"] for t in trends])
        total_rev = [t["total_revenue"] for t in trends]
        x = np.arange(len(dates))
        step = max(1, len(dates) // 8)

        if chart_type in ('pie', 'donut'):
            labels = ['Order Revenue', 'Booking Revenue']
            values = [float(sum(order_rev)), float(sum(booking_rev))]
            if sum(values) == 0: values = [1, 0]
            fig, ax = plt.subplots(figsize=(8, 6), dpi=130)
            _apply_dark_style(fig, ax)
            wedge_props = {'linewidth': 2, 'edgecolor': DARK_BG}
            if chart_type == 'donut': wedge_props['width'] = 0.55
            wedges, texts, autotexts = ax.pie(
                values, labels=labels, autopct='%1.1f%%',
                colors=[ACCENT_CYAN, ACCENT_PURPLE], startangle=140,
                wedgeprops=wedge_props, pctdistance=0.8
            )
            for t in texts: t.set_color(TEXT_COLOR); t.set_fontsize(10)
            for at in autotexts: at.set_color('#ffffff'); at.set_fontsize(10); at.set_fontweight('bold')
            ax.set_title('Revenue Split: Orders vs Reservations', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
            return _fig_to_base64_and_bytes(fig)

        fig, ax = plt.subplots(figsize=(10, 4.5), dpi=130)
        _apply_dark_style(fig, ax)
        ax.set_title('Daily Sales & Revenue Performance', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        ax.set_ylabel('Revenue (₹)', fontsize=10, fontweight='bold')
        ax.set_xlabel('Date', fontsize=10)

        if chart_type == 'bar':
            width = 0.4
            ax.bar(x - width/2, order_rev, width, label='Order Sales (₹)', color=ACCENT_CYAN, alpha=0.85, edgecolor='#00f3ff')
            ax.bar(x + width/2, booking_rev, width, label='Reservation Fees (₹)', color=ACCENT_PURPLE, alpha=0.85, edgecolor='#b026ff')
            if len(total_rev) > 1 and max(total_rev) > 0:
                ax.plot(x, total_rev, color=ACCENT_GREEN, marker='s', linewidth=2, markersize=4, label='Total Revenue (₹)')
        elif chart_type == 'line':
            ax.plot(x, order_rev, color=ACCENT_CYAN, marker='o', linewidth=2.5, markersize=5, label='Order Sales (₹)')
            ax.plot(x, booking_rev, color=ACCENT_PURPLE, marker='s', linewidth=2.5, markersize=5, label='Reservation Fees (₹)')
            ax.plot(x, total_rev, color=ACCENT_GREEN, marker='^', linewidth=2, markersize=5, label='Total Revenue (₹)')
        elif chart_type == 'area':
            ax.fill_between(x, order_rev, alpha=0.4, color=ACCENT_CYAN, label='Order Sales (₹)')
            ax.fill_between(x, booking_rev, alpha=0.4, color=ACCENT_PURPLE, label='Reservation Fees (₹)')
            ax.plot(x, total_rev, color=ACCENT_GREEN, linewidth=2, label='Total Revenue (₹)')
        elif chart_type == 'scatter':
            ax.scatter(x, order_rev, c=ACCENT_CYAN, s=80, alpha=0.85, edgecolors='#00d4ff', label='Order Sales (₹)', zorder=3)
            ax.scatter(x, booking_rev, c=ACCENT_PURPLE, s=80, alpha=0.85, edgecolors='#b026ff', label='Reservation Fees (₹)', zorder=3)
            ax.plot(x, total_rev, color=ACCENT_GREEN, linewidth=1.5, linestyle='--', label='Total Revenue trend', zorder=2)

        ax.set_xticks(x[::step])
        ax.set_xticklabels(dates[::step], rotation=35, ha='right')
        ax.legend(loc='upper left', framealpha=0.4, facecolor=DARK_BG, edgecolor='#334155', fontsize=8.5)

    return _fig_to_base64_and_bytes(fig)


def generate_customer_chart(chart_type='bar'):
    """
    Generates Customer Graph based on Date.
    chart_type: 'bar' | 'line' | 'area' | 'scatter' | 'pie' | 'donut'
    Returns (base64_data_uri, raw_bytes).
    """
    data = get_analytics_data()
    chart_type = (chart_type or 'bar').lower()
    signups = data["customer_signups_by_date"]
    trends = data["daily_trends"]

    dates_set = sorted(set(list(signups.keys()) + [t["date"] for t in trends]))
    if not dates_set:
        dates_set = [(date.today() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7, -1, -1)]

    new_users = [signups.get(d, 0) for d in dates_set]
    bookings_map = {t["date"]: t["booking_count"] for t in trends}
    bookings = [bookings_map.get(d, 0) for d in dates_set]
    cum_users = np.cumsum(new_users)
    x = np.arange(len(dates_set))
    step = max(1, len(dates_set) // 8)

    if chart_type in ('pie', 'donut'):
        total_bookings = sum(bookings)
        total_signups = sum(new_users)
        labels = ['New Signups', 'Table Bookings']
        values = [total_signups, total_bookings]
        if sum(values) == 0: values = [1, 0]
        fig, ax = plt.subplots(figsize=(8, 6), dpi=130)
        _apply_dark_style(fig, ax)
        wedge_props = {'linewidth': 2, 'edgecolor': DARK_BG}
        if chart_type == 'donut': wedge_props['width'] = 0.55
        wedges, texts, autotexts = ax.pie(
            values, labels=labels, autopct='%1.1f%%',
            colors=[ACCENT_ORANGE, ACCENT_PURPLE], startangle=140,
            wedgeprops=wedge_props, pctdistance=0.8
        )
        for t in texts: t.set_color(TEXT_COLOR); t.set_fontsize(10)
        for at in autotexts: at.set_color('#ffffff'); at.set_fontsize(10); at.set_fontweight('bold')
        ax.set_title('Customer Signups vs Table Bookings', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        return _fig_to_base64_and_bytes(fig)

    fig, ax1 = plt.subplots(figsize=(10, 4.5), dpi=130)
    _apply_dark_style(fig, ax1)
    ax1.set_ylabel('Activity Count / Signups', color=TEXT_COLOR, fontsize=10, fontweight='bold')
    ax1.set_xlabel('Date', fontsize=10)
    ax1.set_title('Customer Acquisition & Booking Activity Based on Date', fontsize=12, fontweight='bold', pad=14, color='#ffffff')

    if chart_type == 'bar':
        w = 0.35
        ax1.bar(x - w/2, bookings, w, label='Table Bookings', color=ACCENT_PURPLE, alpha=0.85, edgecolor='#b026ff')
        ax1.bar(x + w/2, new_users, w, label='New Signups', color=ACCENT_ORANGE, alpha=0.85, edgecolor='#ff9100')
    elif chart_type == 'line':
        ax1.plot(x, bookings, color=ACCENT_PURPLE, marker='o', linewidth=2.5, markersize=5, label='Table Bookings')
        ax1.plot(x, new_users, color=ACCENT_ORANGE, marker='s', linewidth=2.5, markersize=5, label='New Signups')
    elif chart_type == 'area':
        ax1.fill_between(x, bookings, alpha=0.4, color=ACCENT_PURPLE, label='Table Bookings')
        ax1.fill_between(x, new_users, alpha=0.4, color=ACCENT_ORANGE, label='New Signups')
        ax1.plot(x, bookings, color=ACCENT_PURPLE, linewidth=1.5)
        ax1.plot(x, new_users, color=ACCENT_ORANGE, linewidth=1.5)
    elif chart_type == 'scatter':
        ax1.scatter(x, bookings, c=ACCENT_PURPLE, s=80, alpha=0.85, edgecolors='#b026ff', label='Table Bookings', zorder=3)
        ax1.scatter(x, new_users, c=ACCENT_ORANGE, s=80, alpha=0.85, edgecolors='#ff9100', label='New Signups', zorder=3)

    ax2 = ax1.twinx()
    ax2.set_facecolor('none')
    for spine in ax2.spines.values(): spine.set_color('#334155')
    ax2.plot(x, cum_users, color=ACCENT_CYAN, marker='o', linewidth=2.2, markersize=5, label='Cumulative Users')
    ax2.set_ylabel('Total Registered Users', color=ACCENT_CYAN, fontsize=10, fontweight='bold')
    ax2.tick_params(colors=MUTED_TEXT, labelsize=9)
    ax2.grid(False)

    ax1.set_xticks(x[::step])
    ax1.set_xticklabels(dates_set[::step], rotation=35, ha='right')
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1+lines2, labels1+labels2, loc='upper left',
               framealpha=0.4, facecolor=DARK_BG, edgecolor='#334155', fontsize=8.5)

    return _fig_to_base64_and_bytes(fig)


def generate_dish_popularity_chart(top_n=7, chart_type='bar'):
    """
    Generates top ordered dishes chart.
    chart_type: 'bar' (horizontal) | 'line' | 'area' | 'scatter' | 'pie' | 'donut'
    Returns (base64_data_uri, raw_bytes).
    """
    data = get_analytics_data()
    chart_type = (chart_type or 'bar').lower()
    top_dishes = data["top_dishes"][:top_n]

    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=130)
    _apply_dark_style(fig, ax)

    if not top_dishes:
        ax.text(0.5, 0.5, 'No order item data recorded yet', ha='center', va='center', color=MUTED_TEXT, fontsize=11)
        ax.set_title('Top Most-Ordered Dishes', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        return _fig_to_base64_and_bytes(fig)

    # Invert for horizontal bar (highest on top)
    top_reversed = list(reversed(top_dishes))
    names = [d["name"] for d in top_reversed]
    quantities = [d["quantity"] for d in top_reversed]
    revenues = [d["revenue"] for d in top_reversed]
    y = np.arange(len(names))
    # Use seaborn palette if available, otherwise fall back to the built-in PALETTE list.
    if sns is not None:
        colors_sns = sns.color_palette("mako", len(names))
    else:
        colors_sns = (PALETTE * ((len(names) // len(PALETTE)) + 1))[:len(names)]

    if chart_type in ('pie', 'donut'):
        # Use forward order for pie
        fwd_names = [d["name"] for d in top_dishes]
        fwd_qtys = [d["quantity"] for d in top_dishes]
        wedge_props = {'linewidth': 2, 'edgecolor': DARK_BG}
        if chart_type == 'donut': wedge_props['width'] = 0.55
        fig2, ax2 = plt.subplots(figsize=(8, 6), dpi=130)
        _apply_dark_style(fig2, ax2)
        plt.close(fig)
        wedges, texts, autotexts = ax2.pie(
            fwd_qtys, labels=fwd_names, autopct='%1.1f%%',
            colors=PALETTE[:len(fwd_qtys)], startangle=140,
            wedgeprops=wedge_props, pctdistance=0.8
        )
        for t in texts: t.set_color(TEXT_COLOR); t.set_fontsize(8)
        for at in autotexts: at.set_color('#ffffff'); at.set_fontsize(8); at.set_fontweight('bold')
        ax2.set_title('Top Dishes by Order Quantity', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        return _fig_to_base64_and_bytes(fig2)

    elif chart_type == 'bar':
        bars = ax.barh(y, quantities, color=colors_sns, edgecolor='#00f3ff', alpha=0.85, height=0.55)
        ax.set_yticks(y)
        ax.set_yticklabels(names, fontsize=9.5, fontweight='500')
        ax.set_xlabel('Quantity Sold', fontsize=10, fontweight='bold')
        ax.set_title('Most-Ordered Dishes & Units Sold', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        for i, bar in enumerate(bars):
            w = bar.get_width()
            ax.annotate(f' {int(w)} units (₹{int(revenues[i]):,})',
                        xy=(w, bar.get_y() + bar.get_height()/2),
                        xytext=(4, 0), textcoords="offset points",
                        ha='left', va='center', fontsize=8.5, color=TEXT_COLOR, fontweight='600')

    elif chart_type == 'line':
        ax.plot(y, quantities, color=ACCENT_CYAN, marker='o', linewidth=2.5, markersize=7, label='Quantity')
        ax2r = ax.twinx()
        ax2r.set_facecolor('none')
        for spine in ax2r.spines.values(): spine.set_color('#334155')
        ax2r.plot(y, revenues, color=ACCENT_PINK, marker='s', linewidth=2, markersize=6, label='Revenue (₹)')
        ax2r.set_ylabel('Revenue (₹)', color=ACCENT_PINK, fontsize=9)
        ax2r.tick_params(colors=MUTED_TEXT, labelsize=8)
        ax2r.grid(False)
        ax.set_xticks(y)
        ax.set_xticklabels(names, rotation=25, ha='right', fontsize=9)
        ax.set_ylabel('Quantity Sold', fontsize=10, fontweight='bold')
        ax.set_title('Dish Popularity: Quantity & Revenue Trend', fontsize=12, fontweight='bold', pad=14, color='#ffffff')
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2r.get_legend_handles_labels()
        ax.legend(lines1+lines2, labels1+labels2, loc='upper right', framealpha=0.4, facecolor=DARK_BG, fontsize=8)

    elif chart_type == 'area':
        ax.fill_between(y, quantities, alpha=0.45, color=ACCENT_CYAN, label='Quantity')
        ax.plot(y, quantities, color=ACCENT_CYAN, linewidth=2)
        ax.set_xticks(y)
        ax.set_xticklabels(names, rotation=25, ha='right', fontsize=9)
        ax.set_ylabel('Quantity Sold', fontsize=10, fontweight='bold')
        ax.set_title('Dish Popularity — Area View', fontsize=12, fontweight='bold', pad=14, color='#ffffff')

    elif chart_type == 'scatter':
        sizes = [max(60, q * 15) for q in quantities]
        sc = ax.scatter(y, quantities, c=revenues, s=sizes, cmap='cool', alpha=0.9,
                        edgecolors='#00f3ff', linewidth=1, zorder=3)
        plt.colorbar(sc, ax=ax, label='Revenue (₹)', pad=0.02)
        ax.set_xticks(y)
        ax.set_xticklabels(names, rotation=25, ha='right', fontsize=9)
        ax.set_ylabel('Quantity Sold', fontsize=10, fontweight='bold')
        ax.set_title('Dish Popularity Scatter (size = qty, color = revenue)', fontsize=11, fontweight='bold', pad=14, color='#ffffff')

    return _fig_to_base64_and_bytes(fig)


def generate_all_analytics_payload(target_date=None, sales_chart_type='bar', customer_chart_type='bar', dishes_chart_type='bar'):
    """
    Bundles together both statistical aggregation JSON and pre-rendered
    Base64 Matplotlib/Seaborn charts for immediate consumption by React or Postman.
    """
    data = get_analytics_data(target_date=target_date)

    sales_b64, _ = generate_sales_chart(date_str=target_date, chart_type=sales_chart_type)
    customer_b64, _ = generate_customer_chart(chart_type=customer_chart_type)
    dishes_b64, _ = generate_dish_popularity_chart(chart_type=dishes_chart_type)

    data["charts"] = {
        "sales_chart_base64": sales_b64,
        "customer_chart_base64": customer_b64,
        "dish_popularity_chart_base64": dishes_b64
    }

    return data
