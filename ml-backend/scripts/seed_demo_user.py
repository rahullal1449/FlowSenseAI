"""Idempotent script to seed a realistic demo user for FlowSenseAI testing."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from database.collections import USERS  # noqa: E402
from database.connection import close_mongo_connection, connect_to_mongo  # noqa: E402
from schemas.cycle_schema import CycleCreate  # noqa: E402
from schemas.safety_schema import EmergencyContactCreate, MedicationLogCreate  # noqa: E402
from schemas.symptom_schema import SymptomCreate, WellnessLogCreate  # noqa: E402
from schemas.user_schema import UserRegister  # noqa: E402
from services.cycle_service import create_cycle  # noqa: E402
from services.prediction_service import generate_and_store_prediction  # noqa: E402
from services.safety_service import create_emergency_contact, create_medication_log  # noqa: E402
from services.symptom_service import create_symptom  # noqa: E402
from services.user_service import register_user  # noqa: E402
from services.wellness_service import create_wellness_log  # noqa: E402

DEMO_EMAIL = "demo@flowsense.ai"
DEMO_PASSWORD = "DemoUser@2026"
DEMO_NAME = "Ananya Demo"


def seed_demo_user() -> None:
    db = connect_to_mongo()
    try:
        existing = db[USERS].find_one({"email": DEMO_EMAIL})
        if existing:
            print(f"Demo user already exists: {DEMO_EMAIL}")
            return

        reg = register_user(
            db,
            UserRegister(name=DEMO_NAME, email=DEMO_EMAIL, password=DEMO_PASSWORD),
        )
        user_id = reg["user"]["id"]

        # Seed 7 historical cycles with realistic variation (29, 30, 28, 31, 29, 30 days)
        today = date.today()
        intervals = [29, 30, 28, 31, 29, 30]
        latest_start = today - timedelta(days=18)
        starts = [latest_start]
        for gap in reversed(intervals):
            starts.insert(0, starts[0] - timedelta(days=gap))

        for s in starts:
            create_cycle(
                db,
                user_id,
                CycleCreate(
                    period_start_date=s,
                    period_end_date=s + timedelta(days=4),
                    notes="Seeded demo cycle",
                ),
            )

        # Seed symptoms across recent dates
        create_symptom(
            db,
            user_id,
            SymptomCreate(
                symptom_type="cramps",
                severity=4,
                recorded_date=latest_start + timedelta(days=1),
                notes="Day 2 lower abdominal cramps",
            ),
        )
        create_symptom(
            db,
            user_id,
            SymptomCreate(
                symptom_type="fatigue",
                severity=3,
                recorded_date=latest_start + timedelta(days=2),
                notes="Lower afternoon energy",
            ),
        )
        create_symptom(
            db,
            user_id,
            SymptomCreate(
                symptom_type="bloating",
                severity=2,
                recorded_date=today - timedelta(days=3),
                notes="Mild evening bloating",
            ),
        )
        create_symptom(
            db,
            user_id,
            SymptomCreate(
                symptom_type="pcos_observation",
                severity=2,
                recorded_date=today - timedelta(days=5),
                notes="Tracking skin & cycle spacing for annual checkup",
            ),
        )

        # Seed medication & wellness logs
        create_medication_log(
            db,
            user_id,
            MedicationLogCreate(
                item_name="Iron Supplement",
                category="supplement",
                dosage_or_amount="65mg",
                taken_date=today - timedelta(days=2),
                time_of_day="morning",
                notes="Taken after breakfast",
            ),
        )
        create_medication_log(
            db,
            user_id,
            MedicationLogCreate(
                item_name="Vitamin D3",
                category="supplement",
                dosage_or_amount="1000 IU",
                taken_date=today - timedelta(days=1),
                time_of_day="morning",
            ),
        )
        create_wellness_log(
            db,
            user_id,
            WellnessLogCreate(
                activity_type="hydration",
                description="2.2L water + herbal tea",
                recorded_date=today - timedelta(days=1),
            ),
        )

        # Seed 3 trusted SOS contacts (demo placeholder numbers)
        create_emergency_contact(
            db,
            user_id,
            EmergencyContactCreate(
                name="Priya Sharma",
                relationship="Mother",
                phone="+91 9876500001",
                priority=1,
            ),
        )
        create_emergency_contact(
            db,
            user_id,
            EmergencyContactCreate(
                name="Riya Verma",
                relationship="Sister",
                phone="+91 9876500002",
                priority=2,
            ),
        )
        create_emergency_contact(
            db,
            user_id,
            EmergencyContactCreate(
                name="Meera Nair",
                relationship="Close Friend",
                phone="+91 9876500003",
                priority=3,
            ),
        )

        # Generate initial ML prediction
        generate_and_store_prediction(db, user_id)
        print(f"Seeded demo account successfully: {DEMO_EMAIL}")
    finally:
        close_mongo_connection()


if __name__ == "__main__":
    seed_demo_user()
