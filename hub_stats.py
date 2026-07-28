import json
import sqlite3
from datetime import date, datetime
from typing import Dict, Iterable

from settings import HUB_ACTIVITY_FILE


class ActivityStore:
    """Append-only study activity shared by current and future hub modules."""

    def __init__(self, path: str = HUB_ACTIVITY_FILE):
        self.path = path
        self.initialize()

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS activity_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    module TEXT NOT NULL,
                    section TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    question_type TEXT NOT NULL,
                    item_key TEXT NOT NULL,
                    correct INTEGER NOT NULL,
                    response_seconds REAL NOT NULL,
                    active_seconds REAL NOT NULL,
                    source TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_activity_date ON activity_events(local_date);
                CREATE INDEX IF NOT EXISTS idx_activity_module ON activity_events(module, local_date);

                CREATE TABLE IF NOT EXISTS vocab_credit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    local_date TEXT NOT NULL,
                    word TEXT NOT NULL,
                    source_module TEXT NOT NULL,
                    source_section TEXT NOT NULL,
                    question_id TEXT NOT NULL,
                    credit_type TEXT NOT NULL,
                    correctness INTEGER,
                    relation_type TEXT NOT NULL,
                    impact_applied_to_progress_json INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_vocab_credit_date
                    ON vocab_credit_events(local_date, source_module);

                CREATE TABLE IF NOT EXISTS activity_baselines (
                    local_date TEXT NOT NULL,
                    module TEXT NOT NULL,
                    answered INTEGER NOT NULL,
                    correct INTEGER NOT NULL,
                    wrong INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    PRIMARY KEY (local_date, module)
                );

                CREATE TABLE IF NOT EXISTS hub_metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(activity_events)").fetchall()
            }
            if "details_json" not in columns:
                connection.execute(
                    "ALTER TABLE activity_events ADD COLUMN details_json TEXT NOT NULL DEFAULT '{}'"
                )

    def seed_vocab_baselines(self, progress: Dict) -> None:
        """Capture existing daily totals once, before event-level logging begins."""
        with self.connect() as connection:
            seeded = connection.execute(
                "SELECT value FROM hub_metadata WHERE key = 'vocab_baseline_seeded'"
            ).fetchone()
            if seeded:
                return

            history = progress.get("activity_history", {})
            if not history:
                plan = progress.get("daily_plan", {})
                current_date = plan.get("current_date", date.today().isoformat())
                answered = int(plan.get("today_answered", 0))
                correct = int(plan.get("today_correct", 0))
                history = {
                    current_date: {
                        "answered": answered,
                        "correct": correct,
                        "wrong": max(0, answered - correct),
                    }
                }

            for local_date, values in history.items():
                answered = int(values.get("answered", 0))
                correct = int(values.get("correct", 0))
                wrong = int(values.get("wrong", max(0, answered - correct)))
                connection.execute(
                    """
                    INSERT OR IGNORE INTO activity_baselines
                        (local_date, module, answered, correct, wrong, source)
                    VALUES (?, 'vocab', ?, ?, ?, 'progress.json')
                    """,
                    (local_date, answered, correct, wrong),
                )

            connection.execute(
                "INSERT INTO hub_metadata(key, value) VALUES ('vocab_baseline_seeded', ?)",
                (datetime.now().isoformat(timespec="seconds"),),
            )

    def record_event(
        self,
        *,
        module: str,
        section: str,
        mode: str,
        question_type: str,
        item_key: str,
        correct: bool,
        response_seconds: float,
        source: str,
        session_id: str,
        details: Dict = None,
    ) -> bool:
        occurred_at = datetime.now().isoformat(timespec="seconds")
        local_date = date.today().isoformat()
        try:
            raw_seconds = max(0.0, float(response_seconds or 0))
        except (TypeError, ValueError):
            raw_seconds = 0.0
        active_seconds = raw_seconds if 0 < raw_seconds <= 300 else 0.0
        try:
            with self.connect() as connection:
                connection.execute(
                    """
                    INSERT INTO activity_events (
                        occurred_at, local_date, module, section, mode,
                        question_type, item_key, correct, response_seconds,
                        active_seconds, source, session_id, details_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        occurred_at,
                        local_date,
                        module,
                        section,
                        mode,
                        question_type,
                        item_key,
                        int(correct),
                        round(raw_seconds, 2),
                        round(active_seconds, 2),
                        source,
                        session_id,
                        json.dumps(details or {}, ensure_ascii=True, separators=(",", ":")),
                    ),
                )
            return True
        except sqlite3.Error:
            return False

    def afoqt_analogy_diagnostics(self) -> Dict:
        """Aggregate relationship accuracy and recorded distractor confusions."""
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT question_type, correct, response_seconds, details_json
                FROM activity_events
                WHERE module = 'afoqt' AND section = 'verbal_analogies'
                ORDER BY id
                """
            ).fetchall()

        relationships: Dict[str, Dict] = {}
        confusions: Dict[str, Dict] = {}
        for row in rows:
            relationship = str(row["question_type"] or "other")
            stats = relationships.setdefault(
                relationship,
                {"answered": 0, "correct": 0, "wrong": 0, "response_seconds": 0.0},
            )
            stats["answered"] += 1
            stats["correct" if row["correct"] else "wrong"] += 1
            stats["response_seconds"] += max(0.0, float(row["response_seconds"] or 0))
            try:
                details = json.loads(row["details_json"] or "{}")
            except (TypeError, json.JSONDecodeError):
                details = {}
            confusion_type = str(details.get("confusion_type", ""))
            if not row["correct"] and confusion_type:
                confusion = confusions.setdefault(
                    confusion_type,
                    {
                        "confusion_type": confusion_type,
                        "correct_relation": details.get("relation_type", relationship),
                        "selected_relation": details.get("selected_relation_type", "other"),
                        "diagnosis": details.get("diagnosis", ""),
                        "count": 0,
                    },
                )
                confusion["count"] += 1

        relationship_rows = []
        for relationship, stats in relationships.items():
            answered = stats["answered"]
            relationship_rows.append(
                {
                    "relation_type": relationship,
                    "answered": answered,
                    "correct": stats["correct"],
                    "wrong": stats["wrong"],
                    "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                    "average_response_seconds": round(stats["response_seconds"] / answered, 1) if answered else 0,
                }
            )
        relationship_rows.sort(key=lambda item: (item["accuracy"], -item["answered"], item["relation_type"]))
        confusion_rows = sorted(
            confusions.values(),
            key=lambda item: (-item["count"], item["confusion_type"]),
        )
        return {
            "answered": len(rows),
            "by_relationship": relationship_rows,
            "confusions": confusion_rows,
        }

    def afoqt_relationship_diagnostics(self) -> Dict:
        """Aggregate stem-recognition drills and synonym/antonym confusions."""
        drill_sections = ("relationship_recognition", "synonym_antonym")
        placeholders = ",".join("?" for _ in drill_sections)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, section, mode, question_type, item_key, correct,
                       response_seconds, details_json
                FROM activity_events
                WHERE module = 'afoqt' AND section IN ({placeholders})
                ORDER BY id
                """,
                drill_sections,
            ).fetchall()
            later_full_misses = connection.execute(
                """
                SELECT id, item_key
                FROM activity_events
                WHERE module = 'afoqt'
                  AND section = 'verbal_analogies'
                  AND correct = 0
                ORDER BY id
                """
            ).fetchall()

        misses_by_item: Dict[str, list] = {}
        for miss in later_full_misses:
            misses_by_item.setdefault(str(miss["item_key"]), []).append(int(miss["id"]))

        modes: Dict[str, Dict] = {}
        relationships: Dict[str, Dict] = {}
        confusions: Dict[str, Dict] = {}
        later_misses = 0
        for row in rows:
            mode = str(row["section"])
            relationship = str(row["question_type"] or "other")
            for collection, key in ((modes, mode), (relationships, relationship)):
                stats = collection.setdefault(
                    key,
                    {"answered": 0, "correct": 0, "wrong": 0, "response_seconds": 0.0},
                )
                stats["answered"] += 1
                stats["correct" if row["correct"] else "wrong"] += 1
                stats["response_seconds"] += max(0.0, float(row["response_seconds"] or 0))
            try:
                details = json.loads(row["details_json"] or "{}")
            except (TypeError, json.JSONDecodeError):
                details = {}
            selected = str(details.get("selected_relation_type", "other"))
            confusion_type = str(details.get("confusion_type", ""))
            if not row["correct"] and confusion_type:
                confusion = confusions.setdefault(
                    confusion_type,
                    {
                        "confusion_type": confusion_type,
                        "correct_relation": relationship,
                        "selected_relation": selected,
                        "count": 0,
                        "words": set(),
                    },
                )
                confusion["count"] += 1
                confusion["words"].update(details.get("source_words", []))
            if any(
                miss_id > int(row["id"])
                for miss_id in misses_by_item.get(str(row["item_key"]), [])
            ):
                later_misses += 1

        def compact(source: Dict[str, Dict], name_key: str) -> list:
            result = []
            for name, stats in source.items():
                answered = stats["answered"]
                result.append(
                    {
                        name_key: name,
                        "answered": answered,
                        "correct": stats["correct"],
                        "wrong": stats["wrong"],
                        "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                        "average_response_seconds": round(stats["response_seconds"] / answered, 1) if answered else 0,
                    }
                )
            return sorted(result, key=lambda item: (item["accuracy"], -item["answered"], item[name_key]))

        relationship_rows = compact(relationships, "relation_type")
        mode_rows = compact(modes, "mode")
        confusion_rows = []
        for confusion in confusions.values():
            confusion_rows.append({**confusion, "words": sorted(confusion["words"])})
        confusion_rows.sort(key=lambda item: (-item["count"], item["confusion_type"]))
        relation_lookup = {item["relation_type"]: item for item in relationship_rows}
        synonym_as_antonym = confusions.get("synonym_confused_with_antonym", {}).get("count", 0)
        antonym_as_synonym = confusions.get("antonym_confused_with_synonym", {}).get("count", 0)
        contrast_misses = synonym_as_antonym + antonym_as_synonym
        return {
            "answered": len(rows),
            "by_mode": mode_rows,
            "by_relationship": relationship_rows,
            "confusions": confusion_rows,
            "synonym_accuracy": relation_lookup.get("synonym", {}).get("accuracy", 0),
            "antonym_accuracy": relation_lookup.get("antonym", {}).get("accuracy", 0),
            "synonym_mistaken_for_antonym": synonym_as_antonym,
            "antonym_mistaken_for_synonym": antonym_as_synonym,
            "later_full_analogy_misses": later_misses,
            "contrast_confusion_detected": contrast_misses > 0,
            "pattern_diagnosis": (
                f"You made {contrast_misses} same-meaning versus opposite-meaning confusion"
                f"{'s' if contrast_misses != 1 else ''}. Identify the stem relationship before reading the analogy choices."
                if contrast_misses
                else "No synonym-versus-antonym confusion has been recorded in the focused drills yet."
            ),
            "recommended_drill": (
                "Run Synonym vs Antonym for 20 items, then Target Weak Relationships."
                if contrast_misses
                else "Use Relationship Recognition to build a relationship baseline."
            ),
        }

    def afoqt_word_knowledge_diagnostics(self) -> Dict:
        """Aggregate direct Word Knowledge accuracy, pace, and problem words."""
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT mode, item_key, correct, response_seconds, details_json
                FROM activity_events
                WHERE module = 'afoqt' AND section = 'word_knowledge'
                ORDER BY id
                """
            ).fetchall()

        modes: Dict[str, Dict] = {}
        difficulties: Dict[str, Dict] = {}
        words: Dict[str, Dict] = {}
        total_seconds = 0.0
        total_correct = 0
        for row in rows:
            try:
                details = json.loads(row["details_json"] or "{}")
            except (TypeError, json.JSONDecodeError):
                details = {}
            difficulty = str(details.get("difficulty", "unknown"))
            response_seconds = max(0.0, float(row["response_seconds"] or 0))
            correct = bool(row["correct"])
            total_seconds += response_seconds
            total_correct += int(correct)
            for collection, key in ((modes, str(row["mode"])), (difficulties, difficulty)):
                stats = collection.setdefault(key, {"answered": 0, "correct": 0, "wrong": 0})
                stats["answered"] += 1
                stats["correct" if correct else "wrong"] += 1
            word = str(details.get("word", row["item_key"])).strip().lower()
            word_stats = words.setdefault(
                word,
                {"word": word, "answered": 0, "correct": 0, "wrong": 0, "response_seconds": 0.0},
            )
            word_stats["answered"] += 1
            word_stats["correct" if correct else "wrong"] += 1
            word_stats["response_seconds"] += response_seconds

        def compact(source: Dict[str, Dict], key_name: str) -> list:
            result = []
            for key, stats in source.items():
                answered = stats["answered"]
                result.append(
                    {
                        key_name: key,
                        **stats,
                        "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                    }
                )
            return sorted(result, key=lambda item: (item["accuracy"], -item["answered"], item[key_name]))

        weak_words = []
        for stats in words.values():
            answered = stats["answered"]
            weak_words.append(
                {
                    **stats,
                    "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                    "average_response_seconds": round(stats["response_seconds"] / answered, 1) if answered else 0,
                }
            )
        weak_words.sort(key=lambda item: (-item["wrong"], item["accuracy"], item["word"]))
        answered = len(rows)
        return {
            "answered": answered,
            "correct": total_correct,
            "wrong": answered - total_correct,
            "accuracy": round(total_correct / answered * 100) if answered else 0,
            "average_response_seconds": round(total_seconds / answered, 1) if answered else 0,
            "by_mode": compact(modes, "mode"),
            "by_difficulty": compact(difficulties, "difficulty"),
            "weak_words": [item for item in weak_words if item["wrong"] > 0][:20],
        }

    def afoqt_reading_diagnostics(self) -> Dict:
        """Aggregate Reading Comprehension accuracy by skill and passage."""
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT mode, item_key, correct, response_seconds, details_json
                FROM activity_events
                WHERE module = 'afoqt' AND section = 'reading_comprehension'
                ORDER BY id
                """
            ).fetchall()

        skills: Dict[str, Dict] = {}
        passages: Dict[str, Dict] = {}
        questions: Dict[str, Dict] = {}
        total_seconds = 0.0
        total_correct = 0
        for row in rows:
            try:
                details = json.loads(row["details_json"] or "{}")
            except (TypeError, json.JSONDecodeError):
                details = {}
            correct = bool(row["correct"])
            response_seconds = max(0.0, float(row["response_seconds"] or 0))
            question_type = str(details.get("question_type", "other"))
            passage_id = str(details.get("passage_id", "unknown"))
            passage_title = str(details.get("passage_title", passage_id))
            total_correct += int(correct)
            total_seconds += response_seconds
            for collection, key in ((skills, question_type), (passages, passage_id)):
                stats = collection.setdefault(
                    key,
                    {"answered": 0, "correct": 0, "wrong": 0, "response_seconds": 0.0},
                )
                stats["answered"] += 1
                stats["correct" if correct else "wrong"] += 1
                stats["response_seconds"] += response_seconds
            passages[passage_id]["passage_title"] = passage_title
            question = questions.setdefault(
                str(row["item_key"]),
                {
                    "question_id": str(row["item_key"]),
                    "question_type": question_type,
                    "passage_id": passage_id,
                    "passage_title": passage_title,
                    "answered": 0,
                    "correct": 0,
                    "wrong": 0,
                },
            )
            question["answered"] += 1
            question["correct" if correct else "wrong"] += 1

        def compact(source: Dict[str, Dict], key_name: str) -> list:
            result = []
            for key, stats in source.items():
                answered = stats["answered"]
                result.append(
                    {
                        key_name: key,
                        **stats,
                        "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                        "average_response_seconds": round(stats["response_seconds"] / answered, 1) if answered else 0,
                    }
                )
            return sorted(result, key=lambda item: (item["accuracy"], -item["answered"], item[key_name]))

        skill_rows = compact(skills, "question_type")
        passage_rows = compact(passages, "passage_id")
        weak_questions = sorted(
            questions.values(),
            key=lambda item: (-item["wrong"], item["correct"], item["question_id"]),
        )
        answered = len(rows)
        weakest_skill = skill_rows[0]["question_type"] if skill_rows else ""
        return {
            "answered": answered,
            "correct": total_correct,
            "wrong": answered - total_correct,
            "accuracy": round(total_correct / answered * 100) if answered else 0,
            "average_response_seconds": round(total_seconds / answered, 1) if answered else 0,
            "by_skill": skill_rows,
            "by_passage": passage_rows,
            "weak_questions": [item for item in weak_questions if item["wrong"] > 0][:20],
            "weakest_skill": weakest_skill,
            "recommended_mode": "targeted" if weakest_skill else "study",
        }

    def record_vocab_credit_events(
        self,
        credits,
        *,
        source_module: str,
        source_section: str,
        question_id: str,
        correctness,
        relation_type: str,
    ) -> bool:
        if not credits:
            return True
        occurred_at = datetime.now().isoformat(timespec="seconds")
        local_date = date.today().isoformat()
        try:
            with self.connect() as connection:
                connection.executemany(
                    """
                    INSERT INTO vocab_credit_events (
                        occurred_at, local_date, word, source_module,
                        source_section, question_id, credit_type, correctness,
                        relation_type, impact_applied_to_progress_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            occurred_at,
                            local_date,
                            credit["word"],
                            source_module,
                            source_section,
                            question_id,
                            credit["credit_type"],
                            None if correctness is None else int(bool(correctness)),
                            relation_type,
                            int(bool(credit.get("impact_applied_to_progress_json"))),
                        )
                        for credit in credits
                    ],
                )
            return True
        except sqlite3.Error:
            return False

    def vocab_credit_summary(self, source_module: str) -> Dict:
        with self.connect() as connection:
            total = connection.execute(
                """
                SELECT COUNT(*) AS events,
                       COUNT(DISTINCT word) AS unique_words,
                       SUM(CASE WHEN credit_type = 'partial_vocab_rep' THEN 1 ELSE 0 END) AS partial_reps,
                       SUM(CASE WHEN credit_type = 'full_vocab_rep' THEN 1 ELSE 0 END) AS full_reps,
                       SUM(CASE WHEN credit_type = 'exposure_only' THEN 1 ELSE 0 END) AS exposures,
                       SUM(impact_applied_to_progress_json) AS progress_impacts
                FROM vocab_credit_events
                WHERE source_module = ?
                """,
                (source_module,),
            ).fetchone()
            sections = connection.execute(
                """
                SELECT source_section,
                       COUNT(*) AS events,
                       COUNT(DISTINCT word) AS unique_words,
                       SUM(CASE WHEN credit_type = 'partial_vocab_rep' THEN 1 ELSE 0 END) AS partial_reps,
                       SUM(CASE WHEN credit_type = 'full_vocab_rep' THEN 1 ELSE 0 END) AS full_reps,
                       SUM(CASE WHEN credit_type = 'exposure_only' THEN 1 ELSE 0 END) AS exposures,
                       SUM(impact_applied_to_progress_json) AS progress_impacts
                FROM vocab_credit_events
                WHERE source_module = ?
                GROUP BY source_section
                """,
                (source_module,),
            ).fetchall()

        def compact(row) -> Dict:
            return {
                "events": int(row["events"] or 0),
                "unique_words": int(row["unique_words"] or 0),
                "partial_reps": int(row["partial_reps"] or 0),
                "full_reps": int(row["full_reps"] or 0),
                "exposures": int(row["exposures"] or 0),
                "progress_impacts": int(row["progress_impacts"] or 0),
            }

        return {
            "source_module": source_module,
            **compact(total),
            "by_section": {
                row["source_section"]: compact(row)
                for row in sections
            },
        }

    def summary(self) -> Dict:
        totals_by_day: Dict[str, Dict] = {}
        by_module: Dict[str, Dict] = {}
        by_section: Dict[str, Dict] = {}
        today_by_module: Dict[str, Dict] = {}
        today_by_section: Dict[str, Dict] = {}
        today = date.today().isoformat()
        with self.connect() as connection:
            baselines = connection.execute(
                "SELECT local_date, module, answered, correct, wrong FROM activity_baselines"
            ).fetchall()
            events = connection.execute(
                """
                SELECT local_date, module, section,
                       COUNT(*) AS answered,
                       SUM(correct) AS correct,
                       SUM(CASE WHEN correct = 0 THEN 1 ELSE 0 END) AS wrong,
                       SUM(active_seconds) AS active_seconds
                FROM activity_events
                GROUP BY local_date, module, section
                """
            ).fetchall()
            vocab_modes_today = connection.execute(
                """
                SELECT mode,
                       COUNT(*) AS answered,
                       SUM(correct) AS correct,
                       SUM(CASE WHEN correct = 0 THEN 1 ELSE 0 END) AS wrong,
                       SUM(active_seconds) AS active_seconds
                FROM activity_events
                WHERE local_date = ? AND module = 'vocab'
                GROUP BY mode
                """,
                (today,),
            ).fetchall()
            daily_vocab_by_day = connection.execute(
                """
                SELECT local_date,
                       COUNT(*) AS answered,
                       SUM(active_seconds) AS active_seconds
                FROM activity_events
                WHERE module = 'vocab' AND mode = 'daily'
                GROUP BY local_date
                """
            ).fetchall()
            recent_events = connection.execute(
                """
                SELECT correct, active_seconds
                FROM activity_events
                WHERE module = 'vocab'
                ORDER BY id DESC
                LIMIT 40
                """
            ).fetchall()
            started = connection.execute(
                "SELECT value FROM hub_metadata WHERE key = 'vocab_baseline_seeded'"
            ).fetchone()

        for row in baselines:
            self._add_counts(totals_by_day, row["local_date"], row)
            self._add_counts(by_module, row["module"], row)
            if row["local_date"] == today:
                self._add_counts(today_by_module, row["module"], row)

        for row in events:
            self._add_counts(totals_by_day, row["local_date"], row, row["active_seconds"])
            self._add_counts(by_module, row["module"], row, row["active_seconds"])
            section_key = f"{row['module']}:{row['section']}"
            self._add_counts(by_section, section_key, row, row["active_seconds"])
            if row["local_date"] == today:
                self._add_counts(today_by_module, row["module"], row, row["active_seconds"])
                self._add_counts(today_by_section, section_key, row, row["active_seconds"])

        today_counts = totals_by_day.get(today, self._empty_counts())
        vocab_today_by_mode: Dict[str, Dict] = {}
        for row in vocab_modes_today:
            self._add_counts(vocab_today_by_mode, row["mode"], row, row["active_seconds"])
        daily_vocab_time_by_day = {
            row["local_date"]: {
                "daily_answered": int(row["answered"] or 0),
                "daily_active_seconds": round(float(row["active_seconds"] or 0), 2),
            }
            for row in daily_vocab_by_day
        }
        recent_days = [
            {"date": day, **values, **daily_vocab_time_by_day.get(day, {})}
            for day, values in sorted(totals_by_day.items())[-7:]
        ]
        fatigue = self._fatigue_signal(list(reversed(recent_events)))
        return {
            "tracking_started_at": started["value"] if started else "",
            "today": today_counts,
            "today_by_module": today_by_module,
            "today_by_section": today_by_section,
            "vocab_today_by_mode": vocab_today_by_mode,
            "by_module": by_module,
            "by_section": by_section,
            "recent_days": recent_days,
            "fatigue": fatigue,
            "afoqt_relationship_diagnostics": self.afoqt_relationship_diagnostics(),
            "afoqt_word_knowledge_diagnostics": self.afoqt_word_knowledge_diagnostics(),
            "afoqt_reading_diagnostics": self.afoqt_reading_diagnostics(),
            "afoqt_vocab_encounters": self.vocab_credit_summary("afoqt"),
        }

    def item_progress(self, module: str, section: str = "") -> Dict[str, Dict]:
        """Return compact lifetime progress for each item in one module."""
        section_clause = " AND events.section = ?" if section else ""
        parameters = (module, section) if section else (module,)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT events.item_key,
                       COUNT(*) AS attempts,
                       SUM(events.correct) AS correct,
                       SUM(CASE WHEN events.correct = 0 THEN 1 ELSE 0 END) AS wrong,
                       (
                           SELECT latest.correct
                             FROM activity_events AS latest
                             WHERE latest.module = events.module
                               AND latest.item_key = events.item_key
                               {"AND latest.section = events.section" if section else ""}
                           ORDER BY latest.id DESC
                           LIMIT 1
                       ) AS last_correct
                FROM activity_events AS events
                WHERE events.module = ?
                {section_clause}
                GROUP BY events.item_key
                """,
                parameters,
            ).fetchall()
        return {
            row["item_key"]: {
                "attempts": int(row["attempts"] or 0),
                "correct": int(row["correct"] or 0),
                "wrong": int(row["wrong"] or 0),
                "last_correct": bool(row["last_correct"]),
            }
            for row in rows
        }

    def module_counts(self, modules: Iterable[str]) -> Dict[str, Dict]:
        """Return lifetime counts for a set of activity modules."""
        module_names = [str(module) for module in modules if str(module)]
        if not module_names:
            return {}
        placeholders = ",".join("?" for _ in module_names)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT module,
                       COUNT(*) AS answered,
                       SUM(correct) AS correct,
                       SUM(CASE WHEN correct = 0 THEN 1 ELSE 0 END) AS wrong,
                       SUM(active_seconds) AS active_seconds
                FROM activity_events
                WHERE module IN ({placeholders})
                GROUP BY module
                """,
                module_names,
            ).fetchall()
        return {
            row["module"]: {
                "answered": int(row["answered"] or 0),
                "correct": int(row["correct"] or 0),
                "wrong": int(row["wrong"] or 0),
                "active_seconds": round(float(row["active_seconds"] or 0), 2),
            }
            for row in rows
        }

    def latest_item_events(
        self,
        module: str,
        section: str = "",
        *,
        wrong_only: bool = False,
        limit: int = 20,
    ) -> list:
        """Return each item's latest event, optionally only unresolved misses."""
        limit = max(1, min(1000, int(limit or 20)))
        section_clause = " AND section = ?" if section else ""
        latest_parameters = [module]
        if section:
            latest_parameters.append(section)
        wrong_clause = " AND events.correct = 0" if wrong_only else ""
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT events.id, events.occurred_at, events.local_date,
                       events.module, events.section, events.mode,
                       events.question_type, events.item_key, events.correct,
                       events.response_seconds, events.active_seconds,
                       events.source, events.session_id, events.details_json
                FROM activity_events AS events
                JOIN (
                    SELECT item_key, MAX(id) AS latest_id
                    FROM activity_events
                    WHERE module = ? {section_clause}
                    GROUP BY item_key
                ) AS latest
                  ON latest.latest_id = events.id
                WHERE events.module = ?
                {"AND events.section = ?" if section else ""}
                {wrong_clause}
                ORDER BY events.id DESC
                LIMIT ?
                """,
                [*latest_parameters, *latest_parameters, limit],
            ).fetchall()
        return [self._event_dict(row) for row in rows]

    def recent_events(self, module: str, section: str = "", *, limit: int = 20) -> list:
        """Return recent raw events for review and saved-answer displays."""
        limit = max(1, min(100, int(limit or 20)))
        section_clause = " AND section = ?" if section else ""
        parameters = [module]
        if section:
            parameters.append(section)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, occurred_at, local_date, module, section, mode,
                       question_type, item_key, correct, response_seconds,
                       active_seconds, source, session_id, details_json
                FROM activity_events
                WHERE module = ? {section_clause}
                ORDER BY id DESC
                LIMIT ?
                """,
                [*parameters, limit],
            ).fetchall()
        return [self._event_dict(row) for row in rows]

    def question_type_diagnostics(self, module: str, section: str = "") -> list:
        """Aggregate correctness by skill or question type, including ephemeral items."""
        section_clause = " AND section = ?" if section else ""
        parameters = (module, section) if section else (module,)
        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT question_type,
                       COUNT(*) AS answered,
                       SUM(correct) AS correct,
                       SUM(CASE WHEN correct = 0 THEN 1 ELSE 0 END) AS wrong
                FROM activity_events
                WHERE module = ? {section_clause}
                GROUP BY question_type
                """,
                parameters,
            ).fetchall()
        return [
            {
                "skill": str(row["question_type"]),
                "attempts": int(row["answered"] or 0),
                "correct": int(row["correct"] or 0),
                "wrong": int(row["wrong"] or 0),
            }
            for row in rows
        ]

    @staticmethod
    def _event_dict(row) -> Dict:
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            details = {}
        return {
            "id": int(row["id"]),
            "occurred_at": row["occurred_at"],
            "local_date": row["local_date"],
            "module": row["module"],
            "section": row["section"],
            "mode": row["mode"],
            "question_type": row["question_type"],
            "item_key": row["item_key"],
            "correct": bool(row["correct"]),
            "response_seconds": round(float(row["response_seconds"] or 0), 2),
            "active_seconds": round(float(row["active_seconds"] or 0), 2),
            "source": row["source"],
            "session_id": row["session_id"],
            "details": details if isinstance(details, dict) else {},
        }

    @staticmethod
    def _event_dict(row) -> Dict:
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            details = {}
        return {
            "id": int(row["id"]),
            "occurred_at": row["occurred_at"],
            "local_date": row["local_date"],
            "module": row["module"],
            "section": row["section"],
            "mode": row["mode"],
            "question_type": row["question_type"],
            "item_key": row["item_key"],
            "correct": bool(row["correct"]),
            "response_seconds": round(float(row["response_seconds"] or 0), 2),
            "active_seconds": round(float(row["active_seconds"] or 0), 2),
            "source": row["source"],
            "session_id": row["session_id"],
            "details": details if isinstance(details, dict) else {},
        }

    @staticmethod
    def _empty_counts() -> Dict:
        return {"answered": 0, "correct": 0, "wrong": 0, "active_seconds": 0.0}

    def _add_counts(self, target: Dict[str, Dict], key: str, row, active_seconds: float = 0.0) -> None:
        counts = target.setdefault(key, self._empty_counts())
        counts["answered"] += int(row["answered"] or 0)
        counts["correct"] += int(row["correct"] or 0)
        counts["wrong"] += int(row["wrong"] or 0)
        counts["active_seconds"] = round(counts["active_seconds"] + float(active_seconds or 0), 2)

    @staticmethod
    def _fatigue_signal(events) -> Dict:
        if len(events) < 40:
            return {
                "status": "building_baseline",
                "message": f"{40 - len(events)} more vocabulary answers needed for a pace comparison.",
            }
        prior = events[:20]
        recent = events[20:]
        prior_accuracy = sum(row["correct"] for row in prior) / 20 * 100
        recent_accuracy = sum(row["correct"] for row in recent) / 20 * 100
        prior_times = [row["active_seconds"] for row in prior if row["active_seconds"] > 0]
        recent_times = [row["active_seconds"] for row in recent if row["active_seconds"] > 0]
        prior_speed = sum(prior_times) / len(prior_times) if prior_times else 0
        recent_speed = sum(recent_times) / len(recent_times) if recent_times else 0
        accuracy_drop = prior_accuracy - recent_accuracy
        speed_increase = 0 if prior_speed <= 0 else (recent_speed - prior_speed) / prior_speed * 100
        fatigued = accuracy_drop >= 10 or speed_increase >= 50
        return {
            "status": "possible_fatigue" if fatigued else "steady",
            "message": (
                "Recent vocabulary accuracy dropped or response time rose; a short break or domain switch may help."
                if fatigued
                else "Recent vocabulary accuracy and response time are holding steady."
            ),
            "prior_accuracy": round(prior_accuracy),
            "recent_accuracy": round(recent_accuracy),
            "prior_response_seconds": round(prior_speed, 1),
            "recent_response_seconds": round(recent_speed, 1),
        }
