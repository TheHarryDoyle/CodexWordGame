import hashlib
import json
import math
import re
import sqlite3
import uuid
from calendar import monthrange
from datetime import date, datetime, time as datetime_time, timedelta
from typing import Dict, Optional


KHAN_STATS_IMPORT_SOURCE = "khan_stats_import"
EXTERNAL_STATS_IMPORT_SOURCE = "external_stats_import"
ROSETTA_FOCUS_IMPORT_SOURCE = "rosetta_focus_helper"
ROSETTA_FOCUS_TARGET_SECONDS = 30 * 60
ROSETTA_FOCUS_MAX_SECONDS = 12 * 60 * 60
ROSETTA_LANGUAGE = "Spanish (Latin America)"
MAX_SPANISH_TRANSCRIPT_CHARS = 120000

DEFAULT_ROUTINES = (
    {
        "key": "kindle",
        "name": "Reading",
        "description": "Local library reading and recall notes",
        "unit": "sections",
        "daily_target": 1,
        "external_url": "",
        "sort_order": 10,
    },
    {
        "key": "khan_academy",
        "name": "Khan Academy",
        "description": "Geometry, trigonometry, Algebra 2, equations, and stats work",
        "unit": "lessons",
        "daily_target": 1,
        "external_url": "https://www.khanacademy.org/",
        "sort_order": 20,
    },
    {
        "key": "codechef",
        "name": "CodeChef",
        "description": "Problems completed",
        "unit": "problems",
        "daily_target": 1,
        "external_url": "https://www.codechef.com/",
        "sort_order": 30,
    },
    {
        "key": "rosetta_stone",
        "name": "Rosetta Stone",
        "description": "Spanish focused practice",
        "unit": "sessions",
        "daily_target": 1,
        "external_url": "https://totale.rosettastone.com/plan",
        "sort_order": 40,
    },
    {
        "key": "duolingo",
        "name": "Duolingo",
        "description": "Language lesson practice",
        "unit": "lessons",
        "daily_target": 1,
        "external_url": "https://www.duolingo.com/learn",
        "sort_order": 50,
    },
)


