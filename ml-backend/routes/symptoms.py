"""Symptom tracking CRUD routes."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from database.connection import get_database
from schemas.symptom_schema import SymptomCreate, SymptomListResponse, SymptomResponse, SymptomUpdate
from services.auth_service import get_current_user
from services.symptom_service import create_symptom, delete_symptom, list_symptoms, update_symptom

router = APIRouter(prefix="/api/symptoms", tags=["Symptoms"])


@router.post("", response_model=SymptomResponse, status_code=status.HTTP_201_CREATED)
def create_symptom_record(
    payload: SymptomCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return create_symptom(db, current_user["id"], payload)


@router.get("", response_model=SymptomListResponse)
def get_symptom_records(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=30, ge=1, le=100),
    symptom_type: Optional[str] = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_symptoms(db, current_user["id"], page=page, limit=limit, symptom_type=symptom_type)


@router.put("/{symptom_id}", response_model=SymptomResponse)
def update_symptom_record(
    symptom_id: str,
    payload: SymptomUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return update_symptom(db, current_user["id"], symptom_id, payload)


@router.delete("/{symptom_id}")
def delete_symptom_record(
    symptom_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return delete_symptom(db, current_user["id"], symptom_id)
