"""Prediction persistence and retrieval service backed by MongoDB Atlas."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pymongo import DESCENDING
from pymongo.database import Database

from database.collections import MODEL_METADATA, PREDICTIONS
from database.serializers import serialize_doc, serialize_docs, utc_now
from services.cycle_service import compute_cycle_overview
from services.ml_engine import run_cycle_prediction
from services.user_service import get_user_preferences


def generate_and_store_prediction(db: Database, user_id: str) -> dict[str, Any]:
    """Generate a cycle prediction from the user's MongoDB history and persist it."""
    overview = compute_cycle_overview(db, user_id)
    prefs = get_user_preferences(db, user_id)
    allow_ml = prefs.get("privacy_preferences", {}).get("allow_ml_training_on_own_history", True)

    last_period_info = overview.get("last_recorded_period")
    last_start = (
        date.fromisoformat(last_period_info["period_start_date"])
        if last_period_info
        else None
    )
    valid_lengths = overview.get("valid_cycle_lengths", [])

    prediction = run_cycle_prediction(
        last_period_start=last_start,
        valid_cycle_lengths=valid_lengths,
        allow_ml=allow_ml,
        persist_model_artifact=True,
    )

    model_meta = prediction.pop("_model_metadata", None)
    if model_meta:
        now = utc_now()
        db[MODEL_METADATA].insert_one(
            {
                "model_name": model_meta["model_name"],
                "model_version": model_meta["model_version"],
                "algorithm": model_meta["algorithm"],
                "training_date": now,
                "evaluation_metrics": model_meta["evaluation_metrics"],
                "training_data_description": model_meta["training_data_description"],
                "created_at": now,
            }
        )

    now = utc_now()
    doc = {
        "user_id": user_id,
        "status": prediction["status"],
        "predicted_period_date": prediction["predicted_period_date"],
        "predicted_date_range": prediction["predicted_date_range"],
        "estimated_ovulation_window": prediction["estimated_ovulation_window"],
        "estimated_fertile_window": prediction["estimated_fertile_window"],
        "predicted_cycle_length_days": prediction["predicted_cycle_length_days"],
        "prediction_method": prediction["prediction_method"],
        "model_version": prediction["model_version"],
        "evaluation_metrics": prediction["evaluation_metrics"],
        "uncertainty_information": prediction["uncertainty_information"],
        "data_sufficiency": prediction["data_sufficiency"],
        "disclaimer": prediction["disclaimer"],
        "generated_at": now,
    }
    res = db[PREDICTIONS].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def list_predictions(
    db: Database, user_id: str, page: int = 1, limit: int = 20
) -> dict[str, Any]:
    """Return paginated prediction history for the authenticated user."""
    query = {"user_id": user_id}
    total = db[PREDICTIONS].count_documents(query)
    skip = (page - 1) * limit
    docs = list(
        db[PREDICTIONS]
        .find(query)
        .sort("generated_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    return {
        "items": serialize_docs(docs),
        "total": total,
        "page": page,
        "limit": limit,
    }


def get_latest_prediction(db: Database, user_id: str) -> Optional[dict[str, Any]]:
    """Return the latest stored prediction, or generate one dynamically if none stored yet."""
    latest = db[PREDICTIONS].find_one(
        {"user_id": user_id},
        sort=[("generated_at", DESCENDING)],
    )
    if latest:
        return serialize_doc(latest)
    overview = compute_cycle_overview(db, user_id)
    if overview.get("has_data"):
        return generate_and_store_prediction(db, user_id)
    return run_cycle_prediction(None, [], allow_ml=False)