class DailyOperationsStore:
    """Daily routine sessions stored alongside, but separate from, answer events."""

    def __init__(self, activity_store):
        self.activity_store = activity_store
        self.initialize()

    def connect(self):
        return self.activity_store.connect()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS daily_routines (
                    routine_key TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    unit TEXT NOT NULL,
                    daily_target REAL NOT NULL,
                    external_url TEXT NOT NULL,
                    sort_order INTEGER NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS routine_sessions (
                    session_id TEXT PRIMARY KEY,
                    routine_key TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL DEFAULT '',
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    quantity REAL NOT NULL DEFAULT 0,
                    note TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_routine_sessions_date
                    ON routine_sessions(local_date, routine_key, status);

                CREATE TABLE IF NOT EXISTS routine_focus_daily (
                    routine_key TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    focused_seconds REAL NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (routine_key, local_date)
                );

                CREATE TABLE IF NOT EXISTS routine_profiles (
                    routine_key TEXT PRIMARY KEY,
                    current_position TEXT NOT NULL DEFAULT '',
                    next_step TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS reading_notes (
                    note_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    note_type TEXT NOT NULL,
                    text TEXT NOT NULL DEFAULT '',
                    audio_path TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'saved',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_reading_notes_session
                    ON reading_notes(session_id, created_at);
                """
            )
            session_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(routine_sessions)").fetchall()
            }
            if "study_notes" not in session_columns:
                connection.execute(
                    "ALTER TABLE routine_sessions ADD COLUMN study_notes TEXT NOT NULL DEFAULT ''"
                )
            if "obsidian_path" not in session_columns:
                connection.execute(
                    "ALTER TABLE routine_sessions ADD COLUMN obsidian_path TEXT NOT NULL DEFAULT ''"
                )
            if "study_summary" not in session_columns:
                connection.execute(
                    "ALTER TABLE routine_sessions ADD COLUMN study_summary TEXT NOT NULL DEFAULT ''"
                )
            connection.executemany(
                """
                INSERT OR IGNORE INTO daily_routines (
                    routine_key, name, description, unit, daily_target,
                    external_url, sort_order, enabled
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                """,
                [
                    (
                        item["key"],
                        item["name"],
                        item["description"],
                        item["unit"],
                        item["daily_target"],
                        item["external_url"],
                        item["sort_order"],
                    )
                    for item in DEFAULT_ROUTINES
                ],
            )
            # Reading completion is section-based now; time remains useful context.
            connection.execute(
                """
                UPDATE daily_routines
                SET name = 'Reading',
                    description = 'Local library reading and recall notes',
                    unit = 'sections',
                    daily_target = 1,
                    external_url = ''
                WHERE routine_key = 'kindle'
                """
            )
            connection.execute(
                """
                UPDATE daily_routines
                SET description = 'Spanish focused practice',
                    unit = 'sessions',
                    daily_target = 1,
                    external_url = 'https://totale.rosettastone.com/plan'
                WHERE routine_key = 'rosetta_stone'
                """
            )
            connection.executemany(
                """
                INSERT OR IGNORE INTO routine_profiles(routine_key)
                VALUES (?)
                """,
                [(item["key"],) for item in DEFAULT_ROUTINES],
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO hub_metadata(key, value)
                VALUES ('daily_operations_started_date', ?)
                """,
                (date.today().isoformat(),),
            )

    def dashboard(self, target_date: Optional[date] = None) -> Dict:
        target_date = target_date or date.today()
        local_date = target_date.isoformat()
        month_prefix = target_date.strftime("%Y-%m")
        with self.connect() as connection:
            routines = connection.execute(
                "SELECT * FROM daily_routines WHERE enabled = 1 ORDER BY sort_order, routine_key"
            ).fetchall()
            sessions = connection.execute(
                """
                SELECT * FROM routine_sessions
                WHERE local_date LIKE ? AND status != 'cancelled'
                ORDER BY started_at
                """,
                (f"{month_prefix}%",),
            ).fetchall()
            notes_today = connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM reading_notes AS notes
                JOIN routine_sessions AS sessions ON sessions.session_id = notes.session_id
                WHERE sessions.local_date = ? AND notes.note_type != 'summary'
                """,
                (local_date,),
            ).fetchone()["count"]
            tracking_started = connection.execute(
                "SELECT value FROM hub_metadata WHERE key = 'daily_operations_started_date'"
            ).fetchone()
            profiles = {
                row["routine_key"]: dict(row)
                for row in connection.execute("SELECT * FROM routine_profiles").fetchall()
            }
            focus_rows = {
                row["routine_key"]: dict(row)
                for row in connection.execute(
                    "SELECT * FROM routine_focus_daily WHERE local_date = ?",
                    (local_date,),
                ).fetchall()
            }

        tracking_start_date = date.fromisoformat(
            tracking_started["value"] if tracking_started else local_date
        )
        month_start = target_date.replace(day=1)
        expected_start = max(month_start, tracking_start_date)
        expected_days_before_today = max(0, (target_date - expected_start).days)

        sessions_by_routine: Dict[str, list] = {}
        for row in sessions:
            sessions_by_routine.setdefault(row["routine_key"], []).append(dict(row))

        routine_rows = []
        today_completed = 0
        today_seconds = 0.0
        for routine in routines:
            routine = dict(routine)
            routine_sessions = sessions_by_routine.get(routine["routine_key"], [])
            profile = profiles.get(
                routine["routine_key"],
                {"current_position": "", "next_step": "", "updated_at": ""},
            )
            if routine["routine_key"] == "rosetta_stone":
                profile = {
                    "routine_key": "rosetta_stone",
                    "current_position": "",
                    "next_step": "",
                    "updated_at": "",
                }
            daily_totals: Dict[str, Dict] = {}
            active_session = None
            for session in routine_sessions:
                totals = daily_totals.setdefault(
                    session["local_date"], {"quantity": 0.0, "duration_seconds": 0.0}
                )
                if session["status"] == "completed":
                    totals["quantity"] += float(session["quantity"] or 0)
                    totals["duration_seconds"] += float(session["duration_seconds"] or 0)
                if session["local_date"] == local_date and session["status"] == "active":
                    active_session = self._public_session(session)

            today_totals = daily_totals.get(
                local_date, {"quantity": 0.0, "duration_seconds": 0.0}
            )
            progress = self._goal_progress(routine, today_totals)
            is_complete = progress >= float(routine["daily_target"])
            today_completed += int(is_complete)
            today_seconds += today_totals["duration_seconds"]
            completed_dates = {
                day
                for day, totals in daily_totals.items()
                if self._goal_progress(routine, totals) >= float(routine["daily_target"])
                and day <= local_date
            }
            completed_before_today = len({day for day in completed_dates if day < local_date})
            missed_before_today = max(0, expected_days_before_today - completed_before_today)
            routine_row = {
                "key": routine["routine_key"],
                "name": routine["name"],
                "description": routine["description"],
                "unit": routine["unit"],
                "daily_target": self._clean_number(routine["daily_target"]),
                "external_url": routine["external_url"],
                "profile": profile,
                "today_progress": round(progress, 1),
                "today_quantity": round(today_totals["quantity"], 1),
                "today_duration_seconds": round(today_totals["duration_seconds"], 1),
                "today_complete": is_complete,
                "active_session": active_session,
                "month_days_met": len(completed_dates),
                "month_days_missed": missed_before_today,
                "month_days_elapsed": target_date.day,
                "month_days_total": monthrange(target_date.year, target_date.month)[1],
            }
            if routine["routine_key"] == "rosetta_stone":
                routine_row["focus_tracking"] = self._rosetta_focus_payload(
                    focus_rows.get("rosetta_stone"),
                    daily_complete=is_complete,
                )
            routine_rows.append(routine_row)

        return {
            "date": local_date,
            "routines": routine_rows,
            "today": {
                "completed": today_completed,
                "total": len(routine_rows),
                "duration_seconds": round(today_seconds, 1),
                "reading_notes": int(notes_today or 0),
            },
            "voice": {
                "browser_recording_available": True,
                "upload_limit_mb": 32,
            },
        }

    def record_rosetta_focus(self, focused_seconds, target_date: Optional[date] = None) -> Dict:
        """Record a monotonic, local active-tab timer without reading Rosetta content."""
        self._get_routine("rosetta_stone")
        try:
            reported_seconds = float(focused_seconds)
        except (TypeError, ValueError) as exc:
            raise ValueError("Rosetta focused seconds must be a number.") from exc
        if not math.isfinite(reported_seconds) or reported_seconds < 0:
            raise ValueError("Rosetta focused seconds must be zero or greater.")

        reported_seconds = min(ROSETTA_FOCUS_MAX_SECONDS, round(reported_seconds, 2))
        local_day = target_date or date.today()
        local_date = local_day.isoformat()
        now = datetime.now()
        auto_completed = False
        session_id = ""

        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO routine_focus_daily(
                    routine_key, local_date, focused_seconds, updated_at, source
                ) VALUES ('rosetta_stone', ?, ?, ?, ?)
                ON CONFLICT(routine_key, local_date) DO UPDATE SET
                    focused_seconds = MAX(
                        routine_focus_daily.focused_seconds,
                        excluded.focused_seconds
                    ),
                    updated_at = excluded.updated_at,
                    source = excluded.source
                """,
                (
                    local_date,
                    reported_seconds,
                    now.isoformat(timespec="seconds"),
                    ROSETTA_FOCUS_IMPORT_SOURCE,
                ),
            )
            stored_focus = connection.execute(
                """
                SELECT focused_seconds FROM routine_focus_daily
                WHERE routine_key = 'rosetta_stone' AND local_date = ?
                """,
                (local_date,),
            ).fetchone()
            stored_seconds = float(stored_focus["focused_seconds"] or 0)

            completed = connection.execute(
                """
                SELECT session_id FROM routine_sessions
                WHERE routine_key = 'rosetta_stone'
                    AND local_date = ?
                    AND status = 'completed'
                ORDER BY completed_at DESC LIMIT 1
                """,
                (local_date,),
            ).fetchone()
            if completed:
                session_id = completed["session_id"]

            if stored_seconds >= ROSETTA_FOCUS_TARGET_SECONDS and not completed:
                completed_at = (
                    now
                    if local_day == now.date()
                    else datetime.combine(local_day, datetime_time(23, 59, 59))
                )
                note = (
                    "Rosetta Stone Spanish active-time goal met: "
                    f"{round(stored_seconds / 60, 1)} focused minutes. "
                    "Lesson content and completion were not inspected."
                )
                details = {
                    "automation_signal": "focused_active_tab_time",
                    "completion_evidence": "active_time_not_lesson_content",
                    "import_source": ROSETTA_FOCUS_IMPORT_SOURCE,
                    "progress_json_impact": "none",
                    "rosetta_language": ROSETTA_LANGUAGE,
                    "rosetta_focused_seconds": round(stored_seconds, 2),
                }
                active = connection.execute(
                    """
                    SELECT * FROM routine_sessions
                    WHERE routine_key = 'rosetta_stone'
                        AND local_date = ?
                        AND status = 'active'
                    ORDER BY started_at DESC LIMIT 1
                    """,
                    (local_date,),
                ).fetchone()
                if active:
                    session_id = active["session_id"]
                    merged_details = self._parse_details(active["details_json"])
                    merged_details.update(details)
                    connection.execute(
                        """
                        UPDATE routine_sessions
                        SET completed_at = ?, duration_seconds = ?, quantity = 1,
                            note = ?, status = 'completed', details_json = ?
                        WHERE session_id = ?
                        """,
                        (
                            completed_at.isoformat(timespec="seconds"),
                            stored_seconds,
                            note,
                            json.dumps(merged_details, ensure_ascii=True, separators=(",", ":")),
                            session_id,
                        ),
                    )
                else:
                    session_id = f"routine-{uuid.uuid4().hex}"
                    started_at = completed_at - timedelta(seconds=stored_seconds)
                    if started_at.date() < local_day:
                        started_at = datetime.combine(local_day, datetime_time.min)
                    connection.execute(
                        """
                        INSERT INTO routine_sessions (
                            session_id, routine_key, local_date, started_at, completed_at,
                            duration_seconds, quantity, note, status, details_json
                        ) VALUES (?, 'rosetta_stone', ?, ?, ?, ?, 1, ?, 'completed', ?)
                        """,
                        (
                            session_id,
                            local_date,
                            started_at.isoformat(timespec="seconds"),
                            completed_at.isoformat(timespec="seconds"),
                            stored_seconds,
                            note,
                            json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                        ),
                    )
                auto_completed = True

        status = self.rosetta_focus_status(local_day)
        status["auto_completed"] = auto_completed
        status["session_id"] = session_id
        return status

    def rosetta_focus_status(self, target_date: Optional[date] = None) -> Dict:
        target_date = target_date or date.today()
        local_date = target_date.isoformat()
        with self.connect() as connection:
            focus = connection.execute(
                """
                SELECT * FROM routine_focus_daily
                WHERE routine_key = 'rosetta_stone' AND local_date = ?
                """,
                (local_date,),
            ).fetchone()
            completed = connection.execute(
                """
                SELECT 1 FROM routine_sessions
                WHERE routine_key = 'rosetta_stone'
                    AND local_date = ?
                    AND status = 'completed'
                LIMIT 1
                """,
                (local_date,),
            ).fetchone()
        return self._rosetta_focus_payload(
            dict(focus) if focus else None,
            daily_complete=bool(completed),
        )

    @staticmethod
    def _rosetta_focus_payload(row: Optional[Dict], daily_complete: bool) -> Dict:
        focused_seconds = min(
            ROSETTA_FOCUS_MAX_SECONDS,
            max(0.0, float((row or {}).get("focused_seconds", 0) or 0)),
        )
        return {
            "language": ROSETTA_LANGUAGE,
            "focused_seconds": round(focused_seconds, 1),
            "focused_minutes": round(focused_seconds / 60, 1),
            "target_seconds": ROSETTA_FOCUS_TARGET_SECONDS,
            "target_minutes": round(ROSETTA_FOCUS_TARGET_SECONDS / 60),
            "goal_met": focused_seconds >= ROSETTA_FOCUS_TARGET_SECONDS,
            "daily_complete": bool(daily_complete),
            "last_heartbeat_at": str((row or {}).get("updated_at", "")),
            "source": "focused_active_tab_time",
            "lesson_completion_inspected": False,
        }

    def start_session(self, routine_key: str, details: Optional[Dict] = None) -> Dict:
        routine = self._get_routine(routine_key)
        now = datetime.now()
        with self.connect() as connection:
            existing = connection.execute(
                """
                SELECT * FROM routine_sessions
                WHERE routine_key = ? AND status = 'active'
                ORDER BY started_at DESC LIMIT 1
                """,
                (routine["routine_key"],),
            ).fetchone()
            if existing and existing["local_date"] == now.date().isoformat():
                return self._public_session(dict(existing))
            if existing:
                connection.execute(
                    "UPDATE routine_sessions SET status = 'cancelled' WHERE session_id = ?",
                    (existing["session_id"],),
                )
            session_id = f"routine-{uuid.uuid4().hex}"
            clean_details = self._clean_details(details)
            connection.execute(
                """
                INSERT INTO routine_sessions (
                    session_id, routine_key, local_date, started_at, details_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    routine["routine_key"],
                    now.date().isoformat(),
                    now.isoformat(timespec="seconds"),
                    json.dumps(clean_details, ensure_ascii=True, separators=(",", ":")),
                ),
            )
        return self.get_session(session_id)

    def update_session_details(
        self,
        routine_key: str,
        session_id: str,
        details: Optional[Dict] = None,
    ) -> Dict:
        routine = self._get_routine(routine_key)
        clean_details = self._clean_details(details)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row or row["routine_key"] != routine["routine_key"]:
                raise KeyError("Unknown routine session.")
            if row["status"] != "active":
                raise ValueError("Only an active session can be updated.")
            merged_details = self._parse_details(row["details_json"])
            merged_details.update(clean_details)
            connection.execute(
                """
                UPDATE routine_sessions
                SET details_json = ?
                WHERE session_id = ?
                """,
                (
                    json.dumps(merged_details, ensure_ascii=True, separators=(",", ":")),
                    session_id,
                ),
            )
            current_position = str(merged_details.get("current_position", "")).strip()[:1000]
            next_step = str(merged_details.get("next_step", "")).strip()[:1000]
            if current_position or next_step:
                connection.execute(
                    """
                    INSERT INTO routine_profiles(
                        routine_key, current_position, next_step, updated_at
                    ) VALUES (?, ?, ?, ?)
                    ON CONFLICT(routine_key) DO UPDATE SET
                        current_position = excluded.current_position,
                        next_step = excluded.next_step,
                        updated_at = excluded.updated_at
                    """,
                    (
                        routine["routine_key"],
                        current_position,
                        next_step,
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
        return self.get_session(session_id)

    def complete_session(
        self,
        routine_key: str,
        session_id: str = "",
        quantity=1,
        note: str = "",
        details: Optional[Dict] = None,
        study_notes: str = "",
    ) -> Dict:
        routine = self._get_routine(routine_key)
        now = datetime.now()
        with self.connect() as connection:
            row = None
            if session_id:
                row = connection.execute(
                    "SELECT * FROM routine_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if not row or row["routine_key"] != routine["routine_key"]:
                    raise KeyError("Unknown routine session.")
            if not row:
                session_id = f"routine-{uuid.uuid4().hex}"
                connection.execute(
                    """
                    INSERT INTO routine_sessions (
                        session_id, routine_key, local_date, started_at, details_json
                    ) VALUES (?, ?, ?, ?, '{}')
                    """,
                    (
                        session_id,
                        routine["routine_key"],
                        now.date().isoformat(),
                        now.isoformat(timespec="seconds"),
                    ),
                )
                row = connection.execute(
                    "SELECT * FROM routine_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
            if row["status"] == "cancelled":
                raise ValueError("A cancelled session cannot be completed.")
            if row["status"] == "completed":
                return self._public_session(dict(row))

            started_at = datetime.fromisoformat(row["started_at"])
            duration_seconds = max(
                float(row["duration_seconds"] or 0),
                (now - started_at).total_seconds(),
            )
            quantity = self._positive_number(quantity, default=1)
            merged_details = self._parse_details(row["details_json"])
            merged_details.update(self._clean_details(details))
            submitted_study_notes = str(study_notes or "").strip()
            saved_study_notes = (
                submitted_study_notes
                if submitted_study_notes
                else str(row["study_notes"] or "").strip()
            )
            connection.execute(
                """
                UPDATE routine_sessions
                SET completed_at = ?, duration_seconds = ?, quantity = ?,
                    note = ?, status = 'completed', details_json = ?, study_notes = ?
                WHERE session_id = ?
                """,
                (
                    now.isoformat(timespec="seconds"),
                    round(duration_seconds, 2),
                    quantity,
                    str(note or "").strip()[:4000],
                    json.dumps(merged_details, ensure_ascii=True, separators=(",", ":")),
                    saved_study_notes[:MAX_SPANISH_TRANSCRIPT_CHARS],
                    session_id,
                ),
            )
            current_position = str(merged_details.get("current_position", "")).strip()[:1000]
            next_step = str(merged_details.get("next_step", "")).strip()[:1000]
            if current_position or next_step:
                connection.execute(
                    """
                    INSERT INTO routine_profiles(
                        routine_key, current_position, next_step, updated_at
                    ) VALUES (?, ?, ?, ?)
                    ON CONFLICT(routine_key) DO UPDATE SET
                        current_position = excluded.current_position,
                        next_step = excluded.next_step,
                        updated_at = excluded.updated_at
                    """,
                    (
                        routine["routine_key"],
                        current_position,
                        next_step,
                        now.isoformat(timespec="seconds"),
                    ),
                )
        return self.get_session(session_id)

    def update_profile(self, routine_key: str, current_position: str, next_step: str) -> Dict:
        routine = self._get_routine(routine_key)
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO routine_profiles(
                    routine_key, current_position, next_step, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(routine_key) DO UPDATE SET
                    current_position = excluded.current_position,
                    next_step = excluded.next_step,
                    updated_at = excluded.updated_at
                """,
                (
                    routine["routine_key"],
                    str(current_position or "").strip()[:1000],
                    str(next_step or "").strip()[:1000],
                    now,
                ),
            )
        return self.get_profile(routine["routine_key"])

    def import_khan_activity_text(self, text: str, target_date: Optional[date] = None) -> Dict:
        rows = self.parse_khan_activity_text(text, target_date=target_date)
        if not rows:
            raise ValueError(
                "No Khan activity rows were found. Use lines like: "
                "2026-06-29 | 42 min | High school geometry | circles and trig, "
                "or paste the Khan Progress table."
            )

        day_rows = self.aggregate_khan_activity_rows(rows)
        imported = []
        skipped = []
        now = datetime.now()
        with self.connect() as connection:
            self._get_routine("khan_academy")
            for row in day_rows:
                existing = connection.execute(
                    """
                    SELECT session_id FROM routine_sessions
                    WHERE routine_key = 'khan_academy'
                        AND local_date = ?
                        AND status = 'completed'
                    LIMIT 1
                    """,
                    (row["local_date"],),
                ).fetchone()
                if existing:
                    skipped.append({**row, "reason": "already_logged"})
                    continue

                local_day = date.fromisoformat(row["local_date"])
                duration_seconds = round(float(row["minutes"]) * 60, 2)
                completed_at = datetime.combine(local_day, datetime_time(23, 55))
                started_at = completed_at - timedelta(seconds=duration_seconds)
                if started_at.date() < local_day:
                    started_at = datetime.combine(local_day, datetime_time.min)
                session_id = f"routine-{uuid.uuid4().hex}"
                details = {
                    "current_position": row["topic"],
                    "course_label": row["topic"],
                    "khan_minutes": row["minutes"],
                    "khan_activity_count": row.get("activity_count", 1),
                    "khan_topics": row.get("topics", []),
                    "khan_activities": row.get("activities", [])[:50],
                    "import_source": KHAN_STATS_IMPORT_SOURCE,
                    "imported_at": now.isoformat(timespec="seconds"),
                    "import_key": row["import_key"],
                    "progress_json_impact": "none",
                }
                connection.execute(
                    """
                    INSERT INTO routine_sessions (
                        session_id, routine_key, local_date, started_at, completed_at,
                        duration_seconds, quantity, note, status, details_json
                    ) VALUES (?, 'khan_academy', ?, ?, ?, ?, 1, ?, 'completed', ?)
                    """,
                    (
                        session_id,
                        row["local_date"],
                        started_at.isoformat(timespec="seconds"),
                        completed_at.isoformat(timespec="seconds"),
                        duration_seconds,
                        row["note"][:4000],
                        json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                    ),
                )
                imported.append({**row, "session_id": session_id})

        return {
            "rows": rows,
            "imported": imported,
            "skipped": skipped,
            "imported_count": len(imported),
            "skipped_count": len(skipped),
        }

    def import_external_activity(
        self,
        routine_key: str,
        local_date: date,
        note: str,
        quantity=1,
        duration_minutes=0,
        details: Optional[Dict] = None,
        import_source: str = EXTERNAL_STATS_IMPORT_SOURCE,
    ) -> Dict:
        routine = self._get_routine(routine_key)
        clean_note = str(note or "").strip()
        if not clean_note:
            raise ValueError("Imported activity needs a note.")
        quantity = self._positive_number(quantity, default=1)
        duration_seconds = round(float(self._positive_number(duration_minutes, default=0)) * 60, 2)
        completed_at = datetime.combine(local_date, datetime_time(23, 55))
        started_at = completed_at - timedelta(seconds=duration_seconds)
        if started_at.date() < local_date:
            started_at = datetime.combine(local_date, datetime_time.min)
        clean_details = self._clean_details(details)
        clean_details.update(
            {
                "import_source": str(import_source or EXTERNAL_STATS_IMPORT_SOURCE),
                "imported_at": datetime.now().isoformat(timespec="seconds"),
                "progress_json_impact": "none",
            }
        )
        with self.connect() as connection:
            existing = connection.execute(
                """
                SELECT session_id FROM routine_sessions
                WHERE routine_key = ?
                    AND local_date = ?
                    AND status = 'completed'
                LIMIT 1
                """,
                (routine["routine_key"], local_date.isoformat()),
            ).fetchone()
            if existing:
                return {
                    "imported": [],
                    "skipped": [
                        {
                            "routine_key": routine["routine_key"],
                            "local_date": local_date.isoformat(),
                            "reason": "already_logged",
                        }
                    ],
                    "imported_count": 0,
                    "skipped_count": 1,
                }
            session_id = f"routine-{uuid.uuid4().hex}"
            connection.execute(
                """
                INSERT INTO routine_sessions (
                    session_id, routine_key, local_date, started_at, completed_at,
                    duration_seconds, quantity, note, status, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'completed', ?)
                """,
                (
                    session_id,
                    routine["routine_key"],
                    local_date.isoformat(),
                    started_at.isoformat(timespec="seconds"),
                    completed_at.isoformat(timespec="seconds"),
                    duration_seconds,
                    quantity,
                    clean_note[:4000],
                    json.dumps(clean_details, ensure_ascii=True, separators=(",", ":")),
                ),
            )
        return {
            "imported": [
                {
                    "session_id": session_id,
                    "routine_key": routine["routine_key"],
                    "local_date": local_date.isoformat(),
                    "quantity": quantity,
                    "duration_minutes": self._clean_number(duration_seconds / 60),
                    "note": clean_note[:4000],
                }
            ],
            "skipped": [],
            "imported_count": 1,
            "skipped_count": 0,
        }

    @classmethod
    def parse_khan_activity_text(cls, text: str, target_date: Optional[date] = None):
        target_date = target_date or date.today()
        rows = cls._parse_khan_progress_table(text, target_date)
        seen_keys = set()
        for row in rows:
            seen_keys.add(row["import_key"])
        for raw_line in str(text or "").splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                continue
            parsed_date = cls._extract_khan_date(line, target_date)
            parsed_minutes = cls._extract_khan_minutes(line)
            if not parsed_date or not parsed_minutes:
                continue
            local_date, date_span = parsed_date
            minutes, minutes_span = parsed_minutes
            if minutes <= 0:
                continue
            remainder = cls._remaining_khan_text(line, date_span, minutes_span)
            topic, note = cls._split_khan_topic_note(remainder)
            topic = topic or "Khan Academy"
            import_key = uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"khan:{local_date.isoformat()}:{minutes}:{topic}:{note}",
            ).hex
            if import_key in seen_keys:
                continue
            seen_keys.add(import_key)
            rows.append(
                {
                    "local_date": local_date.isoformat(),
                    "minutes": cls._clean_number(minutes),
                    "topic": topic[:1000],
                    "note": note[:4000],
                    "activity": note[:1000] or topic[:1000],
                    "raw": raw_line.strip()[:1000],
                    "import_key": import_key,
                }
            )
        return rows

    @classmethod
    def aggregate_khan_activity_rows(cls, rows):
        grouped: Dict[str, Dict] = {}
        for row in rows:
            local_date = row["local_date"]
            group = grouped.setdefault(
                local_date,
                {
                    "local_date": local_date,
                    "minutes": 0.0,
                    "topic_minutes": {},
                    "activities": [],
                    "raw_rows": [],
                },
            )
            minutes = float(row.get("minutes", 0) or 0)
            topic = str(row.get("topic") or "Khan Academy").strip() or "Khan Academy"
            activity = str(row.get("activity") or row.get("note") or topic).strip()
            note = str(row.get("note") or activity).strip()
            group["minutes"] += minutes
            group["topic_minutes"][topic] = group["topic_minutes"].get(topic, 0.0) + minutes
            group["activities"].append(
                {
                    "minutes": cls._clean_number(minutes),
                    "topic": topic[:1000],
                    "activity": activity[:1000],
                    "note": note[:1000],
                }
            )
            if row.get("raw"):
                group["raw_rows"].append(str(row["raw"])[:1000])

        day_rows = []
        for local_date, group in sorted(grouped.items()):
            topic_minutes = sorted(
                group["topic_minutes"].items(),
                key=lambda item: (-item[1], item[0].casefold()),
            )
            topics = [topic for topic, _minutes in topic_minutes]
            topic_label = ", ".join(topics[:3]) or "Khan Academy"
            if len(topics) > 3:
                topic_label += f", +{len(topics) - 3} more"
            total_minutes = cls._clean_number(group["minutes"])
            note_lines = [
                f"Imported from Khan Progress: {total_minutes} min across "
                f"{len(group['activities'])} activit{'y' if len(group['activities']) == 1 else 'ies'}."
            ]
            for activity in group["activities"][:30]:
                note_lines.append(
                    f"- {activity['minutes']} min | {activity['topic']} | {activity['activity']}"
                )
            if len(group["activities"]) > 30:
                note_lines.append(f"- {len(group['activities']) - 30} more activities omitted")
            import_key = uuid.uuid5(
                uuid.NAMESPACE_URL,
                "khan-day:"
                + local_date
                + ":"
                + "|".join(activity["note"] for activity in group["activities"])
                + f":{total_minutes}",
            ).hex
            day_rows.append(
                {
                    "local_date": local_date,
                    "minutes": total_minutes,
                    "topic": topic_label[:1000],
                    "topics": topics[:20],
                    "activities": group["activities"],
                    "activity_count": len(group["activities"]),
                    "note": "\n".join(note_lines),
                    "raw": "\n".join(group["raw_rows"])[:4000],
                    "import_key": import_key,
                }
            )
        return day_rows

    def get_profile(self, routine_key: str) -> Dict:
        self._get_routine(routine_key)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_profiles WHERE routine_key = ?",
                (routine_key,),
            ).fetchone()
        return dict(row) if row else {
            "routine_key": routine_key,
            "current_position": "",
            "next_step": "",
            "updated_at": "",
        }

    def set_obsidian_path(self, session_id: str, obsidian_path: str) -> Dict:
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE routine_sessions SET obsidian_path = ? WHERE session_id = ?",
                (str(obsidian_path or "")[:2000], session_id),
            )
            if not cursor.rowcount:
                raise KeyError("Unknown routine session.")
        return self.get_session(session_id)

    def set_study_summary(self, session_id: str, summary: str) -> Dict:
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE routine_sessions SET study_summary = ? WHERE session_id = ?",
                (str(summary or "").strip()[:30000], session_id),
            )
            if not cursor.rowcount:
                raise KeyError("Unknown routine session.")
        return self.get_session(session_id)

    def set_study_notes(self, session_id: str, notes: str) -> Dict:
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE routine_sessions SET study_notes = ? WHERE session_id = ?",
                (str(notes or "").strip()[:120000], session_id),
            )
            if not cursor.rowcount:
                raise KeyError("Unknown routine session.")
        return self.get_session(session_id)

    def mark_spanish_voice_complete(self, session_id: str) -> Dict:
        """Record Voice completion separately from Rosetta credit and transcript capture."""
        completed_at = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row or row["routine_key"] != "rosetta_stone":
                raise KeyError("Choose a Rosetta Stone session from today or yesterday.")
            if row["status"] != "completed":
                raise ValueError("Finish Rosetta before marking Spanish Voice complete.")

            details = self._parse_details(row["details_json"])
            voice = details.get("spanish_voice", {})
            if isinstance(voice, dict) and voice.get("completed"):
                return self._public_session(dict(row))

            details["spanish_voice"] = {
                "completed": True,
                "completed_at": completed_at,
                "completion_method": "manual_finish",
            }
            connection.execute(
                """
                UPDATE routine_sessions
                SET details_json = ?
                WHERE session_id = ?
                """,
                (
                    json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                    session_id,
                ),
            )

        return self.get_session(session_id)

    def attach_spanish_conversation(self, session_id: str, transcript: str) -> Dict:
        """Attach a user-provided Voice transcript without changing routine completion."""
        transcript = str(transcript or "").strip()
        if not transcript:
            raise ValueError("Paste the completed Spanish conversation transcript first.")
        if len(transcript) > MAX_SPANISH_TRANSCRIPT_CHARS:
            raise ValueError(
                f"The Spanish transcript exceeds {MAX_SPANISH_TRANSCRIPT_CHARS:,} characters. "
                "Split it into two conversation notes instead."
            )

        content_hash = hashlib.sha256(transcript.encode("utf-8")).hexdigest()
        received_at = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row or row["routine_key"] != "rosetta_stone":
                raise KeyError("Choose a Rosetta Stone session from today.")
            if row["status"] == "cancelled":
                raise ValueError("A cancelled Rosetta Stone session cannot receive a transcript.")

            details = self._parse_details(row["details_json"])
            conversation = details.get("spanish_conversation", {})
            if not isinstance(conversation, dict):
                conversation = {}
            hashes = [
                str(value)
                for value in conversation.get("transcript_hashes", [])
                if isinstance(value, str)
            ]
            if content_hash in hashes:
                return {
                    "added": False,
                    "content_hash": content_hash,
                    "session": self._public_session(dict(row)),
                }

            existing = str(row["study_notes"] or "").strip()
            if existing:
                separator = (
                    "\n\n--- Additional Spanish conversation transcript "
                    f"({received_at}) ---\n\n"
                )
                combined = f"{existing}{separator}{transcript}"
            else:
                combined = transcript
            if len(combined) > MAX_SPANISH_TRANSCRIPT_CHARS:
                raise ValueError(
                    "Saving this transcript would exceed the session's 120,000-character limit. "
                    "Start a separate Rosetta session before adding another conversation."
                )

            hashes.append(content_hash)
            details["spanish_conversation"] = {
                "completed": True,
                "count": int(conversation.get("count", 0) or 0) + 1,
                "handoff_method": "user_paste",
                "last_received_at": received_at,
                "review_pending": True,
                "review_status_updated_at": received_at,
                "transcript_hashes": hashes,
            }
            voice = details.get("spanish_voice", {})
            if not isinstance(voice, dict) or not voice.get("completed"):
                details["spanish_voice"] = {
                    "completed": True,
                    "completed_at": received_at,
                    "completion_method": "conversation_saved",
                }
            connection.execute(
                """
                UPDATE routine_sessions
                SET study_notes = ?, details_json = ?
                WHERE session_id = ?
                """,
                (
                    combined,
                    json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                    session_id,
                ),
            )

        return {
            "added": True,
            "content_hash": content_hash,
            "session": self.get_session(session_id),
        }

    def set_spanish_review_pending(self, session_id: str, pending: bool) -> Dict:
        """Persist whether the stored transcript still needs a committed review."""
        updated_at = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row or row["routine_key"] != "rosetta_stone":
                raise KeyError("Choose a saved Rosetta Stone session.")

            details = self._parse_details(row["details_json"])
            conversation = details.get("spanish_conversation", {})
            if not isinstance(conversation, dict):
                conversation = {}
            conversation["review_pending"] = bool(pending)
            conversation["review_status_updated_at"] = updated_at
            details["spanish_conversation"] = conversation
            connection.execute(
                """
                UPDATE routine_sessions
                SET details_json = ?
                WHERE session_id = ?
                """,
                (
                    json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                    session_id,
                ),
            )

        return self.get_session(session_id)

    def known_book_titles(self):
        titles = set()
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT details_json FROM routine_sessions
                WHERE routine_key = 'kindle' AND status != 'cancelled'
                """
            ).fetchall()
        for row in rows:
            title = str(self._parse_details(row["details_json"]).get("book_title", "")).strip()
            if title:
                titles.add(title)
        return sorted(titles, key=str.casefold)

    def cancel_session(self, session_id: str) -> Dict:
        session = self.get_session(session_id)
        if session["status"] == "active":
            with self.connect() as connection:
                connection.execute(
                    "UPDATE routine_sessions SET status = 'cancelled' WHERE session_id = ?",
                    (session_id,),
                )
        return self.get_session(session_id)

    def get_session(self, session_id: str) -> Dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM routine_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            raise KeyError("Unknown routine session.")
        return self._public_session(dict(row))

    def latest_session(self, routine_key: str, local_date: str = ""):
        parameters = [routine_key]
        date_clause = ""
        if local_date:
            date_clause = " AND local_date = ?"
            parameters.append(local_date)
        with self.connect() as connection:
            row = connection.execute(
                f"""
                SELECT * FROM routine_sessions
                WHERE routine_key = ? AND status != 'cancelled'{date_clause}
                ORDER BY started_at DESC LIMIT 1
                """,
                tuple(parameters),
            ).fetchone()
        return self._public_session(dict(row)) if row else None

    def session_bundle(self, session_id: str) -> Dict:
        session = self.get_session(session_id)
        with self.connect() as connection:
            routine = connection.execute(
                "SELECT * FROM daily_routines WHERE routine_key = ?",
                (session["routine_key"],),
            ).fetchone()
            notes = connection.execute(
                "SELECT * FROM reading_notes WHERE session_id = ? ORDER BY created_at, note_id",
                (session_id,),
            ).fetchall()
        return {
            "session": session,
            "routine": dict(routine),
            "notes": [self._public_note(dict(note)) for note in notes],
        }

    def add_text_note(self, session_id: str, text: str) -> Dict:
        self.get_session(session_id)
        text = str(text or "").strip()
        if not text:
            raise ValueError("Enter a note first.")
        return self._insert_note(session_id, "text", text=text[:8000])

    def add_audio_note(
        self,
        session_id: str,
        audio_path: str,
        *,
        mime_type: str,
        duration_seconds=0,
        file_size_bytes=0,
    ) -> Dict:
        self.get_session(session_id)
        return self._insert_note(
            session_id,
            "audio",
            audio_path=audio_path,
            status="audio_saved",
            details={
                "mime_type": str(mime_type),
                "duration_seconds": self._positive_number(duration_seconds, default=0),
                "file_size_bytes": self._positive_number(file_size_bytes, default=0),
            },
        )

    def set_note_transcript(self, note_id: str, transcript: str, status="transcribed") -> Dict:
        transcript = str(transcript or "").strip()[:20000]
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE reading_notes SET text = ?, status = ? WHERE note_id = ?",
                (transcript, status, note_id),
            )
            if not cursor.rowcount:
                raise KeyError("Unknown reading note.")
        return self.get_note(note_id)

    def set_note_status(self, note_id: str, status: str, details: Optional[Dict] = None) -> Dict:
        note = self.get_note(note_id)
        merged_details = dict(note.get("details", {}))
        if details:
            merged_details.update(self._clean_details(details))
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE reading_notes
                SET status = ?, details_json = ?
                WHERE note_id = ?
                """,
                (
                    str(status or "saved").strip()[:80],
                    json.dumps(merged_details, ensure_ascii=True, separators=(",", ":")),
                    note_id,
                ),
            )
            if not cursor.rowcount:
                raise KeyError("Unknown reading note.")
        return self.get_note(note_id)

    def set_summary(self, session_id: str, summary: str) -> Dict:
        self.get_session(session_id)
        with self.connect() as connection:
            existing = connection.execute(
                """
                SELECT note_id FROM reading_notes
                WHERE session_id = ? AND note_type = 'summary'
                ORDER BY created_at DESC LIMIT 1
                """,
                (session_id,),
            ).fetchone()
        if existing:
            return self.set_note_transcript(existing["note_id"], summary, status="summarized")
        return self._insert_note(session_id, "summary", text=summary[:30000], status="summarized")

    def get_note(self, note_id: str) -> Dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM reading_notes WHERE note_id = ?",
                (note_id,),
            ).fetchone()
        if not row:
            raise KeyError("Unknown reading note.")
        return self._public_note(dict(row))

    def _insert_note(
        self,
        session_id: str,
        note_type: str,
        *,
        text: str = "",
        audio_path: str = "",
        status: str = "saved",
        details: Optional[Dict] = None,
    ) -> Dict:
        note_id = f"note-{uuid.uuid4().hex}"
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO reading_notes (
                    note_id, session_id, created_at, note_type, text,
                    audio_path, status, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    note_id,
                    session_id,
                    datetime.now().isoformat(timespec="seconds"),
                    note_type,
                    text,
                    audio_path,
                    status,
                    json.dumps(details or {}, ensure_ascii=True, separators=(",", ":")),
                ),
            )
        return self.get_note(note_id)

    @classmethod
    def _parse_khan_progress_table(cls, text: str, target_date: date):
        lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in str(text or "").splitlines()
            if re.sub(r"\s+", " ", line).strip()
        ]
        rows = []
        block_start = 0
        for index, line in enumerate(lines):
            parsed_date = cls._extract_khan_date(line, target_date)
            if not parsed_date:
                continue
            parsed_minutes = None
            time_index = None
            next_date_index = next(
                (
                    candidate
                    for candidate in range(index + 1, len(lines))
                    if cls._extract_khan_date(lines[candidate], target_date)
                ),
                len(lines),
            )
            for candidate in range(index + 1, min(next_date_index, index + 8)):
                candidate_minutes = cls._extract_khan_table_minutes(lines[candidate])
                if candidate_minutes is not None:
                    parsed_minutes = candidate_minutes
                    time_index = candidate
                    break
            if parsed_minutes is None or parsed_minutes <= 0:
                continue

            course_index = cls._previous_khan_content_line(lines, index - 1, block_start)
            activity_index = cls._previous_khan_content_line(
                lines,
                (course_index - 1) if course_index is not None else index - 1,
                block_start,
            )
            if activity_index is None:
                continue
            course = lines[course_index] if course_index is not None else "Khan Academy"
            activity_lines = [
                candidate
                for candidate in lines[activity_index:course_index]
                if not cls._is_khan_noise_line(candidate)
            ]
            activity = " ".join(activity_lines).strip() or lines[activity_index]
            local_date, _date_span = parsed_date
            import_key = uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"khan-table:{local_date.isoformat()}:{parsed_minutes}:{course}:{activity}:{index}",
            ).hex
            rows.append(
                {
                    "local_date": local_date.isoformat(),
                    "minutes": cls._clean_number(parsed_minutes),
                    "topic": course[:1000],
                    "activity": activity[:1000],
                    "note": activity[:1000],
                    "raw": "\n".join(lines[block_start : (time_index or index) + 1])[:1000],
                    "import_key": import_key,
                }
            )
            if time_index is not None:
                block_start = time_index + 1
        return rows

    @classmethod
    def _previous_khan_content_line(cls, lines, start_index: int, stop_index: int):
        for index in range(start_index, stop_index - 1, -1):
            if not cls._is_khan_noise_line(lines[index]):
                return index
        return None

    @staticmethod
    def _extract_khan_table_minutes(line: str):
        clean = re.sub(r"\s+", " ", str(line or "")).strip()
        if not re.fullmatch(r"\d+(?:\.\d+)?", clean):
            return None
        return float(clean)

    @staticmethod
    def _is_khan_noise_line(line: str) -> bool:
        clean = re.sub(r"\s+", " ", str(line or "")).strip()
        lowered = clean.lower()
        if not clean:
            return True
        if clean in {"-", "–", "—", "↑", "↓"}:
            return True
        if re.fullmatch(r"\d+(?:\.\d+)?", clean):
            return True
        if re.fullmatch(r"\d+\s*/\s*\d+", clean):
            return True
        return lowered in {
            "activity",
            "date",
            "level",
            "change",
            "correct/total problems",
            "time (min)",
        } or "activity date level change" in lowered

    @staticmethod
    def _extract_khan_date(line: str, target_date: date):
        lowered = line.lower()
        relative_match = re.search(r"\b(today|yesterday)\b", lowered)
        if relative_match:
            offset = 1 if relative_match.group(1) == "yesterday" else 0
            return target_date - timedelta(days=offset), relative_match.span()

        iso_match = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", line)
        if iso_match:
            try:
                return (
                    date(
                        int(iso_match.group(1)),
                        int(iso_match.group(2)),
                        int(iso_match.group(3)),
                    ),
                    iso_match.span(),
                )
            except ValueError:
                return None

        if re.fullmatch(r"\d{1,2}[/-]\d{1,2}", line.strip()):
            return None
        us_match = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](20\d{2}|\d{2}))?\b", line)
        if us_match:
            year = us_match.group(3)
            if year:
                year = int(year)
                year = 2000 + year if year < 100 else year
            else:
                year = target_date.year
            try:
                return date(year, int(us_match.group(1)), int(us_match.group(2))), us_match.span()
            except ValueError:
                return None

        month_names = {
            "jan": 1,
            "january": 1,
            "feb": 2,
            "february": 2,
            "mar": 3,
            "march": 3,
            "apr": 4,
            "april": 4,
            "may": 5,
            "jun": 6,
            "june": 6,
            "jul": 7,
            "july": 7,
            "aug": 8,
            "august": 8,
            "sep": 9,
            "sept": 9,
            "september": 9,
            "oct": 10,
            "october": 10,
            "nov": 11,
            "november": 11,
            "dec": 12,
            "december": 12,
        }
        month_match = re.search(
            r"\b("
            + "|".join(sorted(month_names, key=len, reverse=True))
            + r")\.?\s+(\d{1,2})(?:,?\s+(20\d{2}))?\b",
            lowered,
        )
        if month_match:
            try:
                return (
                    date(
                        int(month_match.group(3) or target_date.year),
                        month_names[month_match.group(1).rstrip(".")],
                        int(month_match.group(2)),
                    ),
                    month_match.span(),
                )
            except ValueError:
                return None
        return None

    @staticmethod
    def _extract_khan_minutes(line: str):
        lowered = line.lower()
        range_match = re.search(
            r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\s*[-–]\s*"
            r"(\d{1,2}):(\d{2})\s*(am|pm)?\b",
            lowered,
        )
        if range_match:
            minutes = DailyOperationsStore._clock_range_minutes(range_match)
            if minutes > 0:
                return minutes, range_match.span()

        hour_match = re.search(
            r"\b(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)\b"
            r"(?:\s*(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes)\b)?",
            lowered,
        )
        if hour_match:
            hours = float(hour_match.group(1))
            minutes = float(hour_match.group(2) or 0)
            return hours * 60 + minutes, hour_match.span()

        minute_match = re.search(
            r"\b(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes)\b",
            lowered,
        )
        if minute_match:
            return float(minute_match.group(1)), minute_match.span()
        return None

    @staticmethod
    def _clock_range_minutes(match) -> float:
        start_hour = int(match.group(1))
        start_minute = int(match.group(2))
        start_ampm = match.group(3) or match.group(6) or ""
        end_hour = int(match.group(4))
        end_minute = int(match.group(5))
        end_ampm = match.group(6) or start_ampm

        def normalize(hour, minute, ampm):
            if ampm == "pm" and hour != 12:
                hour += 12
            if ampm == "am" and hour == 12:
                hour = 0
            return hour * 60 + minute

        start_total = normalize(start_hour, start_minute, start_ampm)
        end_total = normalize(end_hour, end_minute, end_ampm)
        if end_total < start_total:
            end_total += 24 * 60
        return float(end_total - start_total)

    @staticmethod
    def _remaining_khan_text(line: str, *spans) -> str:
        chars = list(line)
        for span in spans:
            if not span:
                continue
            start, end = span
            for index in range(max(0, start), min(len(chars), end)):
                chars[index] = " "
        return re.sub(r"\s+", " ", "".join(chars)).strip(" |,;-")

    @staticmethod
    def _split_khan_topic_note(remainder: str):
        parts = [
            part.strip(" ,;-")
            for part in re.split(r"\s*\|\s*|\t+", str(remainder or ""))
            if part.strip(" ,;-")
        ]
        if not parts:
            return "", ""
        topic = parts[0]
        note = " | ".join(parts[1:])
        return topic, note

    def _get_routine(self, routine_key: str) -> Dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM daily_routines WHERE routine_key = ? AND enabled = 1",
                (str(routine_key or "").strip(),),
            ).fetchone()
        if not row:
            raise KeyError("Unknown daily routine.")
        return dict(row)

    @staticmethod
    def _goal_progress(routine: Dict, totals: Dict) -> float:
        if routine["unit"] == "minutes":
            return float(totals["duration_seconds"] or 0) / 60
        return float(totals["quantity"] or 0)

    @staticmethod
    def _positive_number(value, default=0) -> float:
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return float(default)

    @staticmethod
    def _clean_number(value):
        number = float(value)
        return int(number) if number.is_integer() else number

    @staticmethod
    def _parse_details(value) -> Dict:
        try:
            parsed = json.loads(value or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @staticmethod
    def _clean_details(details) -> Dict:
        if not isinstance(details, dict):
            return {}
        return {
            str(key)[:80]: str(value or "").strip()[:1000]
            for key, value in details.items()
            if str(value or "").strip()
        }

    def _public_session(self, session: Dict) -> Dict:
        return {
            "session_id": session["session_id"],
            "routine_key": session["routine_key"],
            "local_date": session["local_date"],
            "started_at": session["started_at"],
            "completed_at": session["completed_at"],
            "duration_seconds": round(float(session["duration_seconds"] or 0), 1),
            "quantity": self._clean_number(session["quantity"]),
            "note": session["note"],
            "study_notes": session.get("study_notes", ""),
            "study_summary": session.get("study_summary", ""),
            "obsidian_path": session.get("obsidian_path", ""),
            "status": session["status"],
            "details": self._parse_details(session["details_json"]),
        }

    def _public_note(self, note: Dict) -> Dict:
        return {
            "note_id": note["note_id"],
            "session_id": note["session_id"],
            "created_at": note["created_at"],
            "note_type": note["note_type"],
            "text": note["text"],
            "has_audio": bool(note["audio_path"]),
            "status": note["status"],
            "details": self._parse_details(note["details_json"]),
        }
