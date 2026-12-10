"""Schemas for cycle predictions, ML evaluation, and POST /api/health-insights."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field


class DateRange(BaseModel):
    start: Optional[str] = None
    end: Optional[str] = None


class PredictionResponse(BaseModel):
    id: Optional[str] = None
    user_id: Optional[str] = None
    status: str  # "predicted" | "baseline_estimate" | "insufficient_data"
    predicted_period_date: Optional[str] = None
    predicted_date_range: Optional[DateRange] = None
    estimated_ovulation_window: Optional[DateRange] = None
    estimated_fertile_window: Optional[DateRange] = None
    predicted_cycle_length_days: Optional[float] = None
    prediction_method: str
    model_version: str
    evaluation_metrics: dict[str, Any] = Field(default_factory=dict)
    uncertainty_information: dict[str, Any] = Field(default_factory=dict)
    data_sufficiency: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str
    generated_at: str


class HealthInsightSymptomInput(BaseModel):
    symptom_type: str = Field(..., min_length=2, max_length=60)
    severity: int = Field(default=3, ge=1, le=5)
    recorded_date: Optional[date] = None


class HealthInsightsRequest(BaseModel):
    """Flexible request payload for POST /api/health-insights.

    If authenticated and fields are omitted, the backend reads the user's
    MongoDB Atlas cycle and symptom records directly.
    """

    last_period_start: Optional[date] = None
    historical_cycle_lengths: Optional[list[int]] = Field(default=None, max_length=60)
    symptoms: Optional[list[HealthInsightSymptomInput]] = Field(default=None, max_length=100)
    cycle_phase: Optional[str] = None
    include_recommendations: bool = True
    save_prediction: bool = False


class HealthInsightsResponse(BaseModel):
    source: str
    cycle_summary: dict[str, Any]
    prediction: dict[str, Any]
    symptom_patterns: dict[str, Any]
    wellness_recommendations: list[dict[str, Any]]
    medical_disclaimer: str
    generated_at: str
