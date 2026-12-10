"""Personalized educational wellness recommendations and wellness activity logs."""

from __future__ import annotations

from collections import Counter
from typing import Any, Optional

from pymongo import DESCENDING
from pymongo.database import Database

from database.collections import WELLNESS_LOGS
from database.serializers import serialize_doc, serialize_docs, utc_now
from schemas.symptom_schema import WellnessLogCreate

WELLNESS_DISCLAIMER = (
    "Wellness suggestions are general educational self-care tips and are not intended to diagnose, "
    "treat, cure, or prevent any medical condition."
)


def build_wellness_recommendations(
    cycle_phase: Optional[str],
    recent_symptoms: list[dict[str, Any]],
    preferences: Optional[dict[str, Any]] = None,
) -> list[dict[str, Any]]:
    """Generate educational self-care recommendations from recorded phase, symptoms, and preferences."""
    recs: list[dict[str, Any]] = []
    notif = (preferences or {}).get("notification_preferences", {})
    hydration_enabled = notif.get("hydration_reminder_enabled", True)
    sleep_enabled = notif.get("sleep_reminder_enabled", True)

    phase = (cycle_phase or "").lower()
    if phase == "menstrual":
        recs.append(
            {
                "category": "gentle_movement",
                "title": "Restorative Movement During Menstruation",
                "guidance": "Light stretching, gentle walking, or restorative yoga can feel supportive if energy is lower.",
                "basis": "Current estimated menstrual phase",
            }
        )
        recs.append(
            {
                "category": "nutrition",
                "title": "Iron-Rich & Warm Meals",
                "guidance": "Consider balanced meals with leafy greens, legumes, vitamin C sources, and warm fluids.",
                "basis": "Current estimated menstrual phase",
            }
        )
    elif phase == "follicular":
        recs.append(
            {
                "category": "gentle_movement",
                "title": "Gradual Activity Progression",
                "guidance": "Many people notice steadier energy in the follicular phase—moderate cardio or strength sessions may feel comfortable.",
                "basis": "Current estimated follicular phase",
            }
        )
    elif phase == "ovulatory":
        recs.append(
            {
                "category": "hydration",
                "title": "Hydration & Electrolyte Balance",
                "guidance": "Keep consistent water intake throughout the day, especially around warmer days or workouts.",
                "basis": "Current estimated ovulatory window",
            }
        )
    elif phase == "luteal":
        recs.append(
            {
                "category": "nutrition",
                "title": "Steady Blood-Sugar Snacks",
                "guidance": "Pairing complex carbohydrates with protein and magnesium-rich foods (nuts, seeds, whole grains) supports steady energy.",
                "basis": "Current estimated luteal phase",
            }
        )

    symptom_types = {str(s.get("symptom_type", "")).lower() for s in recent_symptoms}

    if "cramps" in symptom_types:
        recs.append(
            {
                "category": "self_care",
                "title": "Warmth & Comfort for Cramping",
                "guidance": "A warm heating pad on the lower abdomen and gentle pelvic stretches may help ease temporary discomfort.",
                "basis": "Logged cramps symptom",
            }
        )
    if "bloating" in symptom_types:
        recs.append(
            {
                "category": "hydration",
                "title": "Hydration & Mindful Fiber",
                "guidance": "Steady water intake, herbal teas (such as peppermint or ginger), and moderate sodium can support comfort during bloating.",
                "basis": "Logged bloating symptom",
            }
        )
    if "fatigue" in symptom_types or "energy_levels" in symptom_types or sleep_enabled:
        recs.append(
            {
                "category": "sleep",
                "title": "Consistent Sleep Wind-Down",
                "guidance": "Aim for 7-9 hours of sleep with a regular bedtime and reduced bright screens 30-60 minutes before rest.",
                "basis": "Logged fatigue/energy pattern or sleep reminder preference",
            }
        )
    if "headache" in symptom_types or hydration_enabled:
        recs.append(
            {
                "category": "hydration",
                "title": "Regular Hydration Check-Ins",
                "guidance": "Spacing water intake evenly across the morning and afternoon helps prevent dehydration-related sluggishness.",
                "basis": "Logged headache pattern or hydration reminder preference",
            }
        )
    if "mood_changes" in symptom_types:
        recs.append(
            {
                "category": "self_care",
                "title": "Low-Friction Stress Recovery",
                "guidance": "Brief outdoor daylight walks, journaling, or paced breathing can help track and navigate mood shifts.",
                "basis": "Logged mood changes",
            }
        )

    # Deduplicate by title while preserving order
    seen: set[str] = set()
    unique_recs: list[dict[str, Any]] = []
    for item in recs:
        if item["title"] not in seen:
            seen.add(item["title"])
            item["note"] = WELLNESS_DISCLAIMER
            unique_recs.append(item)

    if not unique_recs:
        unique_recs.append(
            {
                "category": "self_care",
                "title": "Consistent Daily Check-Ins",
                "guidance": "Log sleep, hydration, and cycle dates consistently so FlowSenseAI can tailor educational tips to your patterns.",
                "basis": "General wellness baseline",
                "note": WELLNESS_DISCLAIMER,
            }
        )

    return unique_recs


def create_wellness_log(db: Database, user_id: str, payload: WellnessLogCreate) -> dict[str, Any]:
    """Store a wellness activity entry for the authenticated user."""
    doc = {
        "user_id": user_id,
        "activity_type": payload.activity_type,
        "description": payload.description,
        "recorded_date": payload.recorded_date.isoformat(),
        "created_at": utc_now(),
    }
    res = db[WELLNESS_LOGS].insert_one(doc)
    doc["_id"] = res.inserted_id
    serialized = serialize_doc(doc)
    assert serialized is not None
    return serialized


def list_wellness_logs(
    db: Database, user_id: str, page: int = 1, limit: int = 20
) -> dict[str, Any]:
    """List paginated wellness logs for the authenticated user."""
    query = {"user_id": user_id}
    total = db[WELLNESS_LOGS].count_documents(query)
    skip = (page - 1) * limit
    docs = list(
        db[WELLNESS_LOGS]
        .find(query)
        .sort([("recorded_date", DESCENDING), ("created_at", DESCENDING)])
        .skip(skip)
        .limit(limit)
    )
    return {
        "items": serialize_docs(docs),
        "total": total,
        "page": page,
        "limit": limit,
    }


def get_wellness_summary(
    db: Database,
    user_id: str,
    cycle_phase: Optional[str] = None,
    recent_symptoms: Optional[list[dict[str, Any]]] = None,
    preferences: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Summarize user's logged wellness activities and tailored educational recommendations."""
    logs = list(
        db[WELLNESS_LOGS]
        .find({"user_id": user_id})
        .sort("recorded_date", DESCENDING)
    )
    counts = Counter(str(item.get("activity_type", "other")) for item in logs)
    recommendations = build_wellness_recommendations(
        cycle_phase=cycle_phase,
        recent_symptoms=recent_symptoms or [],
        preferences=preferences,
    )
    return {
        "total_logs": len(logs),
        "activity_breakdown": [{"activity_type": k, "count": v} for k, v in counts.most_common()],
        "recent_logs": serialize_docs(logs[:10]),
        "recommendations": recommendations,
        "disclaimer": WELLNESS_DISCLAIMER,
    }
