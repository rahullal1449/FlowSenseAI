"""Menstrual cycle tracking CRUD routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from database.connection import get_database
from schemas.cycle_schema import CycleCreate, CycleListResponse, CycleResponse, CycleUpdate
from services.auth_service import get_current_user
from services.cycle_service import create_cycle, delete_cycle, get_cycle, list_cycles, update_cycle

router = APIRouter(prefix="/api/cycles", tags=["Cycles"])


@router.post("", response_model=CycleResponse, status_code=status.HTTP_201_CREATED)
def create_cycle_record(
    payload: CycleCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return create_cycle(db, current_user["id"], payload)


@router.get("", response_model=CycleListResponse)
def get_cycle_records(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=24, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_cycles(db, current_user["id"], page=page, limit=limit)


@router.get("/{cycle_id}", response_model=CycleResponse)
def get_cycle_record(
    cycle_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_cycle(db, current_user["id"], cycle_id)


@router.put("/{cycle_id}", response_model=CycleResponse)
def update_cycle_record(
    cycle_id: str,
    payload: CycleUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return update_cycle(db, current_user["id"], cycle_id, payload)


@router.delete("/{cycle_id}")
def delete_cycle_record(
    cycle_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return delete_cycle(db, current_user["id"], cycle_id)
