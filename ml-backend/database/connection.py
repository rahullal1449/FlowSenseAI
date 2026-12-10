"""MongoDB Atlas connection lifecycle management."""

from __future__ import annotations

import logging
from typing import Any

import certifi
from fastapi import HTTPException, status
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from config import get_settings
from database.indexes import ensure_indexes

logger = logging.getLogger("flowsense.database")

_client: Any = None
_db: Database | None = None


def _needs_tls(uri: str) -> bool:
    lowered = uri.lower()
    return (
        lowered.startswith("mongodb+srv://")
        or "tls=true" in lowered
        or "ssl=true" in lowered
    )


def connect_to_mongo() -> Database:
    """Initialize the singleton MongoDB client, verify connectivity, and ensure indexes."""
    global _client, _db

    if _db is not None:
        return _db

    settings = get_settings()

    if settings.use_mongomock:
        import mongomock

        _client = mongomock.MongoClient()
        _db = _client[settings.mongodb_database]
        ensure_indexes(_db)
        logger.info("Connected to isolated mongomock database '%s'.", settings.mongodb_database)
        return _db

    if not settings.mongodb_uri:
        raise RuntimeError(
            "MONGODB_URI is not configured. Set MONGODB_URI in ml-backend/.env before starting."
        )

    client_kwargs: dict[str, Any] = {
        "serverSelectionTimeoutMS": 5000,
        "connectTimeoutMS": 5000,
        "socketTimeoutMS": 15000,
    }
    if _needs_tls(settings.mongodb_uri):
        client_kwargs["tls"] = True
        client_kwargs["tlsCAFile"] = certifi.where()

    try:
        _client = MongoClient(settings.mongodb_uri, **client_kwargs)
        _client.admin.command("ping")
        _db = _client[settings.mongodb_database]
        ensure_indexes(_db)
        logger.info("Connected to MongoDB database '%s'.", settings.mongodb_database)
        return _db
    except PyMongoError as exc:
        logger.error("Failed to connect to MongoDB: %s", type(exc).__name__)
        if _client is not None:
            _client.close()
            _client = None
        _db = None
        raise RuntimeError("Unable to connect to MongoDB database. Check MONGODB_URI and network access.") from exc


def close_mongo_connection() -> None:
    """Close the singleton MongoDB client on application shutdown."""
    global _client, _db
    if _client is not None:
        try:
            _client.close()
        except Exception:  # pragma: no cover
            pass
    _client = None
    _db = None
    logger.info("MongoDB connection closed.")


def set_database_override(db: Database | None) -> None:
    """Override active database handle (used by automated test suites)."""
    global _db
    _db = db
    if db is not None:
        ensure_indexes(db)


def get_database() -> Database:
    """FastAPI dependency that returns the active MongoDB database instance."""
    if _db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is not initialized.",
        )
    return _db
