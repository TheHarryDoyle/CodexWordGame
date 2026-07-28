import hashlib
import importlib
import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from daily_operations import DailyOperationsStore
from hub_stats import ActivityStore


class SpanishVoiceStoreTests(unittest.TestCase):
    def setUp(self):
        self.live_progress = Path("data/progress.json")
        self.live_progress_hash = self.file_hash(self.live_progress)
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.store = DailyOperationsStore(
            ActivityStore(str(Path(self.temp_dir.name) / "activity.db"))
        )

    def tearDown(self):
        self.temp_dir.cleanup()
        self.assertEqual(self.file_hash(self.live_progress), self.live_progress_hash)

    def test_voice_completion_is_separate_and_rosetta_profile_is_redacted(self):
        self.store.update_profile("rosetta_stone", "Week 1 Day 2", "Grammar")
        self.store.update_profile("codechef", "Radix sort", "Solve the exercise")
        active = self.store.start_session("rosetta_stone")

        with self.assertRaisesRegex(ValueError, "Finish Rosetta"):
            self.store.mark_spanish_voice_complete(active["session_id"])

        completed = self.store.complete_session(
            "rosetta_stone",
            active["session_id"],
            quantity=1,
            note="Completed one Rosetta lesson.",
        )
        self.store.record_rosetta_focus(90)
        before = self.store.get_session(completed["session_id"])
        focus_before = self.store.rosetta_focus_status()

        first = self.store.mark_spanish_voice_complete(completed["session_id"])
        repeated = self.store.mark_spanish_voice_complete(completed["session_id"])

        voice = first["details"]["spanish_voice"]
        self.assertTrue(voice["completed"])
        self.assertEqual(voice["completion_method"], "manual_finish")
        self.assertTrue(voice["completed_at"])
        self.assertEqual(repeated["details"]["spanish_voice"], voice)
        self.assertEqual(first["quantity"], before["quantity"])
        self.assertEqual(first["duration_seconds"], before["duration_seconds"])
        self.assertEqual(first["completed_at"], before["completed_at"])
        self.assertEqual(first["note"], before["note"])
        self.assertEqual(first["study_notes"], "")
        self.assertNotIn("spanish_conversation", first["details"])
        self.assertEqual(self.store.rosetta_focus_status(), focus_before)

        board = self.store.dashboard()
        rosetta = next(row for row in board["routines"] if row["key"] == "rosetta_stone")
        codechef = next(row for row in board["routines"] if row["key"] == "codechef")
        self.assertEqual(rosetta["today_quantity"], 1)
        self.assertEqual(rosetta["profile"]["current_position"], "")
        self.assertEqual(rosetta["profile"]["next_step"], "")
        self.assertEqual(codechef["profile"]["current_position"], "Radix sort")
        self.assertEqual(codechef["profile"]["next_step"], "Solve the exercise")
        self.assertEqual(
            self.store.get_profile("rosetta_stone")["current_position"],
            "Week 1 Day 2",
        )

    @staticmethod
    def file_hash(path):
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


class SpanishVoiceApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_data_paths = [
            Path("data/progress.json"),
            Path("data/study_hub.db"),
            Path("data/study_hub.db-shm"),
            Path("data/study_hub.db-wal"),
        ]
        cls.live_data_hashes = {
            path: cls.file_hash(path) for path in cls.live_data_paths
        }
        cls.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.old_environment = {
            key: os.environ.get(key)
            for key in (
                "CODEX_ACTIVITY_DB",
                "CODEX_PROGRESS_FILE",
                "CODEX_HEALTH_TOKEN_FILE",
                "CODEX_HEALTH_AUTO_SYNC_ON_START",
            )
        }
        os.environ["CODEX_ACTIVITY_DB"] = str(Path(cls.temp_dir.name) / "activity.db")
        os.environ["CODEX_PROGRESS_FILE"] = str(Path(cls.temp_dir.name) / "progress.json")
        os.environ["CODEX_HEALTH_TOKEN_FILE"] = str(
            Path(cls.temp_dir.name) / "health_tokens.json"
        )
        os.environ["CODEX_HEALTH_AUTO_SYNC_ON_START"] = "0"
        if "web_app" in sys.modules:
            cls.web_app = importlib.reload(sys.modules["web_app"])
        else:
            cls.web_app = importlib.import_module("web_app")
        cls.progress_path = Path(os.environ["CODEX_PROGRESS_FILE"])
        cls.progress_hash = cls.file_hash(cls.progress_path)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.web_app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    def setUp(self):
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute("DELETE FROM routine_focus_daily")
            connection.execute("DELETE FROM routine_sessions")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        for key, value in cls.old_environment.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        cls.temp_dir.cleanup()
        for path, original_hash in cls.live_data_hashes.items():
            if cls.file_hash(path) != original_hash:
                raise AssertionError(f"Spanish Voice tests modified live {path}")

    def test_api_marks_voice_without_transcript_or_second_rosetta_credit(self):
        active = self.web_app.DAILY_OPERATIONS.start_session("rosetta_stone")
        blocked_active = self.post_json(
            "/api/daily/spanish-voice/complete",
            {"session_id": active["session_id"]},
        )
        self.assertFalse(blocked_active["ok"])
        self.assertIn("Finish Rosetta", blocked_active["message"])

        self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            active["session_id"],
            quantity=1,
            note="Completed Rosetta.",
        )
        self.web_app.DAILY_OPERATIONS.record_rosetta_focus(75)
        before = self.web_app.DAILY_OPERATIONS.get_session(active["session_id"])
        focus_before = self.web_app.DAILY_OPERATIONS.rosetta_focus_status()

        saved = self.post_json("/api/daily/spanish-voice/complete", {})
        repeated = self.post_json("/api/daily/spanish-voice/complete", {})
        stored = self.web_app.DAILY_OPERATIONS.get_session(active["session_id"])

        self.assertTrue(saved["ok"])
        self.assertEqual(saved["session"]["session_id"], active["session_id"])
        self.assertTrue(saved["session"]["details"]["spanish_voice"]["completed"])
        self.assertEqual(
            saved["session"]["details"]["spanish_voice"]["completion_method"],
            "manual_finish",
        )
        self.assertEqual(
            repeated["session"]["details"]["spanish_voice"]["completed_at"],
            saved["session"]["details"]["spanish_voice"]["completed_at"],
        )
        self.assertEqual(stored["quantity"], before["quantity"])
        self.assertEqual(stored["duration_seconds"], before["duration_seconds"])
        self.assertEqual(stored["completed_at"], before["completed_at"])
        self.assertEqual(stored["study_notes"], "")
        self.assertNotIn("spanish_conversation", stored["details"])
        self.assertEqual(self.web_app.DAILY_OPERATIONS.rosetta_focus_status(), focus_before)
        rosetta = next(
            row
            for row in saved["dashboard"]["routines"]
            if row["key"] == "rosetta_stone"
        )
        self.assertEqual(rosetta["today_quantity"], 1)
        self.assertEqual(self.file_hash(self.progress_path), self.progress_hash)

        foreign_origin = Request(
            f"{self.base_url}/api/daily/spanish-voice/complete",
            data=b"{}",
            headers={"Content-Type": "application/json", "Origin": "https://example.com"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as blocked:
            urlopen(foreign_origin, timeout=5)
        self.assertEqual(blocked.exception.code, 403)

    def test_api_falls_back_to_yesterdays_completed_rosetta_session(self):
        completed = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute(
                "UPDATE routine_sessions SET local_date = ? WHERE session_id = ?",
                (yesterday, completed["session_id"]),
            )

        saved = self.post_json("/api/daily/spanish-voice/complete", {})

        self.assertTrue(saved["ok"])
        self.assertEqual(saved["session"]["session_id"], completed["session_id"])
        self.assertEqual(saved["session"]["local_date"], yesterday)
        stored = self.web_app.DAILY_OPERATIONS.get_session(completed["session_id"])
        self.assertEqual(stored["quantity"], 1)
        self.assertEqual(stored["study_notes"], "")
        self.assertNotIn("spanish_conversation", stored["details"])
        self.assertEqual(self.file_hash(self.progress_path), self.progress_hash)

    def test_legacy_saved_conversation_is_exposed_as_voice_completion(self):
        completed = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        legacy_details = {
            "spanish_conversation": {
                "completed": True,
                "count": 1,
                "last_received_at": "2026-07-20T18:29:03",
            }
        }
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute(
                "UPDATE routine_sessions SET details_json = ? WHERE session_id = ?",
                (
                    json.dumps(legacy_details, separators=(",", ":")),
                    completed["session_id"],
                ),
            )

        stored = self.web_app.DAILY_OPERATIONS.get_session(completed["session_id"])
        status = self.web_app.Handler.spanish_session_status(stored)

        self.assertNotIn("spanish_voice", stored["details"])
        self.assertTrue(status["details"]["spanish_voice"]["completed"])
        self.assertEqual(
            status["details"]["spanish_voice"]["completion_method"],
            "conversation_saved_legacy",
        )
        self.assertEqual(
            status["details"]["spanish_voice"]["completed_at"],
            "2026-07-20T18:29:03",
        )

    @classmethod
    def post_json(cls, path, payload):
        request = Request(
            f"{cls.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def file_hash(path):
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""


if __name__ == "__main__":
    unittest.main()
