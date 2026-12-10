"""MongoDB index definitions and initialization."""

from __future__ import annotations

import logging
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from database.collections import (
    CYCLE_RECORDS,
    EMERGENCY_CONTACTS,
    MEDICATION_LOGS,
    MODEL_METADATA,
    PREDICTIONS,
    SOS_ALERTS,
    SYMPTOM_RECORDS,
    USER_PREFERENCES,
    USERS,
    WELLNESS_LOGS,
)

logger = logging.getLogger("flowsense.database")


def ensure_indexes(db: Database) -> None:
    """Create all required unique and compound indexes idempotently."""
    db[USERS].create_index([("email", ASCENDING)], unique=True, name="idx_users_email_unique")

    db[CYCLE_RECORDS].create_index(
        [("user_id", ASCENDING), ("period_start_date", DESCENDING)],
        name="idx_cycles_user_start",
    )
    db[CYCLE_RECORDS].create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_cycles_user_created",
    )

    db[SYMPTOM_RECORDS].create_index(
        [("user_id", ASCENDING), ("recorded_date", DESCENDING)],
        name="idx_symptoms_user_date",
    )
    db[SYMPTOM_RECORDS].create_index(
        [("user_id", ASCENDING), ("cycle_id", ASCENDING)],
        name="idx_symptoms_user_cycle",
    )

    db[PREDICTIONS].create_index(
        [("user_id", ASCENDING), ("generated_at", DESCENDING)],
        name="idx_predictions_user_generated",
    )

    db[WELLNESS_LOGS].create_index(
        [("user_id", ASCENDING), ("recorded_date", DESCENDING)],
        name="idx_wellness_user_date",
    )

    db[USER_PREFERENCES].create_index(
        [("user_id", ASCENDING)],
        unique=True,
        name="idx_preferences_user_unique",
    )

    db[MODEL_METADATA].create_index(
        [("model_name", ASCENDING), ("model_version", DESCENDING)],
        name="idx_model_meta_name_version",
    )

    db[EMERGENCY_CONTACTS].create_index(
        [("user_id", ASCENDING), ("priority", ASCENDING)],
        name="idx_sos_contacts_user_priority",
    )
    db[SOS_ALERTS].create_index(
        [("user_id", ASCENDING), ("triggered_at", DESCENDING)],
        name="idx_sos_alerts_user_triggered",
    )
    db[MEDICATION_LOGS].create_index(
        [("user_id", ASCENDING), ("taken_date", DESCENDING)],
        name="idx_medications_user_date",
    )
    logger.info("MongoDB indexes ensured for database '%s'.", db.name)
