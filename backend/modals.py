"""DineSmartAI MongoDB domain models.

Thin, validated repository-style wrappers around PyMongo collections.
The module intentionally keeps the existing public API used by the Flask app
and AI tools while adding safer input handling, indexes and atomic operations.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Optional
import re

from bson import ObjectId
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

_mongo_db = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def init_db(mongo_db_instance):
    global _mongo_db
    _mongo_db = mongo_db_instance
    _ensure_indexes()


def get_db():
    if _mongo_db is None:
        raise RuntimeError("MongoDB has not been initialized. Call init_db() first.")
    return _mongo_db


def _ensure_indexes():
    if _mongo_db is None:
        return
    db = _mongo_db
    db.users.create_index("username", unique=True)
    db.users.create_index("role")
    db.menu_items.create_index("name")
    db.menu_items.create_index([("category", 1), ("diet", 1)])
    db.orders.create_index([("user_id", 1), ("timestamp", -1)])
    db.orders.create_index("status")
    db.order_items.create_index("order_id")
    db.inbox_messages.create_index([("user_id", 1), ("timestamp", -1)])
    db.cart_items.create_index([("user_id", 1), ("item_name", 1)], unique=True)
    db.ratings.create_index([("user_id", 1), ("item_id", 1)], unique=True)
    db.ratings.create_index("item_id")
    db.table_inventory.create_index("table_type", unique=True)
    db.reservations.create_index("confirmation_code", unique=True, sparse=True)
    db.reservations.create_index([("user_id", 1), ("reservation_date", -1), ("reservation_time", -1)])
    db.reservations.create_index([("table_type", 1), ("reservation_date", 1), ("reservation_time", 1), ("status", 1)])
    db.favorites.create_index([("user_id", 1), ("item_id", 1)], unique=True)
    db.chat_sessions.create_index("user_id", unique=True)
    db.pending_reservations.create_index("user_id", unique=True)
    db.user_profiles.create_index("user_id", unique=True)


def _oid(value):
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except Exception:
        return value


def _safe_float(value, default=0.0, minimum=None):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None and result < minimum:
        return default
    return result


def _safe_int(value, default=0, minimum=None):
    try:
        result = int(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None and result < minimum:
        return default
    return result


def _to_str_id(doc):
    if not doc:
        return None
    data = dict(doc)
    if "_id" in data:
        data["id"] = str(data.pop("_id"))
    return data


class User(UserMixin):
    def __init__(self, doc):
        self._doc = doc
        self.id = str(doc["_id"])
        self.username = doc.get("username", "")
        self.password_hash = doc.get("password_hash", "")
        self.role = doc.get("role", "customer")
        self.allergies = doc.get("allergies", "")
        self.preferences = doc.get("preferences", "")
        self.calorie_goal = doc.get("calorie_goal")
        self.protein_goal = doc.get("protein_goal")
        self.carb_goal = doc.get("carb_goal")
        self.fat_goal = doc.get("fat_goal")

    def get_id(self): return self.id
    def set_password(self, pw): self.password_hash = generate_password_hash(pw)
    def check_password(self, pw): return bool(self.password_hash) and check_password_hash(self.password_hash, pw)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "role": self.role,
                "allergies": self.allergies or "", "preferences": self.preferences or "",
                "calorie_goal": self.calorie_goal, "protein_goal": self.protein_goal,
                "carb_goal": self.carb_goal, "fat_goal": self.fat_goal}

    @classmethod
    def query_filter_by(cls, **kwargs):
        return [cls(d) for d in get_db().users.find(kwargs)]

    @classmethod
    def get_by_id(cls, user_id):
        doc = get_db().users.find_one({"_id": _oid(user_id)})
        return cls(doc) if doc else None

    @classmethod
    def get_by_username(cls, username):
        doc = get_db().users.find_one({"username": str(username).strip()})
        return cls(doc) if doc else None

    @classmethod
    def create(cls, username, password, role="customer"):
        username = str(username).strip()
        if not username or len(username) > 150:
            raise ValueError("A valid username is required.")
        if not password or len(password) < 6:
            raise ValueError("Password must contain at least 6 characters.")
        if role not in {"customer", "admin"}:
            role = "customer"
        result = get_db().users.insert_one({
            "username": username, "password_hash": generate_password_hash(password),
            "role": role, "allergies": "", "preferences": "",
            "calorie_goal": None, "protein_goal": None, "carb_goal": None, "fat_goal": None,
            "created_at": utcnow(), "updated_at": utcnow(),
        })
        return cls(get_db().users.find_one({"_id": result.inserted_id}))


class MenuItem:
    def __init__(self, doc):
        self._doc = doc
        self.id = str(doc["_id"])
        for field, default in (("name", ""), ("description", ""), ("ingredients", ""),
                               ("diet", ""), ("category", ""), ("flavor_profile", ""),
                               ("image_url", ""), ("cooking_tips", "")):
            setattr(self, field, doc.get(field, default))
        for field in ("price", "calories", "protein", "carbs", "fat"):
            setattr(self, field, _safe_float(doc.get(field), 0.0, 0.0))

    def to_dict(self):
        return {"id": self.id, "name": self.name, "description": self.description,
                "ingredients": self.ingredients, "diet": self.diet, "price": self.price,
                "category": self.category, "calories": self.calories, "protein": self.protein,
                "carbs": self.carbs, "fat": self.fat, "flavor_profile": self.flavor_profile,
                "image_url": self.image_url, "cooking_tips": self.cooking_tips}

    @classmethod
    def get_all(cls, filters=None, limit=None):
        cursor = get_db().menu_items.find(filters or {})
        if limit:
            cursor = cursor.limit(int(limit))
        return [cls(d) for d in cursor]

    @classmethod
    def get_by_id(cls, item_id):
        doc = get_db().menu_items.find_one({"_id": _oid(item_id)})
        return cls(doc) if doc else None

    @classmethod
    def get_by_name(cls, name):
        doc = get_db().menu_items.find_one({"name": str(name).strip()})
        return cls(doc) if doc else None

    @classmethod
    def find_ilike(cls, name):
        name = str(name or "").strip()
        if not name: return None
        doc = get_db().menu_items.find_one({"name": re.compile(f"^{re.escape(name)}$", re.I)})
        return cls(doc) if doc else None

    @classmethod
    def create(cls, **kwargs):
        if not str(kwargs.get("name", "")).strip(): raise ValueError("Menu item name is required.")
        kwargs["name"] = str(kwargs["name"]).strip()
        kwargs["price"] = _safe_float(kwargs.get("price"), 0.0, 0.0)
        for key in ("calories", "protein", "carbs", "fat"):
            kwargs[key] = _safe_float(kwargs.get(key), 0.0, 0.0)
        kwargs.setdefault("created_at", utcnow())
        result = get_db().menu_items.insert_one(kwargs)
        return cls(get_db().menu_items.find_one({"_id": result.inserted_id}))

    def save(self):
        payload = self.to_dict(); payload.pop("id", None)
        get_db().menu_items.update_one({"_id": _oid(self.id)}, {"$set": payload})

    def delete(self): get_db().menu_items.delete_one({"_id": _oid(self.id)})


class Order:
    def __init__(self, doc):
        self._doc = doc; self.id = str(doc["_id"])
        self.timestamp = doc.get("timestamp", utcnow()); self.total_price = _safe_float(doc.get("total_price"))
        self.user_id = str(doc.get("user_id", "")); self.status = doc.get("status", "pending"); self._items = None
    @property
    def items(self):
        if self._items is None:
            self._items = [OrderItem(d) for d in get_db().order_items.find({"order_id": self.id})]
        return self._items
    @property
    def user(self): return User.get_by_id(self.user_id)
    def to_dict(self):
        u = self.user
        return {"id": self.id, "timestamp": self.timestamp.isoformat() if hasattr(self.timestamp, "isoformat") else self.timestamp,
                "total_price": self.total_price, "user_id": self.user_id, "username": u.username if u else "Unknown",
                "status": self.status, "items": [i.to_dict() for i in self.items]}
    @classmethod
    def create(cls, user_id, total_price, status="pending"):
        result = get_db().orders.insert_one({"user_id": str(user_id), "total_price": _safe_float(total_price),
                                             "status": status, "timestamp": utcnow()})
        return cls(get_db().orders.find_one({"_id": result.inserted_id}))
    @classmethod
    def get_by_id(cls, order_id):
        d = get_db().orders.find_one({"_id": _oid(order_id)}); return cls(d) if d else None
    @classmethod
    def get_by_user(cls, user_id):
        return [cls(d) for d in get_db().orders.find({"user_id": str(user_id)}).sort("timestamp", -1)]
    @classmethod
    def get_all(cls): return [cls(d) for d in get_db().orders.find().sort("timestamp", -1)]
    def save(self): get_db().orders.update_one({"_id": _oid(self.id)}, {"$set": {"status": self.status}})


class OrderItem:
    def __init__(self, doc):
        self._doc=doc; self.id=str(doc["_id"]); self.item_name=doc.get("item_name", ""); self.quantity=_safe_int(doc.get("quantity"),1,1); self.unit_price=_safe_float(doc.get("unit_price")); self.order_id=str(doc.get("order_id",""))
    def to_dict(self): return {"item_name":self.item_name,"quantity":self.quantity,"unit_price":self.unit_price}
    @classmethod
    def create(cls, order_id, item_name, quantity, unit_price):
        quantity=_safe_int(quantity,1,1)
        if quantity > 100: raise ValueError("Quantity cannot exceed 100.")
        result=get_db().order_items.insert_one({"order_id":str(order_id),"item_name":str(item_name).strip(),"quantity":quantity,"unit_price":_safe_float(unit_price,0,0)})
        return cls(get_db().order_items.find_one({"_id":result.inserted_id}))


class InboxMessage:
    def __init__(self, doc):
        self._doc=doc; self.id=str(doc["_id"]); self.user_id=str(doc.get("user_id","")); self.subject=doc.get("subject",""); self.message=doc.get("message",""); self.timestamp=doc.get("timestamp",utcnow()); self.is_read=bool(doc.get("is_read",False))
    def to_dict(self): return {"id":self.id,"subject":self.subject,"message":self.message,"timestamp":self.timestamp.isoformat() if hasattr(self.timestamp,"isoformat") else self.timestamp,"is_read":self.is_read}
    @classmethod
    def create(cls,user_id,subject,message):
        result=get_db().inbox_messages.insert_one({"user_id":str(user_id),"subject":str(subject),"message":str(message),"timestamp":utcnow(),"is_read":False})
        return cls(get_db().inbox_messages.find_one({"_id":result.inserted_id}))
    @classmethod
    def get_by_user(cls,user_id): return [cls(d) for d in get_db().inbox_messages.find({"user_id":str(user_id)}).sort("timestamp",-1)]
    @classmethod
    def get_by_id_and_user(cls,msg_id,user_id):
        d=get_db().inbox_messages.find_one({"_id":_oid(msg_id),"user_id":str(user_id)}); return cls(d) if d else None
    def mark_read(self): self.is_read=True; get_db().inbox_messages.update_one({"_id":_oid(self.id)},{"$set":{"is_read":True}})


class CartItem:
    def __init__(self, doc):
        self._doc=doc; self.id=str(doc["_id"]); self.user_id=str(doc.get("user_id","")); self.item_name=doc.get("item_name",""); self.quantity=_safe_int(doc.get("quantity"),1,1); self.unit_price=_safe_float(doc.get("unit_price"))
    def to_dict(self): return {"id":self.id,"user_id":self.user_id,"item_name":self.item_name,"quantity":self.quantity,"unit_price":self.unit_price}
    @classmethod
    def get_by_user(cls,user_id): return [cls(d) for d in get_db().cart_items.find({"user_id":str(user_id)})]
    @classmethod
    def get_by_user_and_name(cls,user_id,item_name):
        d=get_db().cart_items.find_one({"user_id":str(user_id),"item_name":str(item_name)}); return cls(d) if d else None
    @classmethod
    def upsert(cls,user_id,item_name,quantity,unit_price):
        quantity=_safe_int(quantity,1,1)
        if quantity > 100: raise ValueError("Quantity cannot exceed 100.")
        db=get_db(); db.cart_items.update_one({"user_id":str(user_id),"item_name":str(item_name).strip()}, {"$inc":{"quantity":quantity},"$set":{"unit_price":_safe_float(unit_price,0,0),"updated_at":utcnow()},"$setOnInsert":{"created_at":utcnow()}}, upsert=True)
        return cls(db.cart_items.find_one({"user_id":str(user_id),"item_name":str(item_name).strip()}))
    @classmethod
    def remove_by_user_and_name(cls,user_id,item_name): get_db().cart_items.delete_one({"user_id":str(user_id),"item_name":str(item_name)})
    @classmethod
    def clear_by_user(cls,user_id): get_db().cart_items.delete_many({"user_id":str(user_id)})
    def save(self): get_db().cart_items.update_one({"_id":_oid(self.id)},{"$set":{"quantity":self.quantity,"unit_price":self.unit_price}})
    def delete(self): get_db().cart_items.delete_one({"_id":_oid(self.id)})


class Rating:
    def __init__(self,doc):
        self._doc=doc; self.id=str(doc["_id"]); self.user_id=str(doc.get("user_id","")); self.item_id=str(doc.get("item_id","")); self.rating=_safe_int(doc.get("rating"),0,1); self.timestamp=doc.get("timestamp",utcnow())
    def to_dict(self): return {"id":self.id,"user_id":self.user_id,"item_id":self.item_id,"rating":self.rating,"timestamp":self.timestamp.isoformat() if hasattr(self.timestamp,"isoformat") else self.timestamp}
    @classmethod
    def get_all(cls): return [cls(d) for d in get_db().ratings.find()]
    @classmethod
    def get_by_item(cls,item_id): return [cls(d) for d in get_db().ratings.find({"item_id":str(item_id)})]
    @classmethod
    def get_by_user_and_item(cls,user_id,item_id):
        d=get_db().ratings.find_one({"user_id":str(user_id),"item_id":str(item_id)}); return cls(d) if d else None
    @classmethod
    def upsert(cls,user_id,item_id,rating_value):
        rating_value=_safe_int(rating_value,0,1)
        if not 1 <= rating_value <= 5: raise ValueError("Rating must be between 1 and 5.")
        db=get_db(); db.ratings.update_one({"user_id":str(user_id),"item_id":str(item_id)},{"$set":{"rating":rating_value,"timestamp":utcnow()}},upsert=True)
        return cls(db.ratings.find_one({"user_id":str(user_id),"item_id":str(item_id)}))


class TableInventory:
    def __init__(self,doc): self._doc=doc; self.id=str(doc["_id"]); self.table_type=doc.get("table_type",""); self.total_quantity=_safe_int(doc.get("total_quantity"),5,0); self.total_tables=self.total_quantity
    def to_dict(self): return {"id":self.id,"table_type":self.table_type,"total_quantity":self.total_quantity}
    @classmethod
    def get_all(cls): return [cls(d) for d in get_db().table_inventory.find()]
    @classmethod
    def get_by_type(cls,table_type):
        d=get_db().table_inventory.find_one({"table_type":str(table_type).lower()}); return cls(d) if d else None
    @classmethod
    def upsert(cls,table_type,total_quantity):
        table_type=str(table_type).lower().strip(); total_quantity=_safe_int(total_quantity,0,0)
        get_db().table_inventory.update_one({"table_type":table_type},{"$set":{"table_type":table_type,"total_quantity":total_quantity}},upsert=True)
        return cls.get_by_type(table_type)


class Reservation:
    def __init__(self,doc):
        self._doc=doc; self.id=str(doc["_id"]); self.user_id=str(doc.get("user_id","")); self.table_type=doc.get("table_type",""); self.table_quantity=_safe_int(doc.get("table_quantity"),1,1); self.party_size=_safe_int(doc.get("party_size"),0,1); self.reservation_date=doc.get("reservation_date"); self.reservation_time=doc.get("reservation_time"); self.seating_preference=doc.get("seating_preference","indoor"); self.occasion_type=doc.get("occasion_type","none"); self.special_requests=doc.get("special_requests",""); self.total_cost=doc.get("total_cost"); self.discount_code=doc.get("discount_code"); self.payment_method=doc.get("payment_method","cash"); self.payment_status=doc.get("payment_status","pending"); self.status=doc.get("status","confirmed"); self.confirmation_code=doc.get("confirmation_code"); self.created_at=doc.get("created_at",utcnow())
    def to_dict(self):
        return {"id":self.id,"user_id":self.user_id,"table_type":self.table_type,"table_quantity":self.table_quantity,"party_size":self.party_size,"reservation_date":self.reservation_date,"reservation_time":self.reservation_time,"seating_preference":self.seating_preference,"occasion_type":self.occasion_type,"special_requests":self.special_requests,"total_cost":self.total_cost,"discount_code":self.discount_code,"payment_method":self.payment_method,"payment_status":self.payment_status,"status":self.status,"confirmation_code":self.confirmation_code,"created_at":self.created_at.isoformat() if hasattr(self.created_at,"isoformat") else self.created_at}
    @classmethod
    def create(cls,**kwargs):
        kwargs.setdefault("created_at",utcnow()); kwargs["user_id"]=str(kwargs.get("user_id","")); kwargs["table_type"]=str(kwargs.get("table_type","")).lower(); kwargs["status"]=kwargs.get("status","confirmed")
        result=get_db().reservations.insert_one(kwargs); return cls(get_db().reservations.find_one({"_id":result.inserted_id}))
    @classmethod
    def get_by_id(cls,res_id):
        d=get_db().reservations.find_one({"_id":_oid(res_id)}); return cls(d) if d else None
    @classmethod
    def get_by_id_and_user(cls,res_id,user_id):
        d=get_db().reservations.find_one({"_id":_oid(res_id),"user_id":str(user_id)}); return cls(d) if d else None
    @classmethod
    def get_by_user(cls,user_id): return [cls(d) for d in get_db().reservations.find({"user_id":str(user_id)}).sort([("reservation_date",-1),("reservation_time",-1)])]
    @classmethod
    def get_all(cls): return [cls(d) for d in get_db().reservations.find().sort([("reservation_date",-1),("reservation_time",-1)])]
    @classmethod
    def count_confirmed(cls,table_type,reservation_date,reservation_time):
        result=list(get_db().reservations.aggregate([{"$match":{"table_type":str(table_type).lower(),"reservation_date":reservation_date,"reservation_time":reservation_time,"status":"confirmed"}},{"$group":{"_id":None,"total":{"$sum":"$table_quantity"}}}]))
        return int(result[0]["total"]) if result else 0
    @classmethod
    def count_confirmed_by_date(cls,table_type,reservation_date):
        return get_db().reservations.count_documents({"table_type":str(table_type).lower(),"reservation_date":reservation_date,"status":"confirmed"})
    @classmethod
    def find_by_discount_code_and_user(cls,user_id,discount_code):
        d=get_db().reservations.find_one({"user_id":str(user_id),"discount_code":discount_code}); return cls(d) if d else None
    @classmethod
    def get_latest_by_user(cls,user_id):
        d=get_db().reservations.find_one({"user_id":str(user_id)},sort=[("created_at",-1)]); return cls(d) if d else None
    def save(self): get_db().reservations.update_one({"_id":_oid(self.id)},{"$set":{"status":self.status}})


class Favorite:
    def __init__(self,doc): self._doc=doc; self.id=str(doc["_id"]); self.user_id=str(doc.get("user_id","")); self.item_id=str(doc.get("item_id","")); self.created_at=doc.get("created_at",utcnow())
    def to_dict(self): return {"id":self.id,"user_id":self.user_id,"item_id":self.item_id,"created_at":self.created_at.isoformat() if hasattr(self.created_at,"isoformat") else self.created_at}
    @classmethod
    def get_by_user(cls,user_id): return [cls(d) for d in get_db().favorites.find({"user_id":str(user_id)})]
    @classmethod
    def get_by_user_and_item(cls,user_id,item_id):
        d=get_db().favorites.find_one({"user_id":str(user_id),"item_id":str(item_id)}); return cls(d) if d else None
    @classmethod
    def create(cls,user_id,item_id):
        result=get_db().favorites.update_one({"user_id":str(user_id),"item_id":str(item_id)},{"$setOnInsert":{"created_at":utcnow()}},upsert=True)
        d=get_db().favorites.find_one({"user_id":str(user_id),"item_id":str(item_id)}); return cls(d)
    def delete(self): get_db().favorites.delete_one({"_id":_oid(self.id)})
