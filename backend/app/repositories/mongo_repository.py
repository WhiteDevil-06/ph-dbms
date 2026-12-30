"""PyMongo repository functions for MongoDB detections and telemetry analytics."""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from pymongo.database import Database
from pymongo.errors import PyMongoError

from backend.app.database.mongodb import check_mongodb_connection, get_mongo_db

logger = logging.getLogger(__name__)


def _resolve_mongo_db(mongo_db: Optional[Database] = None) -> Optional[Database]:
    if mongo_db is not None:
        return mongo_db
    if not check_mongodb_connection():
        return None
    return get_mongo_db()


def list_detections(
    *,
    session_id: Optional[str] = None,
    class_label: Optional[str] = None,
    min_confidence: Optional[float] = None,
    model_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    mongo_db: Optional[Database] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    db = _resolve_mongo_db(mongo_db)
    if db is None:
        raise PyMongoError("Detection store unavailable")

    query: Dict[str, Any] = {}
    if session_id:
        query["session_id"] = {"$regex": re.escape(session_id.strip()), "$options": "i"}
    if class_label:
        query["class_label"] = class_label.strip()
    if min_confidence is not None:
        query["confidence_score"] = {"$gte": float(min_confidence)}
    if model_id:
        query["model_id"] = model_id.strip()

    try:
        coll = db["detections"]
        total = coll.count_documents(query)
        cursor = (
            coll.find(query, {"_id": 0})
            .sort("detection_time", -1)
            .skip(offset)
            .limit(limit)
        )
        return list(cursor), total
    except PyMongoError as exc:
        logger.warning("MongoDB list_detections failed: %s", type(exc).__name__)
        raise


def get_detection_by_id(
    detection_id: str,
    *,
    mongo_db: Optional[Database] = None,
) -> Optional[Dict[str, Any]]:
    db = _resolve_mongo_db(mongo_db)
    if db is None:
        raise PyMongoError("Detection store unavailable")
    try:
        return db["detections"].find_one({"detection_id": detection_id}, {"_id": 0})
    except PyMongoError as exc:
        logger.warning("MongoDB get_detection_by_id failed: %s", type(exc).__name__)
        raise


def has_session_references(session_id: str, mongo_db: Optional[Database]) -> bool:
    """A failed lookup must never be treated as permission to delete."""
    if mongo_db is None:
        raise PyMongoError("Reference check unavailable")
    return any(
        mongo_db[name].find_one({"session_id": session_id}, {"_id": 1}) is not None
        for name in ("detections", "telemetry_logs")
    )


def count_detections_for_session(
    session_id: str,
    *,
    mongo_db: Optional[Database] = None,
) -> int:
    db = _resolve_mongo_db(mongo_db)
    if db is None:
        raise PyMongoError("Detection store unavailable")
    try:
        return int(db["detections"].count_documents({"session_id": session_id}))
    except PyMongoError as exc:
        logger.warning(
            "MongoDB count_detections_for_session failed: %s", type(exc).__name__
        )
        raise


def get_detection_stats(
    *,
    mongo_db: Optional[Database] = None,
) -> Tuple[int, Optional[float]]:
    db = _resolve_mongo_db(mongo_db)
    if db is None:
        raise PyMongoError("Detection store unavailable")
    pipeline = [
        {"$match": {"provenance": "SIMULATED"}},
        {
            "$group": {
                "_id": None,
                "count": {"$sum": 1},
                "avg_conf": {"$avg": "$confidence_score"},
            }
        },
    ]
    result = list(db["detections"].aggregate(pipeline))
    if not result:
        return 0, None
    row = result[0]
    avg_conf = (
        round(float(row["avg_conf"]), 4) if row.get("avg_conf") is not None else None
    )
    return int(row.get("count", 0)), avg_conf


def get_produce_class_distribution(
    *,
    mongo_db: Optional[Database] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    db = _resolve_mongo_db(mongo_db)
    if db is None:
        raise PyMongoError("Detection store unavailable")
    pipeline = [
        {"$match": {"provenance": "SIMULATED"}},
        {
            "$group": {
                "_id": "$class_label",
                "count": {"$sum": 1},
                "avg_confidence": {"$avg": "$confidence_score"},
            }
        },
        {"$sort": {"count": -1, "_id": 1}},
    ]
    rows = list(db["detections"].aggregate(pipeline))
    items = [
        {
            "class_label": str(row["_id"]),
            "count": int(row["count"]),
            "avg_confidence": (
                round(float(row["avg_confidence"]), 4)
                if row.get("avg_confidence") is not None
                else None
            ),
        }
        for row in rows
        if row.get("_id")
    ]
    total = sum(item["count"] for item in items)
    return items, total
