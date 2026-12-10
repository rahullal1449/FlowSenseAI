"""Schemas for SOS trusted contacts, SOS alerts, red-flag alerts, and medication/supplement logs."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

_PHONE_PATTERN = re.compile(r"^\+?[0-9\-\s()]{7,20}$")


class EmergencyContactCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    relationship: str = Field(..., min_length=2, max_length=50)
    phone: str = Field(..., min_length=7, max_length=20)
    email: Optional[EmailStr] = None
    priority: int = Field(default=1, ge=1, le=3)

    @field_validator("name", "relationship")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not _PHONE_PATTERN.match(cleaned):
            raise ValueError("Enter a valid phone number (7-20 digits, optional +, spaces, or dashes).")
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Phone number must contain 7 to 15 digits.")
        return cleaned


class EmergencyContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    relationship: Optional[str] = Field(default=None, min_length=2, max_length=50)
    phone: Optional[str] = Field(default=None, min_length=7, max_length=20)
    email: Optional[EmailStr] = None
    priority: Optional[int] = Field(default=None, ge=1, le=3)

    @field_validator("name", "relationship")
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not _PHONE_PATTERN.match(cleaned):
            raise ValueError("Enter a valid phone number (7-20 digits).")
        digits = re.sub(r"\D", "", cleaned)
        if len(digits) < 7 or len(digits) > 15:
            raise ValueError("Phone number must contain 7 to 15 digits.")
        return cleaned


class SOSTriggerRequest(BaseModel):
    contact_id: Optional[str] = None
    reason: str = Field(default="Urgent menstrual health or safety support requested", min_length=3, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=500)
    location_hint: Optional[str] = Field(default=None, max_length=200)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @field_validator("notes", "location_hint")
    @classmethod
    def clean_optional(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None


class MedicationLogCreate(BaseModel):
    item_name: str = Field(..., min_length=2, max_length=80)
    category: Literal["supplement", "medication", "pain_relief", "hydration"]
    dosage_or_amount: str = Field(..., min_length=1, max_length=60)
    taken_date: date
    time_of_day: Literal["morning", "afternoon", "evening", "bedtime", "as_needed"] = "morning"
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("item_name", "dosage_or_amount")
    @classmethod
    def clean_fields(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None
