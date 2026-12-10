"""Schemas for menstrual cycle records and cycle analytics."""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class CycleCreate(BaseModel):
    period_start_date: date
    period_end_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self) -> "CycleCreate":
        if self.period_end_date is not None:
            if self.period_end_date < self.period_start_date:
                raise ValueError("period_end_date cannot be earlier than period_start_date.")
            duration = (self.period_end_date - self.period_start_date).days + 1
            if duration > 30:
                raise ValueError("Period duration exceeds 30 days. Please verify dates or consult a clinician.")
        if self.notes is not None:
            self.notes = self.notes.strip() or None
        return self


class CycleUpdate(BaseModel):
    period_start_date: Optional[date] = None
    period_end_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self) -> "CycleUpdate":
        if self.period_start_date is not None and self.period_end_date is not None:
            if self.period_end_date < self.period_start_date:
                raise ValueError("period_end_date cannot be earlier than period_start_date.")
            duration = (self.period_end_date - self.period_start_date).days + 1
            if duration > 30:
                raise ValueError("Period duration exceeds 30 days.")
        if self.notes is not None:
            self.notes = self.notes.strip() or None
        return self


class CycleResponse(BaseModel):
    id: str
    user_id: str
    period_start_date: str
    period_end_date: Optional[str] = None
    cycle_length: Optional[int] = None
    period_duration: Optional[int] = None
    is_complete: bool = False
    data_quality_flags: list[str] = Field(default_factory=list)
    notes: Optional[str] = None
    created_at: str
    updated_at: str


class CycleListResponse(BaseModel):
    items: list[CycleResponse]
    total: int
    page: int
    limit: int
    warnings: list[str] = Field(default_factory=list)
