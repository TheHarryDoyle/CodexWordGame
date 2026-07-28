import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from hub_stats import ActivityStore


class ActivityStoreMigrationTests(unittest.TestCase):
    def test_existing_activity_database_gains_diagnostic_details_without_losing_rows(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            path = Path(temp_dir) / "activity.db"
            with sqlite3.connect(path) as connection:
                connection.execute(
                    """
                    CREATE TABLE activity_events (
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
                        session_id TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO activity_events VALUES
                    (1, '2026-06-20T10:00:00', '2026-06-20', 'afoqt',
                     'verbal_analogies', 'study', 'synonym', 'legacy-item',
                     1, 4.0, 4.0, 'web', 'legacy-session')
                    """
                )

            store = ActivityStore(str(path))
            self.assertTrue(
                store.record_event(
                    module="afoqt",
                    section="verbal_analogies",
                    mode="study",
                    question_type="tool_user",
                    item_key="new-item",
                    correct=False,
                    response_seconds=8,
                    source="web",
                    session_id="new-session",
                    details={"confusion_type": "tool_user_confused_with_worker_workplace"},
                )
            )
            with store.connect() as connection:
                rows = connection.execute(
                    "SELECT item_key, details_json FROM activity_events ORDER BY id"
                ).fetchall()
            self.assertEqual([row["item_key"] for row in rows], ["legacy-item", "new-item"])
            self.assertEqual(json.loads(rows[0]["details_json"]), {})
            self.assertEqual(
                json.loads(rows[1]["details_json"])["confusion_type"],
                "tool_user_confused_with_worker_workplace",
            )
            self.assertTrue(
                store.record_vocab_credit_events(
                    [{"word": "laconic", "credit_type": "partial_vocab_rep", "impact_applied_to_progress_json": True}],
                    source_module="afoqt",
                    source_section="verbal_analogies",
                    question_id="afoqt-va-001",
                    correctness=True,
                    relation_type="synonym",
                )
            )
            with store.connect() as connection:
                credit = connection.execute("SELECT * FROM vocab_credit_events").fetchone()
            self.assertEqual(credit["word"], "laconic")
            self.assertEqual(credit["credit_type"], "partial_vocab_rep")

    def test_question_type_diagnostics_include_generated_items(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = ActivityStore(str(Path(temp_dir) / "activity.db"))
            for index, correct in enumerate((False, False, True)):
                store.record_event(
                    module="transformations",
                    section="function_transformations",
                    mode="adaptive",
                    question_type="inverse_rewrite",
                    item_key=f"adaptive-{index}",
                    correct=correct,
                    response_seconds=3,
                    source="web",
                    session_id="adaptive-test",
                )
            diagnostics = store.question_type_diagnostics(
                "transformations",
                "function_transformations",
            )
            self.assertEqual(
                diagnostics,
                [{"skill": "inverse_rewrite", "attempts": 3, "correct": 1, "wrong": 2}],
            )

    def test_summary_exposes_today_word_game_time_by_mode(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = ActivityStore(str(Path(temp_dir) / "activity.db"))
            store.record_event(
                module="vocab",
                section="vocabulary",
                mode="daily",
                question_type="definition",
                item_key="laconic",
                correct=True,
                response_seconds=12,
                source="web",
                session_id="daily-test",
            )
            store.record_event(
                module="vocab",
                section="vocabulary",
                mode="unseen",
                question_type="definition",
                item_key="prudent",
                correct=False,
                response_seconds=20,
                source="web",
                session_id="daily-test",
            )

            summary = store.summary()
            self.assertEqual(summary["today_by_module"]["vocab"]["answered"], 2)
            self.assertEqual(summary["today_by_module"]["vocab"]["active_seconds"], 32)
            self.assertEqual(summary["vocab_today_by_mode"]["daily"]["answered"], 1)
            self.assertEqual(summary["vocab_today_by_mode"]["daily"]["active_seconds"], 12)

    def test_summary_exposes_afoqt_unique_vocab_encounters(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = ActivityStore(str(Path(temp_dir) / "activity.db"))
            store.record_vocab_credit_events(
                [
                    {"word": "laconic", "credit_type": "partial_vocab_rep", "impact_applied_to_progress_json": True},
                    {"word": "prudent", "credit_type": "exposure_only", "impact_applied_to_progress_json": False},
                ],
                source_module="afoqt",
                source_section="verbal_analogies",
                question_id="afoqt-va-001",
                correctness=True,
                relation_type="synonym",
            )
            store.record_vocab_credit_events(
                [
                    {"word": "laconic", "credit_type": "full_vocab_rep", "impact_applied_to_progress_json": True},
                ],
                source_module="afoqt",
                source_section="word_knowledge",
                question_id="afoqt-wk-laconic",
                correctness=True,
                relation_type="meaning",
            )
            store.record_vocab_credit_events(
                [
                    {"word": "austere", "credit_type": "partial_vocab_rep", "impact_applied_to_progress_json": True},
                ],
                source_module="gre",
                source_section="text_completion",
                question_id="gre-tc-001",
                correctness=True,
                relation_type="text_completion",
            )

            encounters = store.summary()["afoqt_vocab_encounters"]
            self.assertEqual(encounters["unique_words"], 2)
            self.assertEqual(encounters["events"], 3)
            self.assertEqual(encounters["partial_reps"], 1)
            self.assertEqual(encounters["full_reps"], 1)
            self.assertEqual(encounters["exposures"], 1)
            self.assertEqual(encounters["progress_impacts"], 2)
            self.assertEqual(encounters["by_section"]["verbal_analogies"]["unique_words"], 2)
            self.assertEqual(encounters["by_section"]["word_knowledge"]["unique_words"], 1)

    def test_recent_days_include_daily_word_game_duration_when_available(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = ActivityStore(str(Path(temp_dir) / "activity.db"))
            with store.connect() as connection:
                connection.executemany(
                    """
                    INSERT INTO activity_events (
                        occurred_at, local_date, module, section, mode,
                        question_type, item_key, correct, response_seconds,
                        active_seconds, source, session_id, details_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}')
                    """,
                    [
                        (
                            "2026-06-22T08:00:00",
                            "2026-06-22",
                            "vocab",
                            "vocabulary",
                            "daily",
                            "definition",
                            "laconic",
                            1,
                            1200,
                            1200,
                            "web",
                            "daily-history",
                        ),
                        (
                            "2026-06-22T08:20:00",
                            "2026-06-22",
                            "vocab",
                            "vocabulary",
                            "daily",
                            "reverse",
                            "prudent",
                            0,
                            1140,
                            1140,
                            "web",
                            "daily-history",
                        ),
                        (
                            "2026-06-22T09:00:00",
                            "2026-06-22",
                            "logs",
                            "logarithms",
                            "easy",
                            "evaluate",
                            "log-001",
                            1,
                            10,
                            10,
                            "web",
                            "math-history",
                        ),
                    ],
                )

            day = next(item for item in store.summary()["recent_days"] if item["date"] == "2026-06-22")
            self.assertEqual(day["answered"], 3)
            self.assertEqual(day["daily_answered"], 2)
            self.assertEqual(day["daily_active_seconds"], 2340)

    def test_review_helpers_return_module_counts_recent_answers_and_unresolved_misses(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            store = ActivityStore(str(Path(temp_dir) / "activity.db"))
            store.record_event(
                module="logs",
                section="logarithms",
                mode="easy",
                question_type="evaluate",
                item_key="log-001",
                correct=False,
                response_seconds=4,
                source="web",
                session_id="math-test",
                details={"student_answer": "2", "correct_answer": "3"},
            )
            store.record_event(
                module="logs",
                section="logarithms",
                mode="easy",
                question_type="evaluate",
                item_key="log-002",
                correct=False,
                response_seconds=5,
                source="web",
                session_id="math-test",
                details={"student_answer": "4", "correct_answer": "5"},
            )
            store.record_event(
                module="logs",
                section="logarithms",
                mode="easy",
                question_type="evaluate",
                item_key="log-001",
                correct=True,
                response_seconds=3,
                source="web",
                session_id="math-test",
                details={"student_answer": "3", "correct_answer": "3"},
            )

            counts = store.module_counts(["logs", "factorization"])
            self.assertEqual(counts["logs"]["answered"], 3)
            self.assertEqual(counts["logs"]["correct"], 1)
            self.assertEqual(counts["logs"]["wrong"], 2)

            unresolved = store.latest_item_events(
                "logs",
                "logarithms",
                wrong_only=True,
            )
            self.assertEqual([event["item_key"] for event in unresolved], ["log-002"])
            self.assertEqual(unresolved[0]["details"]["student_answer"], "4")

            recent = store.recent_events("logs", "logarithms", limit=2)
            self.assertEqual([event["item_key"] for event in recent], ["log-001", "log-002"])
            self.assertTrue(recent[0]["correct"])


if __name__ == "__main__":
    unittest.main()
