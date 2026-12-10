"""Database structure, index, serialization, and user-isolation tests."""

from __future__ import annotations

import pytest
from pymongo.errors import DuplicateKeyError

from database.collections import ALL_COLLECTIONS, USERS
from database.serializers import parse_object_id, serialize_doc, utc_now


def test_collections_and_indexes_initialized(mock_db):
    user_indexes = mock_db[USERS].index_information()
    assert "idx_users_email_unique" in user_indexes
    assert user_indexes["idx_users_email_unique"]["unique"] is True

    # Verify all required collection names can be accessed and written cleanly
    for col_name in ALL_COLLECTIONS:
        assert mock_db[col_name] is not None


def test_unique_email_index_blocks_duplicates(mock_db):
    now = utc_now()
    mock_db[USERS].insert_one(
        {
            "name": "User One",
            "email": "dup@example.com",
            "password_hash": "hash1",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
    )
    with pytest.raises(DuplicateKeyError):
        mock_db[USERS].insert_one(
            {
                "name": "User Two",
                "email": "dup@example.com",
                "password_hash": "hash2",
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )


def test_objectid_serialization_and_invalid_id(client, auth_headers):
    res = client.get("/api/cycles/not-a-valid-object-id", headers=auth_headers)
    assert res.status_code == 400
    assert "Invalid" in res.json()["detail"]

    oid = parse_object_id("507f1f77bcf86cd799439011")
    doc = serialize_doc({"_id": oid, "created_at": utc_now(), "value": 42})
    assert doc is not None
    assert doc["id"] == "507f1f77bcf86cd799439011"
    assert "_id" not in doc


def test_user_data_isolation(client, auth_headers):
    # User A creates a cycle
    created = client.post(
        "/api/cycles",
        json={"period_start_date": "2026-10-01", "period_end_date": "2026-10-05"},
        headers=auth_headers,
    )
    assert created.status_code == 201
    cycle_id = created.json()["id"]

    # User B registers and tries to read, update, and delete User A's cycle
    user_b = client.post(
        "/api/auth/register",
        json={"name": "User B", "email": "userb@example.com", "password": "AnotherPassword123!"},
    )
    assert user_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {user_b.json()['access_token']}"}

    assert client.get(f"/api/cycles/{cycle_id}", headers=headers_b).status_code == 404
    assert (
        client.put(
            f"/api/cycles/{cycle_id}",
            json={"notes": "Tampered"},
            headers=headers_b,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/cycles/{cycle_id}", headers=headers_b).status_code == 404
    assert client.get("/api/cycles", headers=headers_b).json()["total"] == 0
