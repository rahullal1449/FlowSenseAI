"""Cycle prediction generation and history routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from database.connection import get_database
from services.auth_service import get_current_user
from services.prediction_service import (
    generate_and_store_prediction,
    get_latest_prediction,
    list_predictions,
)

router = APIRouter(prefix="/api/predictions", tags=["Predictions"])


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_prediction(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return generate_and_store_prediction(db, current_user["id"])


@router.get("")
def get_prediction_history(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_predictions(db, current_user["id"], page=page, limit=limit)


@router.get("/latest")
def get_latest_user_prediction(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any] | None:
    return get_latest_prediction(db, current_user["id"])
