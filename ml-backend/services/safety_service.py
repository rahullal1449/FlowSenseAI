"""SOS trusted contacts, alert dispatch, red-flag safety alerts, medication tracking, and doctor-visit brief."""

from __future__ import annotations

import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Any, Optional
from urllib.parse import quote

import httpx
from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from database.collections import (
    CYCLE_RECORDS,
    EMERGENCY_CONTACTS,
    MEDICATION_LOGS,
    SOS_ALERTS,
    SYMPTOM_RECORDS,
)
from database.serializers import parse_object_id, serialize_doc, serialize_docs, utc_now
from schemas.safety_schema import (
    EmergencyContactCreate,
    EmergencyContactUpdate,
    MedicationLogCreate,
    SOSTriggerRequest,
)
from services.cycle_service import compute_cycle_overview
from services.symptom_service import analyze_symptoms_from_records

MAX_EMERGENCY_CONTACTS = 3


def _clean_phone_digits(phone: str, keep_plus: bool = True) -> str:
    stripped = phone.strip()
    has_plus = keep_plus and stripped.startswith("+")
    digits = re.sub(r"\D", "", stripped)
    return f"+{digits}" if has_plus else digits


# ---------------------------------------------------------------------------
# 1. SOS Trusted Contacts (Max 3) & Alert Triggering
# ---------------------------------------------------------------------------


def list_emergency_contacts(db: Database, user_id: str) -> dict[str, Any]:
    docs = list(
        db[EMERGENCY_CONTACTS]
        .find({"user_id": user_id})
        .sort([("priority", ASCENDING), ("created_at", ASCENDING)])
    )
    return {
        "items": serialize_docs(docs),
        "total": len(docs),
        "max_contacts": MAX_EMERGENCY_CONTACTS,
    }


