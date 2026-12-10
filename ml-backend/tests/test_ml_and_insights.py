"""ML prediction, symptom analytics, wellness, health insights, reports, and migration tests."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from database.collections import MODEL_METADATA
from scripts.migrate_sqlite_to_mongo import migrate_sqlite_to_mongo


def test_prediction_insufficient_data_does_not_assume_28_days(client, auth_headers):
    # 0 cycles
    p0 = client.post("/api/predictions/generate", headers=auth_headers)
    assert p0.status_code == 201
    assert p0.json()["status"] == "insufficient_data"
    assert p0.json()["predicted_period_date"] is None

    # 1 cycle only
    client.post(
        "/api/cycles",
        json={"period_start_date": "2026-11-01", "period_end_date": "2026-11-05"},
        headers=auth_headers,
    )
    p1 = client.post("/api/predictions/generate", headers=auth_headers)
    assert p1.status_code == 201
    assert p1.json()["status"] == "insufficient_data"
    assert p1.json()["predicted_period_date"] is None


def test_ml_prediction_and_evaluation_with_sufficient_history(client, auth_headers, mock_db):
    # Seed 8 realistic cycles (7 completed intervals: 29, 30, 31, 29, 30, 30, 31)
    intervals = [29, 30, 31, 29, 30, 30, 31]
    start = date(2026, 3, 1)
    dates = [start]
    for gap in intervals:
        dates.append(dates[-1] + timedelta(days=gap))

    for d in dates:
        res = client.post(
            "/api/cycles",
            json={
                "period_start_date": d.isoformat(),
                "period_end_date": (d + timedelta(days=4)).isoformat(),
            },
            headers=auth_headers,
        )
        assert res.status_code == 201

    pred = client.post("/api/predictions/generate", headers=auth_headers)
    assert pred.status_code == 201
    body = pred.json()
    assert body["status"] in {"predicted", "baseline_estimate"}
    assert body["predicted_period_date"] is not None
    assert body["predicted_date_range"]["start"] <= body["predicted_period_date"] <= body["predicted_date_range"]["end"]
    assert body["evaluation_metrics"]["evaluated"] is True
    assert body["evaluation_metrics"]["model_mae"] is not None
    assert body["evaluation_metrics"]["model_rmse"] is not None
    assert body["uncertainty_information"]["margin_days"] >= 2

    # Check model metadata stored without personal user_id
    meta = mock_db[MODEL_METADATA].find_one()
    if body["status"] == "predicted":
        assert meta is not None
        assert "user_id" not in meta


def test_symptoms_wellness_health_insights_and_reports(client, auth_headers):
    client.post(
        "/api/cycles",
        json={"period_start_date": "2026-10-01", "period_end_date": "2026-10-05"},
        headers=auth_headers,
    )
    client.post(
        "/api/cycles",
        json={"period_start_date": "2026-10-31", "period_end_date": "2026-11-04"},
        headers=auth_headers,
    )

    s1 = client.post(
        "/api/symptoms",
        json={
            "symptom_type": "cramps",
            "severity": 4,
            "recorded_date": "2026-10-31",
            "notes": "Day 1 cramps",
        },
        headers=auth_headers,
    )
    assert s1.status_code == 201
    assert s1.json()["estimated_cycle_phase"] == "menstrual"
    assert s1.json()["cycle_id"] is not None

    s2 = client.post(
        "/api/symptoms",
        json={
            "symptom_type": "fatigue",
            "severity": 3,
            "recorded_date": "2026-11-01",
        },
        headers=auth_headers,
    )
    assert s2.status_code == 201

    w1 = client.post(
        "/api/wellness",
        json={
            "activity_type": "hydration",
            "description": "2.2L water intake",
            "recorded_date": "2026-11-01",
        },
        headers=auth_headers,
    )
    assert w1.status_code == 201

    dash = client.get("/api/analytics/dashboard", headers=auth_headers)
    assert dash.status_code == 200
    dash_json = dash.json()
    assert dash_json["cycle_overview"]["average_cycle_length"] == 30.0
    assert dash_json["symptom_analytics"]["total_records"] == 2
    assert len(dash_json["wellness_summary"]["recommendations"]) >= 1

    insights_auth = client.post(
        "/api/health-insights",
        json={"include_recommendations": True},
        headers=auth_headers,
    )
    assert insights_auth.status_code == 200
    assert insights_auth.json()["source"] == "mongodb_user_records"

    insights_stateless = client.post(
        "/api/health-insights",
        json={
            "last_period_start": "2026-11-01",
            "historical_cycle_lengths": [28, 29, 30, 29, 28],
            "symptoms": [{"symptom_type": "bloating", "severity": 3}],
            "cycle_phase": "luteal",
        },
    )
    assert insights_stateless.status_code == 200
    assert insights_stateless.json()["source"] == "request_payload"
    assert insights_stateless.json()["prediction"]["predicted_period_date"] is not None

    rep_summary = client.get("/api/reports/summary", headers=auth_headers)
    assert rep_summary.status_code == 200
    assert len(rep_summary.json()["monthly_reports"]) >= 1

    csv_res = client.get("/api/reports/export?format=csv", headers=auth_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "cramps" in csv_res.text


def test_sqlite_to_mongo_migration_idempotent(tmp_path, mock_db):
    db_file = tmp_path / "legacy_flowsense.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT, password_hash TEXT)")
    conn.execute(
        "CREATE TABLE cycle_records (id INTEGER PRIMARY KEY, user_id INTEGER, period_start_date TEXT, period_end_date TEXT, notes TEXT)"
    )
    conn.execute(
        "CREATE TABLE symptom_records (id INTEGER PRIMARY KEY, user_id INTEGER, cycle_id INTEGER, symptom_type TEXT, severity INTEGER, recorded_date TEXT, notes TEXT)"
    )
    conn.execute(
        "INSERT INTO users VALUES (1, 'Legacy User', 'legacy@example.com', 'hashed_pw')"
    )
    conn.execute(
        "INSERT INTO cycle_records VALUES (10, 1, '2026-09-01', '2026-09-05', 'Migrated cycle 1')"
    )
    conn.execute(
        "INSERT INTO cycle_records VALUES (11, 1, '2026-09-30', '2026-10-04', 'Migrated cycle 2')"
    )
    conn.execute(
        "INSERT INTO symptom_records VALUES (100, 1, 10, 'cramps', 4, '2026-09-01', 'Mild')"
    )
    conn.commit()
    conn.close()

    first_report = migrate_sqlite_to_mongo(db_file, mock_db)
    assert first_report["verified"] is True
    assert first_report["users"]["inserted"] == 1
    assert first_report["cycle_records"]["inserted"] == 2
    assert first_report["symptom_records"]["inserted"] == 1

    # Re-running must be idempotent (0 duplicates inserted)
    second_report = migrate_sqlite_to_mongo(db_file, mock_db)
    assert second_report["verified"] is True
    assert second_report["users"]["inserted"] == 0
    assert second_report["users"]["skipped_existing"] == 1
    assert second_report["cycle_records"]["skipped_existing"] == 2
    assert second_report["symptom_records"]["skipped_existing"] == 1
