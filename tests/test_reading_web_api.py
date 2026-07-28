import hashlib
import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from daily_operations import DailyOperationsStore
from hub_stats import ActivityStore
from reading_library import ReadingLibraryStore
from reading_pdf_renderer import ReadingPdfRenderer


class ReadingWebApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_data_files = [
            Path("data/progress.json"),
            Path("data/study_hub.db"),
            Path("data/study_hub.db-shm"),
            Path("data/study_hub.db-wal"),
        ]
        cls.live_data_hashes = {
            path: cls.file_hash(path) for path in cls.live_data_files
        }
        cls.web_temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.old_web_env = {
            key: os.environ.get(key)
            for key in (
                "CODEX_ACTIVITY_DB",
                "CODEX_PROGRESS_FILE",
                "CODEX_HEALTH_TOKEN_FILE",
            )
        }
        os.environ["CODEX_ACTIVITY_DB"] = str(
            Path(cls.web_temp_dir.name) / "activity.db"
        )
        os.environ["CODEX_PROGRESS_FILE"] = str(
            Path(cls.web_temp_dir.name) / "progress.json"
        )
        os.environ["CODEX_HEALTH_TOKEN_FILE"] = str(
            Path(cls.web_temp_dir.name) / "health_tokens.json"
        )
        if "web_app" in sys.modules:
            cls.web_app = importlib.reload(sys.modules["web_app"])
        else:
            cls.web_app = importlib.import_module("web_app")

    @classmethod
    def tearDownClass(cls):
        for key, value in cls.old_web_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        cls.web_temp_dir.cleanup()
        for path, original_hash in cls.live_data_hashes.items():
            if cls.file_hash(path) != original_hash:
                raise AssertionError(f"Reading web API tests modified live {path}")

    def setUp(self):
        self.ignored_data_files = [
            Path("data/progress.json"),
            Path("data/study_hub.db"),
            Path("data/study_hub.db-shm"),
            Path("data/study_hub.db-wal"),
        ]
        self.ignored_data_hashes = {
            path: self.file_hash(path) for path in self.ignored_data_files
        }
        self.old_roots = os.environ.get("CODEX_READING_LIBRARY_DIRS")
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp_dir.name) / "library"
        self.root.mkdir()
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)
        self.activity = ActivityStore(str(Path(self.temp_dir.name) / "activity.db"))
        self.daily = DailyOperationsStore(self.activity)
        self.library = ReadingLibraryStore(self.activity)

        self.original_daily = self.web_app.DAILY_OPERATIONS
        self.original_library = self.web_app.READING_LIBRARY
        self.original_renderer = self.web_app.READING_PDF_RENDERER
        self.web_app.DAILY_OPERATIONS = self.daily
        self.web_app.READING_LIBRARY = self.library

    def tearDown(self):
        self.web_app.DAILY_OPERATIONS = self.original_daily
        self.web_app.READING_LIBRARY = self.original_library
        self.web_app.READING_PDF_RENDERER = self.original_renderer
        if self.old_roots is None:
            os.environ.pop("CODEX_READING_LIBRARY_DIRS", None)
        else:
            os.environ["CODEX_READING_LIBRARY_DIRS"] = self.old_roots
        self.temp_dir.cleanup()
        for path, original_hash in self.ignored_data_hashes.items():
            self.assertEqual(self.file_hash(path), original_hash)

    def test_read_pdf_switches_active_notes_to_next_pdf(self):
        (self.root / "First.pdf").write_bytes(b"%PDF first")
        (self.root / "Second.pdf").write_bytes(b"%PDF second")
        payload = self.library.scan()
        by_name = {item["file_name"]: item for item in payload["items"]}
        first_id = by_name["First.pdf"]["item_id"]
        second_id = by_name["Second.pdf"]["item_id"]
        handler = SimpleNamespace(daily_payload=lambda: self.daily.dashboard())

        first = self.web_app.Handler.start_reading_library_item(
            handler,
            {"item_id": first_id},
        )
        second = self.web_app.Handler.start_reading_library_item(
            handler,
            {"item_id": second_id},
        )

        self.assertTrue(first["ok"])
        self.assertTrue(first["notes_attached"])
        self.assertTrue(second["ok"])
        self.assertTrue(second["notes_attached"])
        self.assertEqual(second["item"]["item_id"], second_id)
        self.assertIn("Reading session switched", second["message"])

        active = self.daily.latest_session("kindle")
        self.assertEqual(active["session_id"], second["session"]["session_id"])
        self.assertEqual(active["details"]["reading_item_id"], second_id)
        self.assertEqual(
            self.daily.get_session(first["session"]["session_id"])["status"],
            "cancelled",
        )

    def test_pdf_info_uses_validated_library_item(self):
        pdf = self.root / "Pages.pdf"
        pdf.write_bytes(b"%PDF page info")
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]

        class FakeRenderer:
            def __init__(self):
                self.path = ""

            def info(self, path):
                self.path = path
                return {
                    "renderer_available": True,
                    "page_count": 9,
                    "message": "fake renderer ready",
                }

        fake_renderer = FakeRenderer()
        self.web_app.READING_PDF_RENDERER = fake_renderer
        captured = {}
        handler = SimpleNamespace(
            send_json=lambda payload, status=200: captured.update(
                {"payload": payload, "status": status}
            )
        )

        self.web_app.Handler.send_reading_pdf_info(handler, item_id)

        self.assertEqual(captured["status"], 200)
        self.assertTrue(captured["payload"]["ok"])
        self.assertTrue(captured["payload"]["renderer_available"])
        self.assertEqual(captured["payload"]["page_count"], 9)
        self.assertEqual(Path(fake_renderer.path), pdf.resolve())

    def test_json_request_limit_covers_maximum_audio_upload(self):
        encoded_audio_bytes = ((self.web_app.MAX_AUDIO_BYTES + 2) // 3) * 4
        self.assertGreater(self.web_app.MAX_READING_AUDIO_REQUEST_BYTES, encoded_audio_bytes)
        self.assertLess(
            self.web_app.MAX_JSON_REQUEST_BYTES,
            self.web_app.MAX_READING_AUDIO_REQUEST_BYTES,
        )

    def test_reading_note_context_maps_finished_page_to_pdf_bookmark(self):
        pdf = self.root / "Outlined.pdf"
        pdf.write_bytes(b"%PDF outline")
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]
        handler = SimpleNamespace(
            daily_payload=lambda: self.daily.dashboard(),
            reading_page_from_details=self.web_app.Handler.reading_page_from_details,
        )
        started = self.web_app.Handler.start_reading_library_item(
            handler,
            {"item_id": item_id, "start_position": "Page 5"},
        )
        completed = self.daily.complete_session(
            "kindle",
            started["session"]["session_id"],
            details={"current_position": "Page 12", "end_position": "Page 12"},
        )

        class FakeRenderer:
            @staticmethod
            def info(path):
                self.assertEqual(Path(path), pdf.resolve())
                return {
                    "renderer_available": True,
                    "page_count": 30,
                    "outline": [
                        {"order": 1, "level": 1, "title": "Preface", "page": 1},
                        {"order": 2, "level": 1, "title": "Chapter 1", "page": 10},
                    ],
                }

            section_at_page = staticmethod(ReadingPdfRenderer.section_at_page)

            @staticmethod
            def extract_text_range(path, start_page, end_page):
                self.assertEqual(Path(path), pdf.resolve())
                self.assertEqual((start_page, end_page), (5, 12))
                return {
                    "text": "[PDF page 12]\nA stationary spread mean reverts.",
                    "included_pages": [5, 12],
                    "truncated": True,
                }

        self.web_app.READING_PDF_RENDERER = FakeRenderer()
        context = self.web_app.Handler.reading_note_context(
            handler,
            completed["session_id"],
        )

        self.assertEqual(context["reading_end_page"], 12)
        self.assertEqual(context["reading_section_title"], "Chapter 1")
        self.assertEqual(context["reading_section_order"], 2)
        self.assertEqual(context["reading_section_page"], 10)
        self.assertEqual(context["reading_start_page"], 5)
        self.assertIn("stationary spread", context["reading_source_excerpt"])
        self.assertEqual(context["reading_source_pages"], [5, 12])
        self.assertTrue(context["reading_source_truncated"])

    def test_save_page_position_updates_matching_active_reading_session(self):
        (self.root / "SaveMe.pdf").write_bytes(b"%PDF save page")
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]
        handler = SimpleNamespace(daily_payload=lambda: self.daily.dashboard())
        handler.update_active_reading_session_position = (
            lambda item: self.web_app.Handler.update_active_reading_session_position(
                handler,
                item,
            )
        )
        started = self.web_app.Handler.start_reading_library_item(
            handler,
            {"item_id": item_id},
        )

        saved = self.web_app.Handler.save_reading_library_position(
            handler,
            {
                "item_id": item_id,
                "locator_type": "page",
                "locator_value": "Page 15",
            },
        )

        self.assertTrue(started["ok"])
        self.assertTrue(saved["ok"])
        self.assertEqual(saved["item"]["position"]["locator_type"], "page")
        self.assertEqual(saved["item"]["position"]["locator_value"], "Page 15")
        active = self.daily.latest_session("kindle")
        self.assertEqual(active["details"]["reading_item_id"], item_id)
        self.assertEqual(active["details"]["current_position"], "Page 15")
        self.assertEqual(saved["dashboard"]["routines"][0]["active_session"]["details"]["current_position"], "Page 15")

    def test_finishing_pdf_session_keeps_page_locator_type(self):
        (self.root / "FinishMe.pdf").write_bytes(b"%PDF finish page")
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]
        handler = SimpleNamespace(daily_payload=lambda: self.daily.dashboard())
        started = self.web_app.Handler.start_reading_library_item(
            handler,
            {"item_id": item_id},
        )
        completed = self.daily.complete_session(
            "kindle",
            started["session"]["session_id"],
            details={"current_position": "Page 22", "end_position": "Page 22"},
        )

        saved = self.web_app.Handler.update_reading_library_position_from_session(
            handler,
            completed,
        )

        self.assertEqual(saved["position"]["locator_type"], "page")
        self.assertEqual(saved["position"]["locator_value"], "Page 22")
        self.assertEqual(saved["position"]["last_session_id"], completed["session_id"])

    def test_pdf_thumbnail_uses_low_zoom_first_page(self):
        pdf = self.root / "Thumb.pdf"
        pdf.write_bytes(b"%PDF thumbnail")
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]

        class FakeRenderer:
            def __init__(self):
                self.calls = []

            def render_page_png(self, path, page_number, zoom=1.65):
                self.calls.append((Path(path), page_number, zoom))
                return b"PNG"

        fake_renderer = FakeRenderer()
        self.web_app.READING_PDF_RENDERER = fake_renderer
        captured = {"headers": []}
        handler = SimpleNamespace(
            send_response=lambda status: captured.update({"status": status}),
            send_header=lambda key, value: captured["headers"].append((key, value)),
            end_headers=lambda: None,
            wfile=SimpleNamespace(write=lambda data: captured.update({"body": data})),
        )

        self.web_app.Handler.send_reading_pdf_thumbnail(handler, item_id)

        self.assertEqual(captured["status"], 200)
        self.assertEqual(captured["body"], b"PNG")
        self.assertEqual(fake_renderer.calls, [(pdf.resolve(), 1, 0.34)])

    @staticmethod
    def file_hash(path: Path):
        if not path.exists():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
