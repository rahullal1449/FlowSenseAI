"""Pytest fixtures with isolated in-memory MongoDB database."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import mongomock
import pytest
from fastapi.testclient import TestClient

os.environ["FLOWSENSE_USE_MONGOMOCK"] = "true"
os.environ["APP_ENV"] = "testing"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-sufficient-length-123456"

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from database.connection import set_database_override  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["flowsense_test"]
    set_database_override(db)
    yield db
    set_database_override(None)
    client.close()


@pytest.fixture()
def client(mock_db):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers(client):
    res = client.post(
        "/api/auth/register",
        json={"name": "Maya Patel", "email": "maya@example.com", "password": "StrongPassword123!"},
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
