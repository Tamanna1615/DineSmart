"""Recommendation API endpoints for DineSmartAI."""
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from recommendation import (build_collaborative_filtering_model, get_content_based_recommendations,
                            get_time_based_suggestions, cross_recommendations, detect_order_anomalies)
from modals import MenuItem
from db_helpers import _get_user_profile
import logging

recommendations_bp = Blueprint("recommendations", __name__, url_prefix="/api/recommendations")
log = logging.getLogger(__name__)


def _allergies(profile):
    value=profile.get("allergies","")
    if isinstance(value,list): return [str(x).strip().lower() for x in value if str(x).strip()]
    return [x.strip().lower() for x in str(value).split(",") if x.strip()]


def _safe_item(item, allergies):
    text=f"{item.name} {item.ingredients}".lower()
    return not any(a in text for a in allergies)


@recommendations_bp.get("/collaborative")
@login_required
def collaborative_recommendations():
    model=build_collaborative_filtering_model()
    if not model: return jsonify({"message":"Not enough rating data for collaborative recommendations.","items":[]}),200
    recs=cross_recommendations(current_user.id,model,top_n=min(request.args.get("limit",5,type=int),20))
    allergies=_allergies(_get_user_profile(current_user.id)); recs=[x for x in recs if _safe_item(x,allergies)]
    return jsonify([x.to_dict() for x in recs])


@recommendations_bp.get("/content")
@login_required
def content_recommendations():
    limit=max(1,min(request.args.get("limit",5,type=int),20))
    recs=get_content_based_recommendations(current_user.id,top_n=limit)
    return jsonify([x.to_dict() for x in recs])


@recommendations_bp.get("/time-based")
def time_based_recommendations():
    limit=max(1,min(request.args.get("limit",5,type=int),20))
    days=max(1,min(request.args.get("days",7,type=int),90))
    return jsonify([x.to_dict() for x in get_time_based_suggestions(limit,days)])


@recommendations_bp.get("/anomalies")
@login_required
def order_anomalies():
    if getattr(current_user,"role","") != "admin": return jsonify({"message":"Admin access required"}),403
    return jsonify({"anomalous_order_ids":detect_order_anomalies()})


@recommendations_bp.get("/nutrition")
@login_required
def nutrition_recommendations():
    profile=_get_user_profile(current_user.id)
    goals={k:profile.get(k) for k in ("calorie_goal","protein_goal","carb_goal","fat_goal")}
    if not all(v is not None and float(v)>0 for v in goals.values()):
        return jsonify({"status":"missing_goals","message":"Complete your nutrition goals to receive personalized recommendations.","items":[]})
    diet=request.args.get("diet"); category=request.args.get("category"); search=request.args.get("search","").strip().lower(); max_price=request.args.get("max_price",type=float); min_price=request.args.get("min_price",type=float)
    filters={}
    import re
    if diet and diet.lower()!="all": filters["diet"]=re.compile(f"^{re.escape(diet)}$",re.I)
    if category and category.lower()!="all": filters["category"]=re.compile(f"^{re.escape(category)}$",re.I)
    if min_price is not None or max_price is not None:
        filters["price"]={};
        if min_price is not None: filters["price"]["$gte"]=max(0,min_price)
        if max_price is not None: filters["price"]["$lte"]=max(0,max_price)
    allergies=_allergies(profile); items=[i for i in MenuItem.get_all(filters) if _safe_item(i,allergies)]
    if search: items=[i for i in items if search in f"{i.name} {i.description} {i.ingredients}".lower()]
    target={k:float(v)/3 for k,v in goals.items()}
    def score(i):
        vals={"calorie_goal":i.calories,"protein_goal":i.protein,"carb_goal":i.carbs,"fat_goal":i.fat}
        return sum(abs(vals[k]-target[k])/max(target[k],1) for k in target)
    # Prefer nutritionally close items; items may exceed a single target slightly, so hard filtering does not erase all results.
    ranked=sorted(items,key=score)
    return jsonify([i.to_dict() for i in ranked[:5]])
