"""Menstrual cycle CRUD, validation, recalculation, and phase estimation service."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from statistics import mean, stdev
from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import ASCENDING
from pymongo.database import Database

from database.collections import CYCLE_RECORDS, SYMPTOM_RECORDS
from database.serializers import parse_object_id, serialize_doc, utc_now
from schemas.cycle_schema import CycleCreate, CycleUpdate

MIN_VALID_CYCLE_DAYS = 15
MAX_VALID_CYCLE_DAYS = 90


def _parse_iso_date(value: str | date) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value)[:10])


def _today_utc() -> date:
    return datetime.now(timezone.utc).date()


def _check_overlap(
    start_a: date,
    end_a: Optional[date],
    start_b: date,
    end_b: Optional[date],
) -> bool:
    eff_end_a = end_a or start_a
    eff_end_b = end_b or start_b
    return start_a <= eff_end_b and start_b <= eff_end_a


def _recalculate_user_cycles(db: Database, user_id: str) -> list[dict[str, Any]]:
    """Recalculate cycle_length, period_duration, completeness, and quality flags for all user cycles."""
    docs = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", ASCENDING)
    )
    if not docs:
        return []

    now = utc_now()
    for idx, doc in enumerate(docs):
        start_d = _parse_iso_date(doc["period_start_date"])
        end_d = _parse_iso_date(doc["period_end_date"]) if doc.get("period_end_date") else None
        period_duration = (end_d - start_d).days + 1 if end_d else None

        cycle_length: Optional[int] = None
        flags: list[str] = []

        if end_d is None:
            flags.append("missing_end_date")

        if idx + 1 < len(docs):
            next_start = _parse_iso_date(docs[idx + 1]["period_start_date"])
            interval = (next_start - start_d).days
            cycle_length = interval
            if interval < MIN_VALID_CYCLE_DAYS:
                flags.append("short_interval_under_15_days")
            elif interval > MAX_VALID_CYCLE_DAYS:
                flags.append("extended_gap_over_90_days")

        is_complete = end_d is not None and cycle_length is not None

        db[CYCLE_RECORDS].update_one(
            {"_id": doc["_id"]},
            {
                "$set": {
                    "period_duration": period_duration,
                    "cycle_length": cycle_length,
                    "is_complete": is_complete,
                    "data_quality_flags": flags,
                    "updated_at": now,
                }
            },
        )
        doc["period_duration"] = period_duration
        doc["cycle_length"] = cycle_length
        doc["is_complete"] = is_complete
        doc["data_quality_flags"] = flags
        doc["updated_at"] = now

    return docs


def _validate_cycle_conflicts(
    db: Database,
    user_id: str,
    start_d: date,
    end_d: Optional[date],
    exclude_cycle_id: Optional[str] = None,
) -> None:
    if start_d > _today_utc() + timedelta(days=1):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="period_start_date cannot be in the future.",
        )
    if end_d is not None and end_d > _today_utc() + timedelta(days=1):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="period_end_date cannot be in the future.",
        )

    existing = list(db[CYCLE_RECORDS].find({"user_id": user_id}))
    start_str = start_d.isoformat()
    for doc in existing:
        if exclude_cycle_id and str(doc["_id"]) == exclude_cycle_id:
            continue
        other_start = _parse_iso_date(doc["period_start_date"])
        other_end = _parse_iso_date(doc["period_end_date"]) if doc.get("period_end_date") else None
        if doc["period_start_date"] == start_str:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A cycle record already exists starting on {start_str}.",
            )
        if _check_overlap(start_d, end_d, other_start, other_end):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cycle dates overlap with an existing recorded cycle.",
            )


def create_cycle(db: Database, user_id: str, payload: CycleCreate) -> dict[str, Any]:
    """Create a new cycle record for the authenticated user and recalculate cycle intervals."""
    _validate_cycle_conflicts(db, user_id, payload.period_start_date, payload.period_end_date)
    now = utc_now()
    doc = {
        "user_id": user_id,
        "period_start_date": payload.period_start_date.isoformat(),
        "period_end_date": payload.period_end_date.isoformat() if payload.period_end_date else None,
        "cycle_length": None,
        "period_duration": None,
        "is_complete": False,
        "data_quality_flags": [],
        "notes": payload.notes,
        "created_at": now,
        "updated_at": now,
    }
    res = db[CYCLE_RECORDS].insert_one(doc)
    recalculated = _recalculate_user_cycles(db, user_id)
    target = next((item for item in recalculated if item["_id"] == res.inserted_id), None)
    serialized = serialize_doc(target)
    assert serialized is not None
    return serialized


def list_cycles(
    db: Database, user_id: str, page: int = 1, limit: int = 20
) -> dict[str, Any]:
    """List paginated menstrual cycle records for the user, newest first."""
    all_docs = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", -1)
    )
    total = len(all_docs)
    skip = (page - 1) * limit
    page_docs = all_docs[skip : skip + limit]

    warnings: list[str] = []
    if any("missing_end_date" in d.get("data_quality_flags", []) for d in all_docs):
        warnings.append("One or more cycles are missing an end date.")
    if any("short_interval_under_15_days" in d.get("data_quality_flags", []) for d in all_docs):
        warnings.append("Detected a cycle interval shorter than 15 days; please verify dates.")
    if any("extended_gap_over_90_days" in d.get("data_quality_flags", []) for d in all_docs):
        warnings.append(
            "Detected a gap longer than 90 days between logged periods (possibly an unlogged cycle or extended irregularity)."
        )

    return {
        "items": [serialize_doc(d) for d in page_docs if d is not None],
        "total": total,
        "page": page,
        "limit": limit,
        "warnings": warnings,
    }


def get_cycle(db: Database, user_id: str, cycle_id: str) -> dict[str, Any]:
    """Fetch a single cycle record owned by the authenticated user."""
    oid = parse_object_id(cycle_id, "cycle_id")
    doc = db[CYCLE_RECORDS].find_one({"_id": oid, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle record not found.")
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def update_cycle(
    db: Database, user_id: str, cycle_id: str, payload: CycleUpdate
) -> dict[str, Any]:
    """Update a cycle record owned by the user and recalculate cycle lengths."""
    oid = parse_object_id(cycle_id, "cycle_id")
    existing = db[CYCLE_RECORDS].find_one({"_id": oid, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle record not found.")

    new_start = payload.period_start_date or _parse_iso_date(existing["period_start_date"])
    if "period_end_date" in payload.model_fields_set:
        new_end = payload.period_end_date
    else:
        new_end = _parse_iso_date(existing["period_end_date"]) if existing.get("period_end_date") else None

    if new_end is not None:
        if new_end < new_start:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="period_end_date cannot be earlier than period_start_date.",
            )
        if (new_end - new_start).days + 1 > 30:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Period duration exceeds 30 days.",
            )

    _validate_cycle_conflicts(db, user_id, new_start, new_end, exclude_cycle_id=cycle_id)

    update_fields: dict[str, Any] = {
        "period_start_date": new_start.isoformat(),
        "period_end_date": new_end.isoformat() if new_end else None,
        "updated_at": utc_now(),
    }
    if "notes" in payload.model_fields_set:
        update_fields["notes"] = payload.notes

    db[CYCLE_RECORDS].update_one({"_id": oid, "user_id": user_id}, {"$set": update_fields})
    recalculated = _recalculate_user_cycles(db, user_id)
    target = next((item for item in recalculated if item["_id"] == oid), None)
    serialized = serialize_doc(target)
    assert serialized is not None
    return serialized


def delete_cycle(db: Database, user_id: str, cycle_id: str) -> dict[str, Any]:
    """Delete a cycle record owned by the user, unlink symptoms, and recalculate intervals."""
    oid = parse_object_id(cycle_id, "cycle_id")
    result = db[CYCLE_RECORDS].delete_one({"_id": oid, "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cycle record not found.")

    db[SYMPTOM_RECORDS].update_many(
        {"user_id": user_id, "cycle_id": cycle_id},
        {"$set": {"cycle_id": None, "updated_at": utc_now()}},
    )
    _recalculate_user_cycles(db, user_id)
    return {"deleted": True, "id": cycle_id}


def estimate_cycle_phase(
    cycle_day: int,
    estimated_cycle_length: float,
    period_duration: float = 5.0,
) -> dict[str, Any]:
    """Estimate menstrual cycle phase from cycle day and personalized cycle length."""
    if cycle_day <= 0:
        return {"phase": "unknown", "is_estimate": True, "note": "Cycle day must be positive."}

    ovulation_day = max(round(estimated_cycle_length - 14), round(period_duration) + 2)
    fertile_start = max(round(period_duration) + 1, ovulation_day - 5)
    fertile_end = ovulation_day + 1

    if cycle_day <= round(period_duration):
        phase = "menstrual"
    elif cycle_day < fertile_start:
        phase = "follicular"
    elif fertile_start <= cycle_day <= fertile_end:
        phase = "ovulatory"
    elif cycle_day <= round(estimated_cycle_length):
        phase = "luteal"
    else:
        phase = "extended_luteal_or_pending"

    return {
        "phase": phase,
        "estimated_ovulation_day": ovulation_day,
        "is_estimate": True,
    }


def compute_cycle_overview(db: Database, user_id: str) -> dict[str, Any]:
    """Compute real cycle overview metrics from the user's MongoDB records."""
    docs = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", ASCENDING)
    )
    if not docs:
        return {
            "has_data": False,
            "total_cycles": 0,
            "valid_intervals_count": 0,
            "current_cycle_day": None,
            "current_estimated_phase": None,
            "phase_is_estimate": True,
            "phase_basis": "No recorded cycles available.",
            "last_recorded_period": None,
            "average_cycle_length": None,
            "cycle_length_std": None,
            "average_period_duration": None,
            "regularity_summary": "No cycle history recorded yet. Log your first period start date to begin tracking.",
            "data_quality_warnings": [],
            "valid_cycle_lengths": [],
        }

    latest = docs[-1]
    latest_start = _parse_iso_date(latest["period_start_date"])
    today = _today_utc()
    current_cycle_day = max(1, (today - latest_start).days + 1)

    valid_lengths = [
        int(d["cycle_length"])
        for d in docs
        if d.get("cycle_length") is not None
        and MIN_VALID_CYCLE_DAYS <= int(d["cycle_length"]) <= MAX_VALID_CYCLE_DAYS
    ]
    all_raw_lengths = [int(d["cycle_length"]) for d in docs if d.get("cycle_length") is not None]
    durations = [int(d["period_duration"]) for d in docs if d.get("period_duration") is not None]

    avg_cycle = round(mean(valid_lengths), 1) if valid_lengths else None
    std_cycle = round(stdev(valid_lengths), 2) if len(valid_lengths) >= 2 else None
    avg_duration = round(mean(durations), 1) if durations else None

    if avg_cycle is not None:
        phase_info = estimate_cycle_phase(
            current_cycle_day,
            avg_cycle,
            avg_duration or 5.0,
        )
        current_phase = phase_info["phase"]
        phase_basis = f"Estimated from your {len(valid_lengths)} valid cycle interval(s) (avg {avg_cycle} days)."
    else:
        current_phase = "menstrual" if current_cycle_day <= (avg_duration or 5) else "insufficient_history"
        phase_basis = "Only 1 cycle recorded; at least 2 recorded period starts are needed for personalized phase estimation."

    if len(valid_lengths) == 0:
        regularity = "Insufficient completed cycles to assess regularity (need at least 2 period start dates)."
    elif len(valid_lengths) == 1:
        regularity = f"Single completed interval observed ({valid_lengths[0]} days); log more cycles to evaluate variation."
    else:
        assert std_cycle is not None
        spread = max(valid_lengths) - min(valid_lengths)
        if std_cycle <= 2.5 and spread <= 6:
            regularity = f"Consistent pattern observed (std dev {std_cycle} days, range {min(valid_lengths)}-{max(valid_lengths)} days)."
        elif std_cycle <= 5.5 and spread <= 12:
            regularity = f"Moderate cycle variation observed (std dev {std_cycle} days, range {min(valid_lengths)}-{max(valid_lengths)} days)."
        else:
            regularity = f"Notable cycle variability observed (std dev {std_cycle} days, range {min(valid_lengths)}-{max(valid_lengths)} days)."

    warnings: list[str] = []
    if len(all_raw_lengths) > len(valid_lengths):
        warnings.append("Some intervals outside 15-90 days were flagged and excluded from average calculations.")
    if any(d.get("period_end_date") is None for d in docs):
        warnings.append("One or more cycles do not have a recorded end date yet.")
    if current_cycle_day > 60:
        warnings.append(
            f"It has been {current_cycle_day} days since your last logged period start. Log any recent period if missed."
        )

    return {
        "has_data": True,
        "total_cycles": len(docs),
        "valid_intervals_count": len(valid_lengths),
        "current_cycle_day": current_cycle_day,
        "current_estimated_phase": current_phase,
        "phase_is_estimate": True,
        "phase_basis": phase_basis,
        "last_recorded_period": {
            "id": str(latest["_id"]),
            "period_start_date": latest["period_start_date"],
            "period_end_date": latest.get("period_end_date"),
            "period_duration": latest.get("period_duration"),
            "is_confirmed": True,
        },
        "average_cycle_length": avg_cycle,
        "cycle_length_std": std_cycle,
        "average_period_duration": avg_duration,
        "regularity_summary": regularity,
        "data_quality_warnings": warnings,
        "valid_cycle_lengths": valid_lengths,
    }


