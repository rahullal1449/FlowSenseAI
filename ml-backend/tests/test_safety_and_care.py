"""Automated tests for SOS 3-contact system, red-flag safety alerts, medication logs, and doctor brief."""

from __future__ import annotations

from datetime import date, timedelta


def test_sos_contacts_limit_trigger_and_isolation(client, auth_headers):
    # Cannot trigger SOS without contacts
    empty_trigger = client.post("/api/sos/trigger", json={}, headers=auth_headers)
    assert empty_trigger.status_code == 400

    # Add 3 trusted contacts
    ids = []
    for idx in range(1, 4):
        res = client.post(
            "/api/sos/contacts",
            json={
                "name": f"Trusted Person {idx}",
                "relationship": "Family",
                "phone": f"+91 987654321{idx}",
                "priority": idx,
            },
            headers=auth_headers,
        )
        assert res.status_code == 201
        ids.append(res.json()["id"])

    # 4th contact must be rejected
    fourth = client.post(
        "/api/sos/contacts",
        json={
            "name": "Fourth Person",
            "relationship": "Friend",
            "phone": "+91 9876543219",
            "priority": 3,
        },
        headers=auth_headers,
    )
    assert fourth.status_code == 400

    # Trigger SOS (defaults to Priority 1)
    trig = client.post(
        "/api/sos/trigger",
        json={"reason": "Severe menstrual cramps", "location_hint": "Home"},
        headers=auth_headers,
    )
    assert trig.status_code == 201
    body = trig.json()
    assert body["contact_name"] == "Trusted Person 1"
    assert body["delivery_mode"] in {"client_sms_handoff", "server_sms_twilio"}
    assert body["sms_uri"].startswith("sms:")
    assert body["tel_uri"].startswith("tel:")
    assert body["whatsapp_url"].startswith("https://wa.me/")

    # Alert history contains the triggered event
    hist = client.get("/api/sos/alerts", headers=auth_headers)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    # User B isolation
    reg_b = client.post(
        "/api/auth/register",
        json={"name": "Other User", "email": "other.sos@example.com", "password": "Password123!"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    assert client.delete(f"/api/sos/contacts/{ids[0]}", headers=headers_b).status_code == 404

    # Update and delete contact for User A
    upd = client.put(
        f"/api/sos/contacts/{ids[1]}",
        json={"relationship": "Sister"},
        headers=auth_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["relationship"] == "Sister"

    assert client.delete(f"/api/sos/contacts/{ids[2]}", headers=auth_headers).status_code == 200
    assert client.get("/api/sos/contacts", headers=auth_headers).json()["total"] == 2


def test_red_flag_alerts_medications_and_doctor_summary(client, auth_headers):
    today = date.today()

    # Create 7 cycles (1 prolonged 10-day period to trigger red-flag)
    start_dates = [today - timedelta(days=30 * i) for i in range(6, 0, -1)]
    for idx, d in enumerate(start_dates):
        duration_days = 9 if idx == len(start_dates) - 1 else 4
        res = client.post(
            "/api/cycles",
            json={
                "period_start_date": d.isoformat(),
                "period_end_date": (d + timedelta(days=duration_days)).isoformat(),
            },
            headers=auth_headers,
        )
        assert res.status_code == 201

    # Log severity 5/5 symptom today + another symptom on a medication day
    s_severe = client.post(
        "/api/symptoms",
        json={
            "symptom_type": "cramps",
            "severity": 5,
            "recorded_date": today.isoformat(),
            "notes": "Very strong pain",
        },
        headers=auth_headers,
    )
    assert s_severe.status_code == 201

    med_day = (today - timedelta(days=2)).isoformat()
    client.post(
        "/api/symptoms",
        json={
            "symptom_type": "fatigue",
            "severity": 2,
            "recorded_date": med_day,
        },
        headers=auth_headers,
    )
    client.post(
        "/api/symptoms",
        json={
            "symptom_type": "pcos_observation",
            "severity": 3,
            "recorded_date": med_day,
            "notes": "Discussing cycle spacing with clinician",
        },
        headers=auth_headers,
    )

    med = client.post(
        "/api/medications",
        json={
            "item_name": "Iron Supplement",
            "category": "supplement",
            "dosage_or_amount": "65mg",
            "taken_date": med_day,
            "time_of_day": "morning",
        },
        headers=auth_headers,
    )
    assert med.status_code == 201

    meds_list = client.get("/api/medications", headers=auth_headers).json()
    assert meds_list["total"] == 1
    assert meds_list["comfort_comparison"]["has_comparison"] is True

    # Red-flag checks
    flags = client.get("/api/safety/red-flags", headers=auth_headers).json()
    assert flags["has_alerts"] is True
    codes = {a["code"] for a in flags["alerts"]}
    assert "severe_symptom_5_of_5" in codes
    assert "prolonged_bleeding_over_8_days" in codes

    # Doctor-Visit Summary Mode (capped at last 6 cycles)
    brief = client.get("/api/reports/doctor-summary", headers=auth_headers)
    assert brief.status_code == 200
    b_json = brief.json()
    assert len(b_json["last_six_cycles"]) <= 6
    assert len(b_json["recent_medications_and_supplements"]) == 1
    assert len(b_json["pcos_self_reported_notes"]) == 1
    assert len(b_json["safety_flags"]) >= 2

    # Export and delete cleanup
    exp = client.get("/api/auth/export", headers=auth_headers).json()
    assert len(exp["medication_logs"]) == 1
    assert client.delete(f"/api/medications/{med.json()['id']}", headers=auth_headers).status_code == 200
