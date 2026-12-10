"""Authentication, cycle calculations, and edge-case tests."""

from __future__ import annotations


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_auth_lifecycle_export_and_delete(client):
    # Duplicate registration blocked
    first = client.post(
        "/api/auth/register",
        json={"name": "Asha", "email": "asha@example.com", "password": "SecurePass99!"},
    )
    assert first.status_code == 201
    dup = client.post(
        "/api/auth/register",
        json={"name": "Asha", "email": "asha@example.com", "password": "SecurePass99!"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "asha@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login & refresh
    login = client.post(
        "/api/auth/login",
        json={"email": "asha@example.com", "password": "SecurePass99!"},
    )
    assert login.status_code == 200
    tokens = login.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "asha@example.com"
    assert "password_hash" not in me.json()

    refreshed = client.post(
        "/api/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    # Unauthorized request blocked
    assert client.get("/api/cycles").status_code == 401

    # Preferences update & export
    pref_res = client.put(
        "/api/auth/preferences",
        json={"dashboard_preferences": {"show_fertile_window": False, "show_ovulation_estimate": True, "compact_cards": True}},
        headers=headers,
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["dashboard_preferences"]["show_fertile_window"] is False

    export_res = client.get("/api/auth/export", headers=headers)
    assert export_res.status_code == 200
    assert export_res.json()["user"]["email"] == "asha@example.com"

    # Account deletion cascades and blocks subsequent token usage
    del_res = client.delete("/api/auth/account", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_cycle_calculations_and_validation(client, auth_headers):
    c1 = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-08-01", "period_end_date": "2026-08-05"},
        headers=auth_headers,
    )
    assert c1.status_code == 201
    assert c1.json()["period_duration"] == 5
    assert c1.json()["cycle_length"] is None

    c2 = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-08-31", "period_end_date": "2026-09-04"},
        headers=auth_headers,
    )
    assert c2.status_code == 201

    # Verify c1 now has calculated cycle_length = 30
    c1_updated = client.get(f"/api/cycles/{c1.json()['id']}", headers=auth_headers).json()
    assert c1_updated["cycle_length"] == 30
    assert c1_updated["is_complete"] is True

    # Overlapping dates rejected
    overlap = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-09-02", "period_end_date": "2026-09-06"},
        headers=auth_headers,
    )
    assert overlap.status_code == 409

    # Invalid end < start rejected
    bad_dates = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-10-10", "period_end_date": "2026-10-05"},
        headers=auth_headers,
    )
    assert bad_dates.status_code == 422

    # Missing end date flagged
    open_cycle = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-09-29"},
        headers=auth_headers,
    )
    assert open_cycle.status_code == 201
    assert "missing_end_date" in open_cycle.json()["data_quality_flags"]

    # Update end date resolves flag
    fixed = client.put(
        f"/api/cycles/{open_cycle.json()['id']}",
        json={"period_end_date": "2026-10-03"},
        headers=auth_headers,
    )
    assert fixed.status_code == 200
    assert fixed.json()["period_duration"] == 5
    assert "missing_end_date" not in fixed.json()["data_quality_flags"]

    # Deleting middle cycle recalculates c1 cycle_length
    del_mid = client.delete(f"/api/cycles/{c2.json()['id']}", headers=auth_headers)
    assert del_mid.status_code == 200
    c1_after = client.get(f"/api/cycles/{c1.json()['id']}", headers=auth_headers).json()
    assert c1_after["cycle_length"] == 59
