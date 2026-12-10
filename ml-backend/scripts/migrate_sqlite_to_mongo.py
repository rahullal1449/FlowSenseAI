"""Idempotent, verifiable SQLite-to-MongoDB Atlas migration utility."""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any

# Allow running directly as a script from ml-backend/
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from database.collections import CYCLE_RECORDS, SYMPTOM_RECORDS, USERS
from database.connection import close_mongo_connection, connect_to_mongo
from database.serializers import utc_now
from services.cycle_service import _recalculate_user_cycles

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("flowsense.migration")


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    )
    return cur.fetchone() is not None


def migrate_sqlite_to_mongo(sqlite_path: Path, db: Any) -> dict[str, Any]:
    """Migrate users, cycle records, and symptom records from SQLite into MongoDB idempotently."""
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    now = utc_now()

    report: dict[str, Any] = {
        "users": {"source": 0, "inserted": 0, "skipped_existing": 0},
        "cycle_records": {"source": 0, "inserted": 0, "skipped_existing": 0},
        "symptom_records": {"source": 0, "inserted": 0, "skipped_existing": 0},
        "errors": [],
        "verified": False,
    }

    user_id_map: dict[Any, str] = {}
    cycle_id_map: dict[Any, str] = {}

    try:
        if _table_exists(conn, "users"):
            rows = conn.execute("SELECT * FROM users").fetchall()
            report["users"]["source"] = len(rows)
            for row in rows:
                row_dict = dict(row)
                email = str(row_dict.get("email", "")).strip().lower()
                if not email:
                    report["errors"].append("Skipped user record missing email.")
                    continue
                existing = db[USERS].find_one({"email": email})
                if existing:
                    user_id_map[row_dict["id"]] = str(existing["_id"])
                    report["users"]["skipped_existing"] += 1
                    continue
                doc = {
                    "name": str(row_dict.get("name") or "FlowSense User"),
                    "email": email,
                    "password_hash": str(row_dict.get("password_hash") or ""),
                    "is_active": bool(row_dict.get("is_active", 1)),
                    "created_at": now,
                    "updated_at": now,
                }
                res = db[USERS].insert_one(doc)
                user_id_map[row_dict["id"]] = str(res.inserted_id)
                report["users"]["inserted"] += 1

        cycle_table = (
            "cycle_records"
            if _table_exists(conn, "cycle_records")
            else ("cycles" if _table_exists(conn, "cycles") else None)
        )
        if cycle_table:
            rows = conn.execute(f"SELECT * FROM {cycle_table}").fetchall()
            report["cycle_records"]["source"] = len(rows)
            touched_users: set[str] = set()
            for row in rows:
                row_dict = dict(row)
                mongo_uid = user_id_map.get(row_dict.get("user_id"))
                start_date = str(row_dict.get("period_start_date", ""))[:10]
                if not mongo_uid or not start_date:
                    report["errors"].append("Skipped cycle record missing user mapping or start date.")
                    continue
                existing = db[CYCLE_RECORDS].find_one(
                    {"user_id": mongo_uid, "period_start_date": start_date}
                )
                if existing:
                    cycle_id_map[row_dict["id"]] = str(existing["_id"])
                    report["cycle_records"]["skipped_existing"] += 1
                    continue
                end_raw = row_dict.get("period_end_date")
                doc = {
                    "user_id": mongo_uid,
                    "period_start_date": start_date,
                    "period_end_date": str(end_raw)[:10] if end_raw else None,
                    "cycle_length": row_dict.get("cycle_length"),
                    "period_duration": row_dict.get("period_duration"),
                    "is_complete": False,
                    "data_quality_flags": [],
                    "notes": row_dict.get("notes"),
                    "created_at": now,
                    "updated_at": now,
                }
                res = db[CYCLE_RECORDS].insert_one(doc)
                cycle_id_map[row_dict["id"]] = str(res.inserted_id)
                report["cycle_records"]["inserted"] += 1
                touched_users.add(mongo_uid)

            for uid in touched_users:
                _recalculate_user_cycles(db, uid)

        symptom_table = (
            "symptom_records"
            if _table_exists(conn, "symptom_records")
            else ("symptoms" if _table_exists(conn, "symptoms") else None)
        )
        if symptom_table:
            rows = conn.execute(f"SELECT * FROM {symptom_table}").fetchall()
            report["symptom_records"]["source"] = len(rows)
            for row in rows:
                row_dict = dict(row)
                mongo_uid = user_id_map.get(row_dict.get("user_id"))
                rec_date = str(row_dict.get("recorded_date", ""))[:10]
                stype = str(row_dict.get("symptom_type", "other")).strip().lower().replace(" ", "_")
                if not mongo_uid or not rec_date:
                    report["errors"].append("Skipped symptom record missing user mapping or date.")
                    continue
                existing = db[SYMPTOM_RECORDS].find_one(
                    {
                        "user_id": mongo_uid,
                        "recorded_date": rec_date,
                        "symptom_type": stype,
                    }
                )
                if existing:
                    report["symptom_records"]["skipped_existing"] += 1
                    continue
                doc = {
                    "user_id": mongo_uid,
                    "cycle_id": cycle_id_map.get(row_dict.get("cycle_id")),
                    "symptom_type": stype,
                    "severity": int(row_dict.get("severity") or 3),
                    "recorded_date": rec_date,
                    "estimated_cycle_phase": None,
                    "notes": row_dict.get("notes"),
                    "created_at": now,
                    "updated_at": now,
                }
                db[SYMPTOM_RECORDS].insert_one(doc)
                report["symptom_records"]["inserted"] += 1

        # Verify counts match migrated + skipped expectations
        users_ok = (report["users"]["inserted"] + report["users"]["skipped_existing"]) == report["users"]["source"]
        cycles_ok = (
            report["cycle_records"]["inserted"] + report["cycle_records"]["skipped_existing"]
        ) == report["cycle_records"]["source"]
        symptoms_ok = (
            report["symptom_records"]["inserted"] + report["symptom_records"]["skipped_existing"]
        ) == report["symptom_records"]["source"]
        report["verified"] = bool(users_ok and cycles_ok and symptoms_ok and len(report["errors"]) == 0)

        logger.info(
            "Migration finished: users=%s cycles=%s symptoms=%s verified=%s",
            report["users"],
            report["cycle_records"],
            report["symptom_records"],
            report["verified"],
        )
        return report
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate legacy SQLite FlowSense data into MongoDB Atlas.")
    parser.add_argument("--sqlite-path", required=True, help="Path to legacy SQLite .db file")
    args = parser.parse_args()

    db = connect_to_mongo()
    try:
        report = migrate_sqlite_to_mongo(Path(args.sqlite_path), db)
        return 0 if report["verified"] else 1
    finally:
        close_mongo_connection()


if __name__ == "__main__":
    raise SystemExit(main())
