"""Authentication, profile, preferences, data export, and account deletion routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pymongo.database import Database

from database.connection import get_database
from schemas.user_schema import (
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserPreferencesResponse,
    UserPreferencesUpdate,
    UserProfileUpdate,
    UserRegister,
    UserResponse,
)
from services.auth_service import get_current_user
from services.user_service import (
    delete_user_account,
    export_user_data,
    get_user_preferences,
    login_user,
    refresh_session,
    register_user,
    update_user_preferences,
    update_user_profile,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Database = Depends(get_database)) -> dict[str, Any]:
    return register_user(db, payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Database = Depends(get_database)) -> dict[str, Any]:
    return login_user(db, payload)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshTokenRequest, db: Database = Depends(get_database)) -> dict[str, Any]:
    return refresh_session(db, payload.refresh_token)


@router.get("/me", response_model=UserResponse)
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(
    payload: UserProfileUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return update_user_profile(db, current_user["id"], payload)


@router.get("/preferences", response_model=UserPreferencesResponse)
def get_preferences(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return get_user_preferences(db, current_user["id"])


@router.put("/preferences", response_model=UserPreferencesResponse)
def put_preferences(
    payload: UserPreferencesUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return update_user_preferences(db, current_user["id"], payload)


@router.get("/export")
def export_my_data(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> JSONResponse:
    data = export_user_data(db, current_user["id"])
    return JSONResponse(
        content=data,
        headers={"Content-Disposition": 'attachment; filename="flowsense-health-export.json"'},
    )


@router.delete("/account")
def delete_my_account(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_database),
) -> dict[str, Any]:
    return delete_user_account(db, current_user["id"])
