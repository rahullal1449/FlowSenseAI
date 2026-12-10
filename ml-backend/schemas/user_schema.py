"""Schemas for authentication, user profiles, and user preferences."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Name must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class UserProfileUpdate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Name must contain at least 2 characters.")
        return cleaned


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    is_active: bool = True
    created_at: str
    updated_at: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class NotificationPreferences(BaseModel):
    period_reminder_enabled: bool = True
    period_reminder_days_before: int = Field(default=3, ge=1, le=14)
    hydration_reminder_enabled: bool = True
    sleep_reminder_enabled: bool = True


class DashboardPreferences(BaseModel):
    show_fertile_window: bool = True
    show_ovulation_estimate: bool = True
    compact_cards: bool = False


class PrivacyPreferences(BaseModel):
    allow_ml_training_on_own_history: bool = True
    include_notes_in_exports: bool = True


class UserPreferencesUpdate(BaseModel):
    notification_preferences: NotificationPreferences | None = None
    dashboard_preferences: DashboardPreferences | None = None
    privacy_preferences: PrivacyPreferences | None = None


class UserPreferencesResponse(BaseModel):
    id: str
    user_id: str
    notification_preferences: dict[str, Any]
    dashboard_preferences: dict[str, Any]
    privacy_preferences: dict[str, Any]
    updated_at: str