def create_emergency_contact(
    db: Database, user_id: str, payload: EmergencyContactCreate
) -> dict[str, Any]:
    count = db[EMERGENCY_CONTACTS].count_documents({"user_id": user_id})
    if count >= MAX_EMERGENCY_CONTACTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can save up to {MAX_EMERGENCY_CONTACTS} trusted emergency contacts.",
        )

    now = utc_now()
    doc = {
        "user_id": user_id,
        "name": payload.name,
        "relationship": payload.relationship,
        "phone": payload.phone,
        "email": str(payload.email).lower() if payload.email else None,
        "priority": payload.priority,
        "created_at": now,
        "updated_at": now,
    }
    res = db[EMERGENCY_CONTACTS].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_emergency_contact(
    db: Database, user_id: str, contact_id: str, payload: EmergencyContactUpdate
) -> dict[str, Any]:
    oid = parse_object_id(contact_id, "contact_id")
    existing = db[EMERGENCY_CONTACTS].find_one({"_id": oid, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")

    updates: dict[str, Any] = {"updated_at": utc_now()}
    if payload.name is not None:
        updates["name"] = payload.name
    if payload.relationship is not None:
        updates["relationship"] = payload.relationship
    if payload.phone is not None:
        updates["phone"] = payload.phone
    if "email" in payload.model_fields_set:
        updates["email"] = str(payload.email).lower() if payload.email else None
    if payload.priority is not None:
        updates["priority"] = payload.priority

    db[EMERGENCY_CONTACTS].update_one({"_id": oid, "user_id": user_id}, {"$set": updates})
    updated = db[EMERGENCY_CONTACTS].find_one({"_id": oid, "user_id": user_id})
    serialized = serialize_doc(updated)
    assert serialized is not None
    return serialized


def delete_emergency_contact(db: Database, user_id: str, contact_id: str) -> dict[str, Any]:
    oid = parse_object_id(contact_id, "contact_id")
    res = db[EMERGENCY_CONTACTS].delete_one({"_id": oid, "user_id": user_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency contact not found.")
    return {"deleted": True, "id": contact_id}


def _attempt_twilio_sms(to_phone: str, body_text: str) -> tuple[bool, str]:
    sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    from_num = os.getenv("TWILIO_FROM_NUMBER", "").strip()
    if not (sid and token and from_num):
        return False, "twilio_not_configured"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    try:
        resp = httpx.post(
            url,
            data={"To": to_phone, "From": from_num, "Body": body_text},
            auth=(sid, token),
            timeout=8.0,
        )
        if 200 <= resp.status_code < 300:
            return True, "sms_sent"
        return False, f"twilio_http_{resp.status_code}"
    except Exception:
        return False, "twilio_request_failed"


def trigger_sos_alert(
    db: Database,
    user: dict[str, Any],
    payload: SOSTriggerRequest,
) -> dict[str, Any]:
    user_id = user["id"]
    if payload.contact_id:
        oid = parse_object_id(payload.contact_id, "contact_id")
        contact = db[EMERGENCY_CONTACTS].find_one({"_id": oid, "user_id": user_id})
        if not contact:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected contact not found.")
    else:
        contact = db[EMERGENCY_CONTACTS].find_one(
            {"user_id": user_id},
            sort=[("priority", ASCENDING), ("created_at", ASCENDING)],
        )
        if not contact:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No trusted contacts saved yet. Add up to 3 emergency contacts first.",
            )

    parts = [
        f"FlowSenseAI SOS Alert from {user.get('name', 'FlowSense User')}: {payload.reason}."
    ]
    if payload.notes:
        parts.append(f"Details: {payload.notes}.")
    if payload.location_hint:
        parts.append(f"Location note: {payload.location_hint}.")
    parts.append("Please check in as soon as possible.")
    alert_message = " ".join(parts)

    phone_e164 = _clean_phone_digits(contact["phone"], keep_plus=True)
    wa_digits = _clean_phone_digits(contact["phone"], keep_plus=False)
    encoded_msg = quote(alert_message)

    sms_uri = f"sms:{phone_e164}?body={encoded_msg}"
    tel_uri = f"tel:{phone_e164}"
    whatsapp_url = f"https://wa.me/{wa_digits}?text={encoded_msg}"

    sent_via_twilio, twilio_status = _attempt_twilio_sms(phone_e164, alert_message)
    delivery_mode = "server_sms_twilio" if sent_via_twilio else "client_sms_handoff"
    alert_status = "sent" if sent_via_twilio else "ready_for_device_send"

    now = utc_now()
    alert_doc = {
        "user_id": user_id,
        "contact_id": str(contact["_id"]),
        "contact_name": contact["name"],
        "contact_relationship": contact["relationship"],
        "contact_phone": contact["phone"],
        "contact_priority": contact.get("priority", 1),
        "reason": payload.reason,
        "notes": payload.notes,
        "location_hint": payload.location_hint,
        "alert_message": alert_message,
        "delivery_mode": delivery_mode,
        "provider_status": twilio_status,
        "status": alert_status,
        "sms_uri": sms_uri,
        "tel_uri": tel_uri,
        "whatsapp_url": whatsapp_url,
        "triggered_at": now,
    }
    res = db[SOS_ALERTS].insert_one(alert_doc)
    alert_doc["_id"] = res.inserted_id
    serialized = serialize_doc(alert_doc)
    assert serialized is not None
    return serialized


def list_sos_alerts(db: Database, user_id: str, limit: int = 20) -> dict[str, Any]:
    docs = list(
        db[SOS_ALERTS]
        .find({"user_id": user_id})
        .sort("triggered_at", DESCENDING)
        .limit(limit)
    )
    return {"items": serialize_docs(docs), "total": len(docs)}


# ---------------------------------------------------------------------------
# 2. Red-Flag Symptom & Heavy-Flow Safety Alerts (Non-Diagnostic)
# ---------------------------------------------------------------------------


def evaluate_red_flag_alerts(db: Database, user_id: str) -> dict[str, Any]:
    """Check user's logged symptoms and cycles for non-diagnostic urgent-care awareness prompts."""
    today = datetime.now(timezone.utc).date()
    recent_cutoff = (today - timedelta(days=14)).isoformat()

    severe_symptoms = list(
        db[SYMPTOM_RECORDS]
        .find(
            {
                "user_id": user_id,
                "severity": 5,
                "recorded_date": {"$gte": recent_cutoff},
            }
        )
        .sort("recorded_date", DESCENDING)
    )

    cycles = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", DESCENDING)
    )

    alerts: list[dict[str, Any]] = []

    if severe_symptoms:
        latest = severe_symptoms[0]
        alerts.append(
            {
                "code": "severe_symptom_5_of_5",
                "title": "Severe Symptom Logged (5/5) — When to Seek Care",
                "trigger_summary": f"You logged severity 5/5 for {latest['symptom_type'].replace('_', ' ')} on {latest['recorded_date']}.",
                "guidance": (
                    "Sudden, severe pelvic pain, fever, dizziness, fainting, or chest/breathing discomfort warrants prompt medical attention. "
                    "If you feel unsafe or unwell right now, reach out to a trusted contact or local emergency services (e.g., 112 / 911)."
                ),
            }
        )

    prolonged = [c for c in cycles if c.get("period_duration") is not None and int(c["period_duration"]) > 8]
    if prolonged:
        latest_p = prolonged[0]
        alerts.append(
            {
                "code": "prolonged_bleeding_over_8_days",
                "title": "Prolonged Period Duration Logged (>8 Days)",
                "trigger_summary": f"A period starting {latest_p['period_start_date']} lasted {latest_p['period_duration']} days.",
                "guidance": (
                    "Bleeding lasting longer than 8 days—or soaking through pads/tampons every 1–2 hours—should be discussed with a clinician "
                    "to check for anemia or underlying causes."
                ),
            }
        )

    extended_gap = [c for c in cycles if "extended_gap_over_90_days" in c.get("data_quality_flags", [])]
    if extended_gap:
        alerts.append(
            {
                "code": "extended_cycle_gap_over_90_days",
                "title": "Extended Cycle Gap Logged (>90 Days)",
                "trigger_summary": "Your cycle history includes a gap longer than 90 days between logged periods.",
                "guidance": (
                    "Missing periods for 90+ days (outside pregnancy) is worth reviewing with a doctor or gynecologist."
                ),
            }
        )

    contact_count = db[EMERGENCY_CONTACTS].count_documents({"user_id": user_id})

    return {
        "has_alerts": len(alerts) > 0,
        "alerts": alerts,
        "trusted_contacts_count": contact_count,
        "disclaimer": (
            "Safety prompts are informational reminders based on your self-logged severity or duration thresholds. "
            "FlowSenseAI does not diagnose medical emergencies or conditions."
        ),
    }


# ---------------------------------------------------------------------------
# 3. Medication, Supplement & Hydration Tracking
# ---------------------------------------------------------------------------


def create_medication_log(
    db: Database, user_id: str, payload: MedicationLogCreate
) -> dict[str, Any]:
    doc = {
        "user_id": user_id,
        "item_name": payload.item_name,
        "category": payload.category,
        "dosage_or_amount": payload.dosage_or_amount,
        "taken_date": payload.taken_date.isoformat(),
        "time_of_day": payload.time_of_day,
        "notes": payload.notes,
        "created_at": utc_now(),
    }
    res = db[MEDICATION_LOGS].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def list_medication_logs(
    db: Database, user_id: str, page: int = 1, limit: int = 25
) -> dict[str, Any]:
    query = {"user_id": user_id}
    all_meds = list(
        db[MEDICATION_LOGS]
        .find(query)
        .sort([("taken_date", DESCENDING), ("created_at", DESCENDING)])
    )
    total = len(all_meds)
    skip = (page - 1) * limit
    page_items = all_meds[skip : skip + limit]

    # Compare logged symptom severity on days with vs without routine logs
    med_dates = {m["taken_date"] for m in all_meds}
    symptoms = list(db[SYMPTOM_RECORDS].find({"user_id": user_id}))
    on_med_sev = [int(s["severity"]) for s in symptoms if s.get("recorded_date") in med_dates]
    off_med_sev = [int(s["severity"]) for s in symptoms if s.get("recorded_date") not in med_dates]

    if on_med_sev and off_med_sev:
        comparison = {
            "has_comparison": True,
            "avg_severity_on_routine_days": round(mean(on_med_sev), 2),
            "avg_severity_other_days": round(mean(off_med_sev), 2),
            "note": "Observed association only; does not establish medical effectiveness or causation.",
        }
    else:
        comparison = {
            "has_comparison": False,
            "note": "Log routines and symptoms across multiple days to compare comfort patterns.",
        }

    cat_counts = Counter(m["category"] for m in all_meds)
    return {
        "items": serialize_docs(page_items),
        "total": total,
        "page": page,
        "limit": limit,
        "category_breakdown": [{"category": k, "count": v} for k, v in cat_counts.most_common()],
        "comfort_comparison": comparison,
    }


def delete_medication_log(db: Database, user_id: str, med_id: str) -> dict[str, Any]:
    oid = parse_object_id(med_id, "med_id")
    res = db[MEDICATION_LOGS].delete_one({"_id": oid, "user_id": user_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication log not found.")
    return {"deleted": True, "id": med_id}


# ---------------------------------------------------------------------------
# 4. Doctor-Visit Summary Mode (Printable 6-Cycle Clinical Brief)
# ---------------------------------------------------------------------------


def get_doctor_visit_summary(db: Database, user: dict[str, Any]) -> dict[str, Any]:
    """Generate a concise 1-page clinical handover summary of the last 6 cycles, symptoms, meds & PCOS notes."""
    user_id = user["id"]
    overview = compute_cycle_overview(db, user_id)

    last_six_cycles = serialize_docs(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", DESCENDING)
        .limit(6)
    )
    valid_lengths = overview.get("valid_cycle_lengths", [])

    all_symptoms = serialize_docs(
        db[SYMPTOM_RECORDS]
        .find({"user_id": user_id})
        .sort("recorded_date", DESCENDING)
    )
    symptom_analysis = analyze_symptoms_from_records(all_symptoms)
    pcos_notes = [s for s in all_symptoms if s.get("symptom_type") == "pcos_observation"][:10]

    recent_meds = serialize_docs(
        db[MEDICATION_LOGS]
        .find({"user_id": user_id})
        .sort("taken_date", DESCENDING)
        .limit(12)
    )

    red_flags = evaluate_red_flag_alerts(db, user_id)

    return {
        "generated_at": utc_now().isoformat(),
        "patient_name": user.get("name"),
        "cycle_statistics": {
            "total_cycles_recorded": overview.get("total_cycles", 0),
            "average_cycle_length_days": overview.get("average_cycle_length"),
            "cycle_length_range_days": (
                {"min": min(valid_lengths), "max": max(valid_lengths)} if valid_lengths else None
            ),
            "cycle_variability_std_days": overview.get("cycle_length_std"),
            "average_period_duration_days": overview.get("average_period_duration"),
            "regularity_summary": overview.get("regularity_summary"),
        },
        "last_six_cycles": last_six_cycles,
        "top_symptoms": symptom_analysis.get("severity_by_type", [])[:6],
        "pcos_self_reported_notes": pcos_notes,
        "recent_medications_and_supplements": recent_meds,
        "safety_flags": red_flags.get("alerts", []),
        "clinical_disclaimer": (
            "Patient-reported cycle and symptom tracking summary exported from FlowSenseAI for discussion with a qualified healthcare clinician. "
            "Not a medical diagnosis or laboratory test."
        ),
    }
