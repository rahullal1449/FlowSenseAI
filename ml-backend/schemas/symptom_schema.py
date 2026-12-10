"""Schemas for symptom tracking and PCOS self-reported observations."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

ALLOWED_SYMPTOMS = {
    "cramps",
    "headache",
    "fatigue",
    "bloating",
    "acne",
    "mood_changes",
    "energy_levels",
    "pcos_observation",
    "other",
}


class SymptomCreate(BaseModel):
    symptom_type: str = Field(..., min_length=2, max_length=60)
    severity: int = Field(..., ge=1, le=5)
    recorded_date: date
    cycle_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("symptom_type")
    @classmethod
    def normalize_symptom_type(cls, value: str) -> str:
        normalized = value.strip().lower().replace(" ", "_")
        if normalized not in ALLOWED_SYMPTOMS:
            raise ValueError(
                f"Unsupported symptom_type '{value}'. Allowed values: {', '.join(sorted(ALLOWED_SYMPTOMS))}."
            )
        return normalized

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None


class SymptomUpdate(BaseModel):
    symptom_type: Optional[str] = Field(default=None, min_length=2, max_length=60)
    severity: Optional[int] = Field(default=None, ge=1, le=5)
    recorded_date: Optional[date] = None
    cycle_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("symptom_type")
    @classmethod
    def normalize_symptom_type(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.strip().lower().replace(" ", "_")
        if normalized not in ALLOWED_SYMPTOMS:
            raise ValueError(
                f"Unsupported symptom_type '{value}'. Allowed values: {', '.join(sorted(ALLOWED_SYMPTOMS))}."
            )
        return normalized

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip() or None


class SymptomResponse(BaseModel):
    id: str
    user_id: str
    cycle_id: Optional[str] = None
    symptom_type: str
    severity: int
    recorded_date: str
    estimated_cycle_phase: Optional[str] = None
    notes: Optional[str] = None
    created_at: str
    updated_at: str


class SymptomListResponse(BaseModel):
    items: list[SymptomResponse]
    total: int
    page: int
    limit: int


class WellnessLogCreate(BaseModel):
    activity_type: Literal["hydration", "sleep", "nutrition", "gentle_movement", "self_care", "other"]
    description: str = Field(..., min_length=2, max_length=500)
    recorded_date: date

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Description must be at least 2 characters.")
        return cleaned


class WellnessLogResponse(BaseModel):
    id: str
    user_id: str
    activity_type: str
    description: str
    recorded_date: str
    created_at: str
