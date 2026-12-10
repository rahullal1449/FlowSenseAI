"""Health insights, dashboard analytics, and exportable report services."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone
from statistics import mean
from typing import Any, Optional

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from database.collections import CYCLE_RECORDS, PREDICTIONS, SYMPTOM_RECORDS, WELLNESS_LOGS
from database.serializers import serialize_doc, serialize_docs, utc_now
from schemas.prediction_schema import HealthInsightsRequest
from services.cycle_service import (
    MAX_VALID_CYCLE_DAYS,
    MIN_VALID_CYCLE_DAYS,
    compute_cycle_overview,
)
from services.ml_engine import DISCLAIMER, run_cycle_prediction
from services.prediction_service import generate_and_store_prediction, get_latest_prediction
from services.safety_service import evaluate_red_flag_alerts
from services.symptom_service import analyze_symptoms_from_records, analyze_user_symptoms
from services.user_service import get_user_preferences
from services.wellness_service import build_wellness_recommendations, get_wellness_summary

MEDICAL_DISCLAIMER = (
    "FlowSenseAI provides educational menstrual tracking and statistical/ML pattern insights only. "
    "It does not provide medical diagnoses, clinical risk scores, or treatment recommendations. "
    "Consult a qualified healthcare professional for medical concerns."
)


def generate_health_insights(
    db: Database,
    payload: HealthInsightsRequest,
    current_user: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Power POST /api/health-insights using MongoDB user records or explicit payload inputs."""
    now_iso = utc_now().isoformat()

    if current_user and payload.historical_cycle_lengths is None and payload.last_period_start is None:
        user_id = current_user["id"]
        overview = compute_cycle_overview(db, user_id)
        prefs = get_user_preferences(db, user_id)
        allow_ml = prefs.get("privacy_preferences", {}).get("allow_ml_training_on_own_history", True)

        last_period = overview.get("last_recorded_period")
        last_start = (
            date.fromisoformat(last_period["period_start_date"])
            if last_period
            else None
        )
        valid_lengths = overview.get("valid_cycle_lengths", [])

        if payload.save_prediction and overview.get("has_data"):
            prediction = generate_and_store_prediction(db, user_id)
        else:
            prediction = run_cycle_prediction(
                last_period_start=last_start,
                valid_cycle_lengths=valid_lengths,
                allow_ml=allow_ml,
                persist_model_artifact=False,
            )

        if payload.symptoms is not None:
            symptom_records = [
                {
                    "symptom_type": s.symptom_type.strip().lower().replace(" ", "_"),
                    "severity": s.severity,
                    "recorded_date": (s.recorded_date or datetime.now(timezone.utc).date()).isoformat(),
                    "estimated_cycle_phase": payload.cycle_phase or overview.get("current_estimated_phase"),
                }
                for s in payload.symptoms
            ]
        else:
            symptom_records = list(
                db[SYMPTOM_RECORDS]
                .find({"user_id": user_id})
                .sort("recorded_date", DESCENDING)
            )

        symptom_patterns = analyze_symptoms_from_records(symptom_records)
        phase = payload.cycle_phase or overview.get("current_estimated_phase")
        recommendations = (
            build_wellness_recommendations(phase, symptom_records[:15], prefs)
            if payload.include_recommendations
            else []
        )

        return {
            "source": "mongodb_user_records",
            "cycle_summary": overview,
            "prediction": prediction,
            "symptom_patterns": symptom_patterns,
            "wellness_recommendations": recommendations,
            "medical_disclaimer": MEDICAL_DISCLAIMER,
            "generated_at": now_iso,
        }

    # Stateless / explicit payload path (preserves direct API compatibility)
    raw_lengths = payload.historical_cycle_lengths or []
    valid_lengths = [
        int(x) for x in raw_lengths if MIN_VALID_CYCLE_DAYS <= int(x) <= MAX_VALID_CYCLE_DAYS
    ]
    prediction = run_cycle_prediction(
        last_period_start=payload.last_period_start,
        valid_cycle_lengths=valid_lengths,
        allow_ml=True,
        persist_model_artifact=False,
    )

    symptom_records = [
        {
            "symptom_type": s.symptom_type.strip().lower().replace(" ", "_"),
            "severity": s.severity,
            "recorded_date": (s.recorded_date or datetime.now(timezone.utc).date()).isoformat(),
            "estimated_cycle_phase": payload.cycle_phase,
        }
        for s in (payload.symptoms or [])
    ]
    symptom_patterns = analyze_symptoms_from_records(symptom_records)
    avg_len = round(mean(valid_lengths), 1) if valid_lengths else None
    cycle_summary = {
        "has_data": payload.last_period_start is not None or len(valid_lengths) > 0,
        "valid_intervals_count": len(valid_lengths),
        "average_cycle_length": avg_len,
        "current_estimated_phase": payload.cycle_phase,
        "last_recorded_period": (
            {"period_start_date": payload.last_period_start.isoformat(), "is_confirmed": True}
            if payload.last_period_start
            else None
        ),
    }
    recommendations = (
        build_wellness_recommendations(payload.cycle_phase, symptom_records, None)
        if payload.include_recommendations
        else []
    )
    return {
        "source": "request_payload",
        "cycle_summary": cycle_summary,
        "prediction": prediction,
        "symptom_patterns": symptom_patterns,
        "wellness_recommendations": recommendations,
        "medical_disclaimer": MEDICAL_DISCLAIMER,
        "generated_at": now_iso,
    }


