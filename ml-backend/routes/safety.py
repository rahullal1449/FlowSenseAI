"""REST API routes for SOS contacts/alerts, red-flag checks, medication logs, and doctor-visit brief."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pymongo.database import Database

from database.connection import get_database
from schemas.safety_schema import (
    EmergencyContactCreate,
    EmergencyContactUpdate,
    MedicationLogCreate,
    SOSTriggerRequest,
)
from services.auth_service import get_current_user
from services.safety_service import (
    create_emergency_contact,
    create_medication_log,
    delete_emergency_contact,
    delete_medication_log,
    evaluate_red_flag_alerts,
    get_doctor_visit_summary,
    list_emergency_contacts,
    list_medication_logs,
    list_sos_alerts,
    trigger_sos_alert,
    update_emergency_contact,
)

router = APIRouter(tags=["Safety, SOS & Care"])


@router.get("/api/sos/contacts")
def get_sos_contacts(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_emergency_contacts(db, current_user["id"])


@router.post("/api/sos/contacts", status_code=status.HTTP_201_CREATED)
def add_sos_contact(
    payload: EmergencyContactCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return create_emergency_contact(db, current_user["id"], payload)


@router.put("/api/sos/contacts/{contact_id}")
def edit_sos_contact(
    contact_id: str,
    payload: EmergencyContactUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return update_emergency_contact(db, current_user["id"], contact_id, payload)


@router.delete("/api/sos/contacts/{contact_id}")
def remove_sos_contact(
    contact_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return delete_emergency_contact(db, current_user["id"], contact_id)


@router.post("/api/sos/trigger", status_code=status.HTTP_201_CREATED)
def post_sos_trigger(
    payload: SOSTriggerRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return trigger_sos_alert(db, current_user, payload)


@router.get("/api/sos/alerts")
def get_sos_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_sos_alerts(db, current_user["id"], limit=limit)


@router.get("/api/safety/red-flags")
def get_red_flag_alerts(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return evaluate_red_flag_alerts(db, current_user["id"])


@router.get("/api/medications")
def get_medications(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return list_medication_logs(db, current_user["id"], page=page, limit=limit)


@router.post("/api/medications", status_code=status.HTTP_201_CREATED)
def add_medication(
    payload: MedicationLogCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return create_medication_log(db, current_user["id"], payload)


@router.delete("/api/medications/{med_id}")
def remove_medication(
    med_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return delete_medication_log(db, current_user["id"], med_id)


@router.get("/api/reports/doctor-summary")
def doctor_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_doctor_visit_summary(db, current_user)
