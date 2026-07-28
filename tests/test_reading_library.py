import hashlib
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from hub_stats import ActivityStore
from reading_library import ReadingLibraryStore


class ReadingLibraryStoreTests(unittest.TestCase):
    def setUp(self):
        self.live_progress = Path("data/progress.json")
        self.live_progress_hash = self.file_hash(self.live_progress)
        self.old_roots = os.environ.get("CODEX_READING_LIBRARY_DIRS")
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp_dir.name) / "library"
        self.root.mkdir()
        self.activity = ActivityStore(str(Path(self.temp_dir.name) / "activity.db"))
        self.library = ReadingLibraryStore(self.activity)

    def tearDown(self):
        if self.old_roots is None:
            os.environ.pop("CODEX_READING_LIBRARY_DIRS", None)
        else:
            os.environ["CODEX_READING_LIBRARY_DIRS"] = self.old_roots
        self.temp_dir.cleanup()
        self.assertEqual(self.file_hash(self.live_progress), self.live_progress_hash)

    def test_scan_indexes_supported_files_as_metadata_only(self):
        (self.root / "The_Trial.pdf").write_bytes(b"%PDF metadata test")
        (self.root / "Archive.AZW3").write_bytes(b"azw3")
        (self.root / "Lecture.mp4").write_bytes(b"video")
        (self.root / "voice.MP3").write_bytes(b"audio")
        (self.root / "Local Notes.md").write_text("# Notes", encoding="utf-8")
        (self.root / "ignore.docx").write_bytes(b"not indexed")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)

        payload = self.library.scan()
        by_name = {item["file_name"]: item for item in payload["items"]}

        self.assertEqual(payload["latest_scan"]["status"], "ok")
        self.assertEqual(payload["counts"]["total"], 2)
        self.assertNotIn("ignore.docx", by_name)
        self.assertNotIn("Local Notes.md", by_name)
        self.assertNotIn("Lecture.mp4", by_name)
        self.assertNotIn("voice.MP3", by_name)
        self.assertEqual(by_name["The_Trial.pdf"]["scan_status"], "ready")
        self.assertEqual(by_name["The_Trial.pdf"]["display_title"], "The Trial")
        self.assertEqual(by_name["Archive.AZW3"]["type_bucket"], "conversion")
        self.assertEqual(by_name["Archive.AZW3"]["scan_status"], "conversion_needed")
        self.assertTrue(Path(by_name["The_Trial.pdf"]["path"]).is_absolute())

    def test_scan_marks_previously_seen_files_missing(self):
        book = self.root / "Book.pdf"
        book.write_bytes(b"pdf")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)
        first = self.library.scan()
        item_id = first["items"][0]["item_id"]

        book.unlink()
        second = self.library.scan()
        items = {item["item_id"]: item for item in second["items"]}
        self.assertEqual(items[item_id]["scan_status"], "missing")

    def test_scan_reads_epub_package_title_without_extracting_book_content(self):
        epub = self.root / "fallback-name.epub"
        self.write_minimal_epub(epub)
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)

        payload = self.library.scan()
        item = payload["items"][0]
        self.assertEqual(item["display_title"], "Package Title")
        self.assertEqual(item["author"], "A. Writer")
        self.assertEqual(item["metadata"]["metadata_source"], "epub_package")

    def test_scan_normalizes_course_folder_metadata(self):
        course = self.root / "Complete Guide on RedHat Certified Engineer Cert(RHCE-EX294)"
        lesson = (
            course
            / "[TutsNode.com] - Complete Guide on RedHat Certified Engineer Cert(RHCE-EX294)"
            / "10. Working With Roles"
            / "10.1 10. Ansible Roles.pdf"
        )
        lesson.parent.mkdir(parents=True)
        lesson.write_bytes(b"%PDF course lesson")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)

        payload = self.library.scan()
        item = payload["items"][0]

        self.assertEqual(item["display_title"], "10.1 Ansible Roles")
        self.assertEqual(
            item["collection_title"],
            "Complete Guide on RedHat Certified Engineer Cert(RHCE EX294)",
        )
        self.assertEqual(item["section_title"], "10. Working With Roles")
        self.assertEqual(item["lesson_number"], "10.1")
        self.assertIn("10. Working With Roles", item["relative_path"])

    def test_save_position_records_manual_locator_without_reading_book(self):
        (self.root / "Book.pdf").write_bytes(b"%PDF metadata test")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]

        item = self.library.save_position(
            item_id,
            locator_value="Page 42",
            percent=37.5,
            section_label="Chapter 4",
            note="Resume at the worked examples.",
        )

        self.assertEqual(item["position"]["locator_value"], "Page 42")
        self.assertEqual(item["position"]["percent"], 37.5)
        self.assertEqual(item["position"]["section_label"], "Chapter 4")
        self.assertEqual(item["position"]["note"], "Resume at the worked examples.")
        self.assertEqual(item["position"]["last_completed_range"], "")

        reloaded = self.library.library_payload()["items"][0]
        self.assertEqual(reloaded["position"]["locator_value"], "Page 42")

    def test_mark_opened_preserves_saved_position(self):
        (self.root / "Book.pdf").write_bytes(b"%PDF metadata test")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)
        payload = self.library.scan()
        item_id = payload["items"][0]["item_id"]
        self.library.save_position(
            item_id,
            locator_value="Chapter 2",
            last_completed_range="Chapter 1",
            last_session_id="routine-test",
        )

        item = self.library.mark_opened(item_id)

        self.assertEqual(item["position"]["locator_value"], "Chapter 2")
        self.assertEqual(item["position"]["last_completed_range"], "Chapter 1")
        self.assertEqual(item["position"]["last_session_id"], "routine-test")
        self.assertTrue(item["position"]["last_opened_at"])

    def test_readable_pdf_item_allows_only_existing_indexed_pdfs(self):
        pdf = self.root / "Book.pdf"
        pdf.write_bytes(b"%PDF metadata test")
        archive = self.root / "Archive.azw3"
        archive.write_bytes(b"conversion")
        os.environ["CODEX_READING_LIBRARY_DIRS"] = str(self.root)
        payload = self.library.scan()
        by_name = {item["file_name"]: item for item in payload["items"]}

        item = self.library.readable_pdf_item(by_name["Book.pdf"]["item_id"])
        self.assertEqual(Path(item["path"]), pdf.resolve())

        with self.assertRaises(ValueError):
            self.library.readable_pdf_item(by_name["Archive.azw3"]["item_id"])

        pdf.unlink()
        self.library.scan()
        with self.assertRaises(FileNotFoundError):
            self.library.readable_pdf_item(by_name["Book.pdf"]["item_id"])

    def test_scan_without_configured_roots_records_status_only(self):
        os.environ.pop("CODEX_READING_LIBRARY_DIRS", None)

        payload = self.library.scan()
        self.assertEqual(payload["latest_scan"]["status"], "not_configured")
        self.assertEqual(payload["items"], [])
        self.assertEqual(payload["counts"]["total"], 0)

    @staticmethod
    def write_minimal_epub(path: Path) -> None:
        container = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
"""
        package = """<?xml version="1.0" encoding="UTF-8"?>
<package version="3.0" xmlns="http://www.idpf.org/2007/opf">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Package Title</dc:title>
    <dc:creator>A. Writer</dc:creator>
  </metadata>
</package>
"""
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("META-INF/container.xml", container)
            archive.writestr("OPS/content.opf", package)

    @staticmethod
    def file_hash(path: Path):
        if not path.exists():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()
