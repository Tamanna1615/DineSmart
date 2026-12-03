"""
db_helpers.py — Shared database helper functions used by both app.py and api_recommendations.py.
Avoids circular imports by keeping these functions out of app.py.
"""
from datetime import datetime, timezone
from modals import get_db


def _get_user_profile(user_id):
    doc = get_db().user_profiles.find_one({"user_id": str(user_id)}, {"_id": 0})
    return doc if doc else {}


def _save_user_profile(user_id, profile_data):
    for field in ("allergies", "preferences"):
        val = profile_data.get(field, "")
        if isinstance(val, list):
            profile_data[field] = ", ".join(str(v) for v in val if v)
        else:
            profile_data[field] = str(val) if val else ""
    profile_data["user_id"] = str(user_id)
    profile_data["updated_at"] = datetime.now(timezone.utc)
    get_db().user_profiles.update_one(
        {"user_id": str(user_id)},
        {"$set": profile_data},
        upsert=True
    )