def get_dashboard_analytics(db: Database, user_id: str) -> dict[str, Any]:
    """Aggregate real dashboard overview, prediction, symptom analytics, and wellness summary."""
    overview = compute_cycle_overview(db, user_id)
    prefs = get_user_preferences(db, user_id)

    # Always compute fresh prediction view or fetch latest stored prediction;
    # if cycles were updated more recently than the latest stored prediction, refresh seamlessly.
    latest_pred = db[PREDICTIONS].find_one(
        {"user_id": user_id},
        sort=[("generated_at", DESCENDING)],
    )
    latest_cycle = db[CYCLE_RECORDS].find_one(
        {"user_id": user_id},
        sort=[("updated_at", DESCENDING)],
    )
    needs_refresh = (
        latest_cycle is not None
        and (
            latest_pred is None
            or latest_cycle.get("updated_at") > latest_pred.get("generated_at")
        )
    )
    if needs_refresh:
        prediction = generate_and_store_prediction(db, user_id)
    else:
        prediction = get_latest_prediction(db, user_id)

    recent_symptoms = list(
        db[SYMPTOM_RECORDS]
        .find({"user_id": user_id})
        .sort("recorded_date", DESCENDING)
        .limit(30)
    )
    symptom_analytics = analyze_user_symptoms(db, user_id)
    wellness_summary = get_wellness_summary(
        db,
        user_id,
        cycle_phase=overview.get("current_estimated_phase"),
        recent_symptoms=recent_symptoms,
        preferences=prefs,
    )

    red_flag_alerts = evaluate_red_flag_alerts(db, user_id)

    return {
        "cycle_overview": overview,
        "latest_prediction": prediction,
        "symptom_analytics": symptom_analytics,
        "wellness_summary": wellness_summary,
        "red_flag_alerts": red_flag_alerts,
        "preferences": prefs,
        "medical_disclaimer": MEDICAL_DISCLAIMER,
    }


def get_cycle_analytics(db: Database, user_id: str) -> dict[str, Any]:
    """Return chronological cycle history and trend series from MongoDB."""
    docs = list(
        db[CYCLE_RECORDS]
        .find({"user_id": user_id})
        .sort("period_start_date", ASCENDING)
    )
    overview = compute_cycle_overview(db, user_id)
    trend = [
        {
            "period_start_date": d["period_start_date"],
            "period_end_date": d.get("period_end_date"),
            "cycle_length": d.get("cycle_length"),
            "period_duration": d.get("period_duration"),
            "data_quality_flags": d.get("data_quality_flags", []),
        }
        for d in docs
    ]
    return {
        "overview": overview,
        "cycle_trend": trend,
        "total_cycles": len(docs),
    }


def get_reports_summary(db: Database, user_id: str) -> dict[str, Any]:
    """Build monthly combined health reports from MongoDB cycle, symptom, and wellness records."""
    cycles = serialize_docs(
        db[CYCLE_RECORDS].find({"user_id": user_id}).sort("period_start_date", DESCENDING)
    )
    symptoms = serialize_docs(
        db[SYMPTOM_RECORDS].find({"user_id": user_id}).sort("recorded_date", DESCENDING)
    )
    wellness = serialize_docs(
        db[WELLNESS_LOGS].find({"user_id": user_id}).sort("recorded_date", DESCENDING)
    )

    monthly: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "cycles_started": 0,
            "cycle_lengths": [],
            "period_durations": [],
            "symptom_logs": 0,
            "symptom_severities": [],
            "wellness_logs": 0,
        }
    )

    for c in cycles:
        m = str(c["period_start_date"])[:7]
        monthly[m]["cycles_started"] += 1
        if c.get("cycle_length") is not None:
            monthly[m]["cycle_lengths"].append(int(c["cycle_length"]))
        if c.get("period_duration") is not None:
            monthly[m]["period_durations"].append(int(c["period_duration"]))

    for s in symptoms:
        m = str(s["recorded_date"])[:7]
        monthly[m]["symptom_logs"] += 1
        monthly[m]["symptom_severities"].append(int(s["severity"]))

    for w in wellness:
        m = str(w["recorded_date"])[:7]
        monthly[m]["wellness_logs"] += 1

    monthly_reports = []
    for month_key in sorted(monthly.keys(), reverse=True):
        bucket = monthly[month_key]
        monthly_reports.append(
            {
                "month": month_key,
                "cycles_started": bucket["cycles_started"],
                "avg_cycle_length": round(mean(bucket["cycle_lengths"]), 1)
                if bucket["cycle_lengths"]
                else None,
                "avg_period_duration": round(mean(bucket["period_durations"]), 1)
                if bucket["period_durations"]
                else None,
                "symptom_logs": bucket["symptom_logs"],
                "avg_symptom_severity": round(mean(bucket["symptom_severities"]), 2)
                if bucket["symptom_severities"]
                else None,
                "wellness_logs": bucket["wellness_logs"],
            }
        )

    return {
        "generated_at": utc_now().isoformat(),
        "overview": compute_cycle_overview(db, user_id),
        "symptom_analytics": analyze_symptoms_from_records(symptoms),
        "monthly_reports": monthly_reports,
        "disclaimer": DISCLAIMER,
    }