def find_cycle_for_date(db: Database, user_id: str, target_date: date) -> tuple[Optional[str], Optional[str]]:
    """Find the most recent cycle starting on or before target_date and estimate its phase."""
    docs = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", ASCENDING)
    )
    matched: Optional[dict[str, Any]] = None
    for doc in docs:
        start_d = _parse_iso_date(doc["period_start_date"])
        if start_d <= target_date:
            matched = doc
        else:
            break

    if not matched:
        return None, None

    start_d = _parse_iso_date(matched["period_start_date"])
    day_in_cycle = (target_date - start_d).days + 1
    valid_lengths = [
        int(d["cycle_length"])
        for d in docs
        if d.get("cycle_length") is not None
        and MIN_VALID_CYCLE_DAYS <= int(d["cycle_length"]) <= MAX_VALID_CYCLE_DAYS
    ]
    cycle_len = matched.get("cycle_length") or (mean(valid_lengths) if valid_lengths else None)
    if cycle_len is None:
        return str(matched["_id"]), ("menstrual" if day_in_cycle <= 5 else None)
    if day_in_cycle > MAX_VALID_CYCLE_DAYS:
        return str(matched["_id"]), None

    phase_info = estimate_cycle_phase(
        day_in_cycle,
        float(cycle_len),
        float(matched.get("period_duration") or 5.0),
    )
    return str(matched["_id"]), phase_info["phase"]
