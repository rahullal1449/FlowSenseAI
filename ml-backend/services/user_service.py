"""User account, preferences, data export, and account deletion services."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from config import get_settings
from database.collections import (
    CYCLE_RECORDS,
    EMERGENCY_CONTACTS,
    MEDICATION_LOGS,
    PREDICTIONS,
    SOS_ALERTS,
    SYMPTOM_RECORDS,
    USER_PREFERENCES,
    USERS,
    WELLNESS_LOGS,
)
from database.serializers import parse_object_id, serialize_doc, serialize_docs, utc_now
from schemas.user_schema import (
    UserLogin,
    UserPreferencesUpdate,
    UserProfileUpdate,
    UserRegister,
)
from services.auth_service import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def _default_preferences(user_id_str: str) -> dict[str, Any]:
    return {
        "user_id": user_id_str,
        "notification_preferences": {
            "period_reminder_enabled": True,
            "period_reminder_days_before": 3,
            "hydration_reminder_enabled": True,
            "sleep_reminder_enabled": True,
        },
        "dashboard_preferences": {
            "show_fertile_window": True,
            "show_ovulation_estimate": True,
            "compact_cards": False,
        },
        "privacy_preferences": {
            "allow_ml_training_on_own_history": True,
            "include_notes_in_exports": True,
        },
        "updated_at": utc_now(),
    }


def _build_token_response(user_doc: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    safe_doc = dict(user_doc)
    safe_doc.pop("password_hash", None)
    user_data = serialize_doc(safe_doc)
    assert user_data is not None
    access_token = create_access_token(user_data["id"], user_data["email"])
    refresh_token = create_refresh_token(user_data["id"], user_data["email"])
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": user_data,
    }


def register_user(db: Database, payload: UserRegister) -> dict[str, Any]:
    """Create a new user account with default preferences and return JWT tokens."""
    now = utc_now()
    existing = db[USERS].find_one({"email": payload.email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user_doc = {
        "name": payload.name,
        "email": payload.email,
        "password_hash": hash_password(payload.password),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = db[USERS].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    user_doc["_id"] = result.inserted_id
    db[USER_PREFERENCES].insert_one(_default_preferences(str(result.inserted_id)))
    return _build_token_response(user_doc)


def login_user(db: Database, payload: UserLogin) -> dict[str, Any]:
    """Authenticate an existing user by email and password."""
    user_doc = db[USERS].find_one({"email": payload.email})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )
    return _build_token_response(user_doc)


def refresh_session(db: Database, refresh_token: str) -> dict[str, Any]:
    """Issue fresh access and refresh tokens from a valid refresh token."""
    payload = decode_token(refresh_token, expected_type="refresh")
    user_oid = parse_object_id(payload["sub"], "user_id")
    user_doc = db[USERS].find_one({"_id": user_oid})
    if not user_doc or not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return _build_token_response(user_doc)


def update_user_profile(db: Database, user_id: str, payload: UserProfileUpdate) -> dict[str, Any]:
    """Update authenticated user's display name."""
    user_oid = parse_object_id(user_id, "user_id")
    now = utc_now()
    db[USERS].update_one(
        {"_id": user_oid},
        {"$set": {"name": payload.name, "updated_at": now}},
    )
    updated = db[USERS].find_one({"_id": user_oid}, {"password_hash": 0})
    serialized = serialize_doc(updated)
    if not serialized:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return serialized


def get_user_preferences(db: Database, user_id: str) -> dict[str, Any]:
    """Return user preferences, creating defaults if missing."""
    pref_doc = db[USER_PREFERENCES].find_one({"user_id": user_id})
    if not pref_doc:
        default_doc = _default_preferences(user_id)
        result = db[USER_PREFERENCES].insert_one(default_doc)
        default_doc["_id"] = result.inserted_id
        pref_doc = default_doc
    serialized = serialize_doc(pref_doc)
    assert serialized is not None
    return serialized


