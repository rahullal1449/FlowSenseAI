"""Symptom tracking CRUD and pattern analytics service."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from database.collections import CYCLE_RECORDS, SYMPTOM_RECORDS
from database.serializers import parse_object_id, serialize_doc, utc_now
from schemas.symptom_schema import SymptomCreate, SymptomUpdate
from services.cycle_service import find_cycle_for_date


def _validate_cycle_ownership(db: Database, user_id: str, cycle_id: str) -> str:
    oid = parse_object_id(cycle_id, "cycle_id")
    cycle_doc = db[CYCLE_RECORDS].find_one({"_id": oid, "user_id": user_id})
    if not cycle_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced cycle record not found.",
        )
    return str(cycle_doc["_id"])


def create_symptom(db: Database, user_id: str, payload: SymptomCreate) -> dict[str, Any]:
    """Create a symptom record for the authenticated user."""
    now = utc_now()
    if payload.cycle_id:
        cycle_id = _validate_cycle_ownership(db, user_id, payload.cycle_id)
        _, phase = find_cycle_for_date(db, user_id, payload.recorded_date)
    else:
        cycle_id, phase = find_cycle_for_date(db, user_id, payload.recorded_date)

    doc = {
        "user_id": user_id,
        "cycle_id": cycle_id,
        "symptom_type": payload.symptom_type,
        "severity": payload.severity,
        "recorded_date": payload.recorded_date.isoformat(),
        "estimated_cycle_phase": phase,
        "notes": payload.notes,
        "created_at": now,
        "updated_at": now,
    }
    res = db[SYMPTOM_RECORDS].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def list_symptoms(
    db: Database,
    user_id: str,
    page: int = 1,
    limit: int = 30,
    symptom_type: Optional[str] = None,
) -> dict[str, Any]:
    """List paginated symptom records for the authenticated user."""
    query: dict[str, Any] = {"user_id": user_id}
    if symptom_type:
        query["symptom_type"] = symptom_type.strip().lower().replace(" ", "_")

    total = db[SYMPTOM_RECORDS].count_documents(query)
    skip = (page - 1) * limit
    docs = list(
        db[SYMPTOM_RECORDS]
        .find(query)
        .sort([("recorded_date", DESCENDING), ("created_at", DESCENDING)])
        .skip(skip)
        .limit(limit)
    )
    return {
        "items": [serialize_doc(d) for d in docs if d is not None],
        "total": total,
        "page": page,
        "limit": limit,
    }


def update_symptom(
    db: Database, user_id: str, symptom_id: str, payload: SymptomUpdate
) -> dict[str, Any]:
    """Update a symptom record owned by the authenticated user."""
    oid = parse_object_id(symptom_id, "symptom_id")
    existing = db[SYMPTOM_RECORDS].find_one({"_id": oid, "user_id": user_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom record not found.")

    updates: dict[str, Any] = {"updated_at": utc_now()}
    if payload.symptom_type is not None:
        updates["symptom_type"] = payload.symptom_type
    if payload.severity is not None:
        updates["severity"] = payload.severity
    if payload.recorded_date is not None:
        updates["recorded_date"] = payload.recorded_date.isoformat()
        auto_cycle_id, auto_phase = find_cycle_for_date(db, user_id, payload.recorded_date)
        updates["estimated_cycle_phase"] = auto_phase
        if "cycle_id" not in payload.model_fields_set:
            updates["cycle_id"] = auto_cycle_id
    if "cycle_id" in payload.model_fields_set:
        if payload.cycle_id:
            updates["cycle_id"] = _validate_cycle_ownership(db, user_id, payload.cycle_id)
        else:
            updates["cycle_id"] = None
    if "notes" in payload.model_fields_set:
        updates["notes"] = payload.notes

    db[SYMPTOM_RECORDS].update_one({"_id": oid, "user_id": user_id}, {"$set": updates})
    updated = db[SYMPTOM_RECORDS].find_one({"_id": oid, "user_id": user_id})
    serialized = serialize_doc(updated)
    assert serialized is not None
    return serialized


def delete_symptom(db: Database, user_id: str, symptom_id: str) -> dict[str, Any]:
    """Delete a symptom record owned by the authenticated user."""
    oid = parse_object_id(symptom_id, "symptom_id")
    result = db[SYMPTOM_RECORDS].delete_one({"_id": oid, "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom record not found.")
    return {"deleted": True, "id": symptom_id}


def analyze_symptoms_from_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze symptom frequency, severity trends, historical comparison, monthly summaries, and phase patterns."""
    if not records:
        return {
            "total_records": 0,
            "frequency": [],
            "severity_by_type": [],
            "overall_average_severity": None,
            "severity_trend": [],
            "monthly_summaries": [],
            "historical_comparison": {
                "has_comparison": False,
                "message": "Log symptoms across multiple weeks to unlock historical comparisons.",
            },
            "cycle_phase_associations": [],
            "disclaimer": "Observed symptom patterns reflect personal log correlations only and do not establish medical causation.",
        }

    type_counts: Counter[str] = Counter()
    severities_by_type: dict[str, list[int]] = defaultdict(list)
    monthly_buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    phase_buckets: dict[str, Counter[str]] = defaultdict(Counter)
    phase_severities: dict[str, list[int]] = defaultdict(list)

    all_severities: list[int] = []
    dated_records: list[tuple[date, dict[str, Any]]] = []

    for rec in records:
        stype = str(rec.get("symptom_type", "other"))
        sev = int(rec.get("severity", 3))
        type_counts[stype] += 1
        severities_by_type[stype].append(sev)
        all_severities.append(sev)

        raw_date = rec.get("recorded_date")
        if raw_date:
            d_obj = date.fromisoformat(str(raw_date)[:10])
            dated_records.append((d_obj, rec))
            monthly_buckets[d_obj.strftime("%Y-%m")].append(rec)

        phase = rec.get("estimated_cycle_phase")
        if phase and phase not in {"unknown", "insufficient_history"}:
            phase_buckets[phase][stype] += 1
            phase_severities[phase].append(sev)

    total = len(records)
    frequency = [
        {
            "symptom_type": stype,
            "count": count,
            "percentage": round((count / total) * 100, 1),
        }
        for stype, count in type_counts.most_common()
    ]

    severity_by_type = [
        {
            "symptom_type": stype,
            "average_severity": round(mean(vals), 2),
            "max_severity": max(vals),
            "count": len(vals),
        }
        for stype, vals in sorted(
            severities_by_type.items(), key=lambda kv: mean(kv[1]), reverse=True
        )
    ]

    monthly_summaries = []
    severity_trend = []
    for month_key in sorted(monthly_buckets.keys()):
        items = monthly_buckets[month_key]
        m_sevs = [int(i.get("severity", 3)) for i in items]
        top_sym = Counter(i.get("symptom_type", "other") for i in items).most_common(1)[0][0]
        avg_sev = round(mean(m_sevs), 2)
        monthly_summaries.append(
            {
                "month": month_key,
                "total_logs": len(items),
                "average_severity": avg_sev,
                "most_frequent_symptom": top_sym,
            }
        )
        severity_trend.append(
            {
                "period": month_key,
                "average_severity": avg_sev,
                "log_count": len(items),
            }
        )

    today = datetime.now(timezone.utc).date()
    recent_cutoff = today - timedelta(days=30)
    prior_cutoff = today - timedelta(days=60)
    recent_items = [r for d, r in dated_records if d >= recent_cutoff]
    prior_items = [r for d, r in dated_records if prior_cutoff <= d < recent_cutoff]

    if recent_items and prior_items:
        recent_avg = round(mean(int(r.get("severity", 3)) for r in recent_items), 2)
        prior_avg = round(mean(int(r.get("severity", 3)) for r in prior_items), 2)
        delta = round(recent_avg - prior_avg, 2)
        historical_comparison = {
            "has_comparison": True,
            "recent_30_days_count": len(recent_items),
            "prior_30_days_count": len(prior_items),
            "recent_30_days_avg_severity": recent_avg,
            "prior_30_days_avg_severity": prior_avg,
            "severity_change": delta,
            "direction": "higher" if delta > 0.2 else ("lower" if delta < -0.2 else "stable"),
        }
    else:
        historical_comparison = {
            "has_comparison": False,
            "recent_30_days_count": len(recent_items),
            "prior_30_days_count": len(prior_items),
            "message": "Requires logs in both the current and prior 30-day windows for historical comparison.",
        }

    phase_associations = []
    if sum(sum(c.values()) for c in phase_buckets.values()) >= 3:
        for phase, counts in phase_buckets.items():
            top_items = [
                {"symptom_type": sym, "count": cnt}
                for sym, cnt in counts.most_common(3)
            ]
            phase_associations.append(
                {
                    "cycle_phase": phase,
                    "total_logs": sum(counts.values()),
                    "average_severity": round(mean(phase_severities[phase]), 2),
                    "top_symptoms": top_items,
                }
            )

    return {
        "total_records": total,
        "frequency": frequency,
        "severity_by_type": severity_by_type,
        "overall_average_severity": round(mean(all_severities), 2),
        "severity_trend": severity_trend,
        "monthly_summaries": monthly_summaries,
        "historical_comparison": historical_comparison,
        "cycle_phase_associations": phase_associations,
        "disclaimer": "Observed symptom patterns reflect personal log correlations only and do not establish medical causation.",
    }


def analyze_user_symptoms(db: Database, user_id: str) -> dict[str, Any]:
    """Fetch user's symptom records from MongoDB and analyze patterns."""
    docs = list(
        db[SYMPTOM_RECORDS]
        .find({"user_id": user_id})
        .sort("recorded_date", DESCENDING)
    )
    return analyze_symptoms_from_records(docs)
