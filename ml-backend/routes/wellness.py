"""Wellness activity logging and summary routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pymongo import DESCENDING
from pymongo.database import Database

from database.collections import SYMPTOM_RECORDS
from database.connection import get_database
from schemas.symptom_schema import WellnessLogCreate, WellnessLogResponse
from services.auth_service import get_current_user
from services.cycle_service import compute_cycle_overview
from services.user_service import get_user_preferences
from services.wellness_service import create_wellness_log, get_wellness_summary, list_wellness_logs

router = APIRouter(prefix="/api/wellness", tags=["Wellness"])


@router.get("")
def get_wellness_logs(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_wellness_logs(db, current_user["id"], page=page, limit=limit)


@router.post("", response_model=WellnessLogResponse, status_code=status.HTTP_201_CREATED)
def add_wellness_log(
    payload: WellnessLogCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return create_wellness_log(db, current_user["id"], payload)


@router.get("/summary")
def wellness_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    user_id = current_user["id"]
    overview = compute_cycle_overview(db, user_id)
    prefs = get_user_preferences(db, user_id)
    recent_symptoms = list(
        db[SYMPTOM_RECORDS]
        .find({"user_id": user_id})
        .sort("recorded_date", DESCENDING)
        .limit(20)
    )
    return get_wellness_summary(
        db,
        user_id,
        cycle_phase=overview.get("current_estimated_phase"),
        recent_symptoms=recent_symptoms,
        preferences=prefs,
    )