def update_user_preferences(
    db: Database, user_id: str, payload: UserPreferencesUpdate
) -> dict[str, Any]:
    """Safely update user notification, dashboard, and privacy preferences."""
    current = get_user_preferences(db, user_id)
    updates: dict[str, Any] = {"updated_at": utc_now()}

    if payload.notification_preferences is not None:
        updates["notification_preferences"] = payload.notification_preferences.model_dump()
    else:
        updates["notification_preferences"] = current["notification_preferences"]

    if payload.dashboard_preferences is not None:
        updates["dashboard_preferences"] = payload.dashboard_preferences.model_dump()
    else:
        updates["dashboard_preferences"] = current["dashboard_preferences"]

    if payload.privacy_preferences is not None:
        updates["privacy_preferences"] = payload.privacy_preferences.model_dump()
    else:
        updates["privacy_preferences"] = current["privacy_preferences"]

    db[USER_PREFERENCES].update_one({"user_id": user_id}, {"$set": updates}, upsert=True)
    return get_user_preferences(db, user_id)


def export_user_data(db: Database, user_id: str) -> dict[str, Any]:
    """Export all health records owned by the authenticated user."""
    user_oid = parse_object_id(user_id, "user_id")
    user_doc = db[USERS].find_one({"_id": user_oid}, {"password_hash": 0})
    if not user_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    prefs = get_user_preferences(db, user_id)
    include_notes = prefs.get("privacy_preferences", {}).get("include_notes_in_exports", True)

    cycles = serialize_docs(
        db[CYCLE_RECORDS].find({"user_id": user_id}).sort("period_start_date", DESCENDING)
    )
    symptoms = serialize_docs(
        db[SYMPTOM_RECORDS].find({"user_id": user_id}).sort("recorded_date", DESCENDING)
    )
    predictions = serialize_docs(
        db[PREDICTIONS].find({"user_id": user_id}).sort("generated_at", DESCENDING)
    )
    wellness = serialize_docs(
        db[WELLNESS_LOGS].find({"user_id": user_id}).sort("recorded_date", DESCENDING)
    )
    medications = serialize_docs(
        db[MEDICATION_LOGS].find({"user_id": user_id}).sort("taken_date", DESCENDING)
    )
    emergency_contacts = serialize_docs(
        db[EMERGENCY_CONTACTS].find({"user_id": user_id}).sort("priority", 1)
    )
    sos_alerts = serialize_docs(
        db[SOS_ALERTS].find({"user_id": user_id}).sort("triggered_at", DESCENDING)
    )

    if not include_notes:
        for item in cycles:
            item.pop("notes", None)
        for item in symptoms:
            item.pop("notes", None)
        for item in medications:
            item.pop("notes", None)

    return {
        "exported_at": utc_now().isoformat(),
        "platform": "FlowSenseAI",
        "user": serialize_doc(user_doc),
        "preferences": prefs,
        "cycle_records": cycles,
        "symptom_records": symptoms,
        "predictions": predictions,
        "wellness_logs": wellness,
        "medication_logs": medications,
        "emergency_contacts": emergency_contacts,
        "sos_alerts": sos_alerts,
    }


def delete_user_account(db: Database, user_id: str) -> dict[str, Any]:
    """Permanently delete a user's account and all associated health records."""
    user_oid = parse_object_id(user_id, "user_id")
    cycles_deleted = db[CYCLE_RECORDS].delete_many({"user_id": user_id}).deleted_count
    symptoms_deleted = db[SYMPTOM_RECORDS].delete_many({"user_id": user_id}).deleted_count
    predictions_deleted = db[PREDICTIONS].delete_many({"user_id": user_id}).deleted_count
    wellness_deleted = db[WELLNESS_LOGS].delete_many({"user_id": user_id}).deleted_count
    meds_deleted = db[MEDICATION_LOGS].delete_many({"user_id": user_id}).deleted_count
    contacts_deleted = db[EMERGENCY_CONTACTS].delete_many({"user_id": user_id}).deleted_count
    alerts_deleted = db[SOS_ALERTS].delete_many({"user_id": user_id}).deleted_count
    prefs_deleted = db[USER_PREFERENCES].delete_many({"user_id": user_id}).deleted_count
    user_deleted = db[USERS].delete_one({"_id": user_oid}).deleted_count

    if user_deleted == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    return {
        "deleted": True,
        "removed_counts": {
            "users": user_deleted,
            "cycle_records": cycles_deleted,
            "symptom_records": symptoms_deleted,
            "predictions": predictions_deleted,
            "wellness_logs": wellness_deleted,
            "medication_logs": meds_deleted,
            "emergency_contacts": contacts_deleted,
            "sos_alerts": alerts_deleted,
            "user_preferences": prefs_deleted,
        },
    }
