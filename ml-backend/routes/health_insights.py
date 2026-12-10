"""Health insights, analytics, and exportable report routes."""

from __future__ import annotations

import csv
import io
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pymongo.database import Database

from database.connection import get_database
from schemas.prediction_schema import HealthInsightsRequest, HealthInsightsResponse
from services.auth_service import get_current_user, get_optional_current_user
from services.health_insights_service import (
    generate_health_insights,
    get_cycle_analytics,
    get_dashboard_analytics,
    get_reports_summary,
)
from services.symptom_service import analyze_user_symptoms
from services.user_service import export_user_data

router = APIRouter(tags=["Insights & Analytics"])


@router.post("/api/health-insights", response_model=HealthInsightsResponse)
def post_health_insights(
    payload: HealthInsightsRequest,
    current_user: Optional[dict[str, Any]] = Depends(get_optional_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return generate_health_insights(db, payload, current_user=current_user)


@router.get("/api/analytics/dashboard")
def analytics_dashboard(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_dashboard_analytics(db, current_user["id"])


@router.get("/api/analytics/cycles")
def analytics_cycles(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_cycle_analytics(db, current_user["id"])


@router.get("/api/analytics/symptoms")
def analytics_symptoms(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return analyze_user_symptoms(db, current_user["id"])


@router.get("/api/reports/summary")
def reports_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_reports_summary(db, current_user["id"])


@router.get("/api/reports/export")
def reports_export(
    format: Literal["json", "csv"] = Query(default="json"),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
):
    export_payload = export_user_data(db, current_user["id"])
    if format == "json":
        return JSONResponse(
            content=export_payload,
            headers={"Content-Disposition": 'attachment; filename="flowsense-report.json"'},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "record_type",
            "date",
            "end_date",
            "cycle_length_days",
            "period_duration_days",
            "symptom_or_activity",
            "severity",
            "estimated_phase",
            "notes_or_description",
        ]
    )
    for c in export_payload["cycle_records"]:
        writer.writerow(
            [
                "cycle",
                c.get("period_start_date", ""),
                c.get("period_end_date", "") or "",
                c.get("cycle_length", "") if c.get("cycle_length") is not None else "",
                c.get("period_duration", "") if c.get("period_duration") is not None else "",
                "",
                "",
                "",
                c.get("notes", "") or "",
            ]
        )
    for s in export_payload["symptom_records"]:
        writer.writerow(
            [
                "symptom",
                s.get("recorded_date", ""),
                "",
                "",
                "",
                s.get("symptom_type", ""),
                s.get("severity", ""),
                s.get("estimated_cycle_phase", "") or "",
                s.get("notes", "") or "",
            ]
        )
    for w in export_payload["wellness_logs"]:
        writer.writerow(
            [
                "wellness",
                w.get("recorded_date", ""),
                "",
                "",
                "",
                w.get("activity_type", ""),
                "",
                "",
                w.get("description", ""),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="flowsense-report.csv"'},
    )
