"""Recommendation engine for DineSmartAI.

Combines collaborative filtering, content similarity, recent popularity and
anomaly detection. Models are invalidated explicitly instead of becoming
silently stale after ratings/menu/order changes.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from threading import RLock
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics.pairwise import cosine_similarity

_lock = RLock()
_collaborative_cache = None
_content_cache = None
_anomaly_cache = None


def invalidate_recommendation_cache():
    global _collaborative_cache, _content_cache, _anomaly_cache
    with _lock:
        _collaborative_cache = _content_cache = _anomaly_cache = None


def _menu_signature(items):
    return tuple((i.id, i.name, i.description, i.ingredients, i.category, i.diet) for i in items)


def build_collaborative_filtering_model(force=False):
    from modals import Rating
    global _collaborative_cache
    with _lock:
        ratings = Rating.get_all()
        signature = tuple((r.user_id, r.item_id, r.rating) for r in ratings)
        if not force and _collaborative_cache and _collaborative_cache[0] == signature:
            return _collaborative_cache[1]
        if not ratings:
            _collaborative_cache = (signature, None); return None
        df = pd.DataFrame([(r.user_id, r.item_id, r.rating) for r in ratings], columns=["user_id","item_id","rating"])
        matrix = df.pivot_table(index="user_id", columns="item_id", values="rating", aggfunc="mean", fill_value=0.0)
        if len(matrix) < 2 or matrix.shape[1] == 0:
            _collaborative_cache = (signature, None); return None
        model = NearestNeighbors(metric="cosine", algorithm="brute", n_neighbors=min(6, len(matrix)))
        model.fit(matrix.values)
        result = (model, matrix)
        _collaborative_cache = (signature, result)
        return result


def _content_model(items):
    global _content_cache
    signature = _menu_signature(items)
    if _content_cache and _content_cache[0] == signature:
        return _content_cache[1], _content_cache[2]
    texts = [f"{i.name} {i.description or ''} {i.ingredients or ''} {i.category or ''} {i.diet or ''} {i.flavor_profile or ''}" for i in items]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1,2), min_df=1)
    matrix = vectorizer.fit_transform(texts)
    _content_cache = (signature, vectorizer, matrix)
    return vectorizer, matrix


def _allergy_set(value):
    if isinstance(value, (list, tuple, set)): return {str(x).strip().lower() for x in value if str(x).strip()}
    return {x.strip().lower() for x in str(value or '').split(',') if x.strip()}


def _safe_items_for_user(items, profile):
    allergies = _allergy_set(profile.get("allergies"))
    if not allergies: return items
    return [i for i in items if not any(a in f"{i.name} {i.ingredients}".lower() for a in allergies)]


def get_content_based_recommendations(user_id, top_n=5):
    from modals import User, Order, MenuItem
    from db_helpers import _get_user_profile
    user = User.get_by_id(user_id)
    if not user: return []
    items = _safe_items_for_user(MenuItem.get_all(), _get_user_profile(user_id))
    if not items: return []
    vectorizer, matrix = _content_model(items)
    profile = _get_user_profile(user_id)
    profile_text = f"{profile.get('preferences','')} {profile.get('diet','')}"
    orders = Order.get_by_user(user_id)
    ordered = {x.item_name.lower() for o in orders for x in o.items}
    if profile_text.strip():
        scores = cosine_similarity(vectorizer.transform([profile_text]), matrix).ravel()
    else:
        scores = np.asarray(matrix.mean(axis=1)).ravel()
    ranked = sorted(zip(items, scores), key=lambda p:p[1], reverse=True)
    return [i for i, _ in ranked if i.name.lower() not in ordered][:max(1, int(top_n))]


def cross_recommendations(user_id, algo, top_n=5):
    from modals import MenuItem
    if not algo: return []
    model, matrix = algo
    user_key = str(user_id)
    if user_key not in matrix.index: return []
    distances, indices = model.kneighbors(matrix.loc[user_key].values.reshape(1,-1), n_neighbors=min(6,len(matrix)))
    candidate_scores = {}
    seen = matrix.loc[user_key]
    for idx in indices[0]:
        other = matrix.index[idx]
        if other == user_key: continue
        similarity = 1.0 - float(distances[0][list(indices[0]).index(idx)])
        for item_id, rating in matrix.loc[other].items():
            if rating >= 4 and seen.get(item_id, 0) == 0:
                candidate_scores[item_id] = candidate_scores.get(item_id, 0) + similarity * float(rating)
    result=[]
    for item_id,_ in sorted(candidate_scores.items(), key=lambda x:x[1], reverse=True)[:max(1,int(top_n))]:
        item=MenuItem.get_by_id(item_id)
        if item: result.append(item)
    return result


def get_time_based_suggestions(limit=5, days=7):
    from modals import MenuItem, get_db
    since = datetime.now(timezone.utc) - timedelta(days=max(1,int(days)))
    pipeline=[{"$match":{"timestamp":{"$gte":since}}},{"$lookup":{"from":"order_items","localField":"_id","foreignField":"order_id","as":"items"}},{"$unwind":"$items"},{"$group":{"_id":"$items.item_name","quantity":{"$sum":"$items.quantity"}}},{"$sort":{"quantity":-1}},{"$limit":int(limit)}]
    names=[r["_id"] for r in get_db().orders.aggregate(pipeline) if r.get("_id")]
    result=[]
    for name in names:
        item=MenuItem.find_ilike(name)
        if item: result.append(item)
    return result


def detect_order_anomalies(force=False):
    from modals import Order
    global _anomaly_cache
    orders=Order.get_all()
    if len(orders)<10: return []
    signature=tuple((o.id,o.total_price,o.status) for o in orders)
    with _lock:
        if not force and _anomaly_cache and _anomaly_cache[0]==signature: return _anomaly_cache[1]
        features=[]
        for o in orders:
            qty=sum(i.quantity for i in o.items)
            features.append([o.total_price, qty, o.total_price/max(qty,1)])
        model=IsolationForest(contamination="auto",random_state=42,n_estimators=200)
        predictions=model.fit_predict(features)
        result=[orders[i].id for i,p in enumerate(predictions) if p==-1]
        _anomaly_cache=(signature,result)
        return result
