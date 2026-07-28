import hashlib
import json
import os
import re
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional
from xml.etree import ElementTree


BOOK_EXTENSIONS = {".pdf", ".epub", ".mobi", ".azw", ".azw3"}
SUPPORTED_EXTENSIONS = BOOK_EXTENSIONS
CONVERSION_EXTENSIONS = {".mobi", ".azw", ".azw3"}
SKIPPED_DIR_NAMES = {
    "$recycle.bin",
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".venv",
    "appdata",
    "application data",
    "cookies",
    "local settings",
    "venv",
    "env",
    "my documents",
    "my music",
    "my pictures",
    "my videos",
    "nethood",
    "perflogs",
    "printhood",
    "program files",
    "program files (x86)",
    "programdata",
    "recent",
    "recovery",
    "sendto",
    "start menu",
    "system volume information",
    "templates",
    "windows",
    "node_modules",
    "reading_audio",
    "reading_cache",
    "khan_browser_profile",
}


class ReadingLibraryStore:
    """Metadata-only local file inventory for the Reading Workspace."""

    def __init__(self, activity_store):
        self.activity_store = activity_store
        self.initialize()

    def connect(self):
        return self.activity_store.connect()

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS reading_library_items (
                    item_id TEXT PRIMARY KEY,
                    root_label TEXT NOT NULL,
                    root_path TEXT NOT NULL,
                    absolute_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    type_bucket TEXT NOT NULL,
                    display_title TEXT NOT NULL,
                    author TEXT NOT NULL DEFAULT '',
                    file_size INTEGER NOT NULL,
                    modified_at TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    scan_status TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    last_scan_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_reading_library_path
                    ON reading_library_items(absolute_path);
                CREATE INDEX IF NOT EXISTS idx_reading_library_type
                    ON reading_library_items(type_bucket, scan_status);

                CREATE TABLE IF NOT EXISTS reading_library_positions (
                    item_id TEXT PRIMARY KEY,
                    locator_type TEXT NOT NULL DEFAULT 'manual',
                    locator_value TEXT NOT NULL DEFAULT '',
                    percent REAL NOT NULL DEFAULT 0,
                    section_label TEXT NOT NULL DEFAULT '',
                    note TEXT NOT NULL DEFAULT '',
                    last_completed_range TEXT NOT NULL DEFAULT '',
                    last_session_id TEXT NOT NULL DEFAULT '',
                    last_opened_at TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL DEFAULT '',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_reading_library_positions_recent
                    ON reading_library_positions(last_opened_at, updated_at);

                CREATE TABLE IF NOT EXISTS reading_library_scans (
                    scan_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    root_count INTEGER NOT NULL,
                    found_count INTEGER NOT NULL,
                    error_count INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )

    def configured_roots(self, env_value: Optional[str] = None) -> List[Dict]:
        raw = os.environ.get("CODEX_READING_LIBRARY_DIRS", "") if env_value is None else env_value
        roots = []
        seen = set()
        for part in str(raw or "").split(";"):
            clean = part.strip().strip('"').strip("'")
            if not clean:
                continue
            path = os.path.abspath(os.path.expanduser(os.path.expandvars(clean)))
            key = os.path.normcase(path)
            if key in seen:
                continue
            seen.add(key)
            roots.append(
                {
                    "path": path,
                    "label": self._root_label(path),
                    "exists": os.path.isdir(path),
                }
            )
        return roots

    def library_payload(self) -> Dict:
        items = self.items()
        return {
            "ok": True,
            "configured_roots": self.configured_roots(),
            "latest_scan": self.latest_scan(),
            "items": items,
            "counts": self.counts(items),
            "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        }

    def scan(self) -> Dict:
        roots = self.configured_roots()
        started_at = datetime.now().isoformat(timespec="seconds")
        scan_id = self._scan_id(started_at)
        errors = []
        seen_ids = set()
        found_count = 0

        if not roots:
            message = "Set CODEX_READING_LIBRARY_DIRS to one or more local folders before scanning."
            self._record_scan(
                scan_id,
                started_at,
                "not_configured",
                roots,
                found_count,
                errors,
                message,
            )
            return self.library_payload()

        for root in roots:
            if not root["exists"]:
                errors.append({"root": root["path"], "message": "Folder does not exist."})
                continue
            for file_path in self._iter_supported_files(root["path"], errors):
                try:
                    item = self._metadata_for_path(file_path, root, started_at)
                    self._upsert_item(item)
                    seen_ids.add(item["item_id"])
                    found_count += 1
                except OSError as exc:
                    errors.append({"path": str(file_path), "message": str(exc)})

        self._mark_missing(roots, seen_ids, started_at)
        status = "ok" if not errors else "partial"
        message = (
            f"Indexed {found_count} local item{'s' if found_count != 1 else ''}."
            if status == "ok"
            else f"Indexed {found_count} local item{'s' if found_count != 1 else ''} with {len(errors)} scan issue{'s' if len(errors) != 1 else ''}."
        )
        self._record_scan(scan_id, started_at, status, roots, found_count, errors, message)
        return self.library_payload()

    def items(self) -> List[Dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM reading_library_items
                ORDER BY
                    CASE scan_status
                        WHEN 'ready' THEN 0
                        WHEN 'conversion_needed' THEN 1
                        WHEN 'missing' THEN 3
                        ELSE 4
                    END,
                    lower(display_title),
                    lower(file_name)
                """
            ).fetchall()
            positions = self._positions_for_item_ids(
                connection,
                [row["item_id"] for row in rows],
            )
        items = []
        for row in rows:
            item = self._public_item(row)
            item["position"] = positions.get(item["item_id"], {})
            items.append(item)
        return items

    def get_item(self, item_id: str) -> Optional[Dict]:
        clean_id = str(item_id or "").strip()
        if not clean_id:
            return None
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM reading_library_items WHERE item_id = ?",
                (clean_id,),
            ).fetchone()
            if not row:
                return None
            position = self._position_for_item_id(connection, clean_id)
        item = self._public_item(row)
        item["position"] = position or {}
        return item

    def save_position(
        self,
        item_id: str,
        *,
        locator_value: str = "",
        locator_type: str = "manual",
        percent=0,
        section_label: str = "",
        note: str = "",
        last_completed_range: str = "",
        last_session_id: str = "",
        mark_opened: bool = False,
        details: Optional[Dict] = None,
    ) -> Dict:
        clean_id = str(item_id or "").strip()
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM reading_library_items WHERE item_id = ?",
                (clean_id,),
            ).fetchone()
            if not row:
                raise KeyError("Unknown reading library item.")
            existing = self._position_for_item_id(connection, clean_id)
            clean_position = {
                "item_id": clean_id,
                "locator_type": self._clean_text(locator_type or "manual", 40) or "manual",
                "locator_value": self._clean_text(locator_value, 200),
                "percent": self._clean_percent(percent),
                "section_label": self._clean_text(section_label, 300),
                "note": self._clean_text(note, 1000),
                "last_completed_range": (
                    self._clean_text(last_completed_range, 300)
                    or existing.get("last_completed_range", "")
                ),
                "last_session_id": (
                    self._clean_text(last_session_id, 80)
                    or existing.get("last_session_id", "")
                ),
                "last_opened_at": now if mark_opened else existing.get("last_opened_at", ""),
                "updated_at": now,
                "details": self._clean_details(details),
            }
            connection.execute(
                """
                INSERT INTO reading_library_positions (
                    item_id, locator_type, locator_value, percent,
                    section_label, note, last_completed_range, last_session_id,
                    last_opened_at, updated_at, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    locator_type = excluded.locator_type,
                    locator_value = excluded.locator_value,
                    percent = excluded.percent,
                    section_label = excluded.section_label,
                    note = excluded.note,
                    last_completed_range = excluded.last_completed_range,
                    last_session_id = excluded.last_session_id,
                    last_opened_at = excluded.last_opened_at,
                    updated_at = excluded.updated_at,
                    details_json = excluded.details_json
                """,
                (
                    clean_position["item_id"],
                    clean_position["locator_type"],
                    clean_position["locator_value"],
                    clean_position["percent"],
                    clean_position["section_label"],
                    clean_position["note"],
                    clean_position["last_completed_range"],
                    clean_position["last_session_id"],
                    clean_position["last_opened_at"],
                    clean_position["updated_at"],
                    json.dumps(
                        clean_position["details"],
                        ensure_ascii=True,
                        separators=(",", ":"),
                    ),
                ),
            )
        item = self.get_item(clean_id)
        if not item:
            raise KeyError("Unknown reading library item.")
        return item

    def mark_opened(self, item_id: str) -> Dict:
        item = self.get_item(item_id)
        if not item:
            raise KeyError("Unknown reading library item.")
        position = item.get("position") or {}
        return self.save_position(
            item_id,
            locator_type=position.get("locator_type", "manual"),
            locator_value=position.get("locator_value", ""),
            percent=position.get("percent", 0),
            section_label=position.get("section_label", ""),
            note=position.get("note", ""),
            mark_opened=True,
            details=position.get("details", {}),
        )

    def readable_pdf_item(self, item_id: str) -> Dict:
        item = self.get_item(item_id)
        if not item:
            raise KeyError("Unknown reading library item.")
        if item.get("scan_status") == "missing":
            raise FileNotFoundError("That reading item is currently missing from disk.")
        if item.get("type_bucket") != "pdf" or item.get("extension") != "pdf":
            raise ValueError("Only indexed PDF files can be opened in the Hub reader right now.")

        root_path = os.path.abspath(str(item.get("root_path") or ""))
        absolute_path = os.path.abspath(str(item.get("path") or ""))
        if not root_path or not absolute_path:
            raise ValueError("That reading item does not have a usable local path.")
        try:
            within_root = os.path.commonpath([root_path, absolute_path]) == root_path
        except ValueError:
            within_root = False
        if not within_root:
            raise ValueError("That reading item is outside its indexed library root.")
        if not os.path.isfile(absolute_path):
            raise FileNotFoundError("That PDF is no longer available on disk.")
        if Path(absolute_path).suffix.lower() != ".pdf":
            raise ValueError("Only PDF files can be opened in the Hub reader right now.")
        item["path"] = absolute_path
        return item

    def latest_scan(self) -> Dict:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM reading_library_scans
                ORDER BY started_at DESC
                LIMIT 1
                """
            ).fetchone()
        if not row:
            return {}
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            details = {}
        return {
            "scan_id": row["scan_id"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "status": row["status"],
            "root_count": int(row["root_count"] or 0),
            "found_count": int(row["found_count"] or 0),
            "error_count": int(row["error_count"] or 0),
            "message": row["message"],
            "details": details if isinstance(details, dict) else {},
        }

    @staticmethod
    def counts(items: Iterable[Dict]) -> Dict:
        result = {
            "total": 0,
            "by_type": {},
            "by_status": {},
            "books": 0,
            "conversion_needed": 0,
        }
        for item in items:
            result["total"] += 1
            type_bucket = item["type_bucket"]
            status = item["scan_status"]
            result["by_type"][type_bucket] = result["by_type"].get(type_bucket, 0) + 1
            result["by_status"][status] = result["by_status"].get(status, 0) + 1
            if type_bucket in {"pdf", "epub", "conversion"}:
                result["books"] += 1
            if status == "conversion_needed":
                result["conversion_needed"] += 1
        return result

    def _iter_supported_files(self, root_path: str, errors: List[Dict]):
        def on_error(exc):
            errors.append({"path": getattr(exc, "filename", root_path), "message": str(exc)})

        for current_dir, dir_names, file_names in os.walk(root_path, onerror=on_error):
            dir_names[:] = [
                name
                for name in dir_names
                if name.lower() not in SKIPPED_DIR_NAMES
            ]
            for file_name in file_names:
                path = Path(current_dir) / file_name
                if path.suffix.lower() in SUPPORTED_EXTENSIONS:
                    yield path

    def _metadata_for_path(self, path: Path, root: Dict, scanned_at: str) -> Dict:
        stat = path.stat()
        absolute_path = os.path.abspath(str(path))
        extension = path.suffix.lower()
        type_bucket = self._type_bucket(extension)
        scan_status = self._scan_status(extension)
        path_metadata = self._path_metadata(path, root)
        display_title = path_metadata.get("display_title") or self._title_from_name(path.stem)
        author = ""
        metadata = dict(path_metadata)
        metadata_source = "file_name"
        if extension == ".epub":
            epub_metadata = self._epub_metadata(path)
            display_title = epub_metadata.get("title") or display_title
            author = epub_metadata.get("author", "")
            metadata.update(epub_metadata)
            if epub_metadata:
                metadata_source = "epub_package"
        metadata["metadata_source"] = metadata_source
        return {
            "item_id": self._item_id(absolute_path),
            "root_label": root["label"],
            "root_path": root["path"],
            "absolute_path": absolute_path,
            "file_name": path.name,
            "extension": extension.lstrip("."),
            "type_bucket": type_bucket,
            "display_title": display_title,
            "author": author,
            "file_size": int(stat.st_size),
            "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            "fingerprint": self._fingerprint(absolute_path, stat.st_size, stat.st_mtime),
            "scan_status": scan_status,
            "first_seen_at": scanned_at,
            "last_seen_at": scanned_at,
            "last_scan_at": scanned_at,
            "metadata": metadata,
        }

    def _upsert_item(self, item: Dict) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO reading_library_items (
                    item_id, root_label, root_path, absolute_path, file_name,
                    extension, type_bucket, display_title, author, file_size,
                    modified_at, fingerprint, scan_status, first_seen_at,
                    last_seen_at, last_scan_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    root_label = excluded.root_label,
                    root_path = excluded.root_path,
                    absolute_path = excluded.absolute_path,
                    file_name = excluded.file_name,
                    extension = excluded.extension,
                    type_bucket = excluded.type_bucket,
                    display_title = excluded.display_title,
                    author = excluded.author,
                    file_size = excluded.file_size,
                    modified_at = excluded.modified_at,
                    fingerprint = excluded.fingerprint,
                    scan_status = excluded.scan_status,
                    last_seen_at = excluded.last_seen_at,
                    last_scan_at = excluded.last_scan_at,
                    metadata_json = excluded.metadata_json
                """
                ,
                (
                    item["item_id"],
                    item["root_label"],
                    item["root_path"],
                    item["absolute_path"],
                    item["file_name"],
                    item["extension"],
                    item["type_bucket"],
                    item["display_title"],
                    item["author"],
                    item["file_size"],
                    item["modified_at"],
                    item["fingerprint"],
                    item["scan_status"],
                    item["first_seen_at"],
                    item["last_seen_at"],
                    item["last_scan_at"],
                    json.dumps(item["metadata"], ensure_ascii=True, separators=(",", ":")),
                ),
            )

    def _mark_missing(self, roots: List[Dict], seen_ids: set, scanned_at: str) -> None:
        root_paths = {os.path.normcase(root["path"]) for root in roots if root["exists"]}
        if not root_paths:
            return
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT item_id, root_path FROM reading_library_items"
            ).fetchall()
            missing_ids = [
                row["item_id"]
                for row in rows
                if os.path.normcase(row["root_path"]) in root_paths
                and row["item_id"] not in seen_ids
            ]
            if missing_ids:
                connection.executemany(
                    """
                    UPDATE reading_library_items
                    SET scan_status = 'missing', last_scan_at = ?
                    WHERE item_id = ?
                    """,
                    [(scanned_at, item_id) for item_id in missing_ids],
                )

    def _record_scan(
        self,
        scan_id: str,
        started_at: str,
        status: str,
        roots: List[Dict],
        found_count: int,
        errors: List[Dict],
        message: str,
    ) -> None:
        finished_at = datetime.now().isoformat(timespec="seconds")
        details = {
            "roots": roots,
            "errors": errors[:50],
            "error_count": len(errors),
        }
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO reading_library_scans (
                    scan_id, started_at, finished_at, status, root_count,
                    found_count, error_count, message, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                ,
                (
                    scan_id,
                    started_at,
                    finished_at,
                    status,
                    len(roots),
                    int(found_count),
                    len(errors),
                    message,
                    json.dumps(details, ensure_ascii=True, separators=(",", ":")),
                ),
            )

    @classmethod
    def _positions_for_item_ids(cls, connection, item_ids: List[str]) -> Dict[str, Dict]:
        if not item_ids:
            return {}
        placeholders = ",".join("?" for _ in item_ids)
        rows = connection.execute(
            f"""
            SELECT *
            FROM reading_library_positions
            WHERE item_id IN ({placeholders})
            """,
            tuple(item_ids),
        ).fetchall()
        return {row["item_id"]: cls._public_position(row) for row in rows}

    @classmethod
    def _position_for_item_id(cls, connection, item_id: str) -> Dict:
        row = connection.execute(
            "SELECT * FROM reading_library_positions WHERE item_id = ?",
            (item_id,),
        ).fetchone()
        return cls._public_position(row) if row else {}

    @staticmethod
    def _public_item(row) -> Dict:
        try:
            metadata = json.loads(row["metadata_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        return {
            "item_id": row["item_id"],
            "root_label": row["root_label"],
            "root_path": row["root_path"],
            "path": row["absolute_path"],
            "file_name": row["file_name"],
            "extension": row["extension"],
            "type_bucket": row["type_bucket"],
            "display_title": row["display_title"],
            "author": row["author"],
            "collection_title": str(metadata.get("collection_title") or ""),
            "section_title": str(metadata.get("section_title") or ""),
            "relative_path": str(metadata.get("relative_path") or ""),
            "lesson_number": str(metadata.get("lesson_number") or ""),
            "file_size": int(row["file_size"] or 0),
            "modified_at": row["modified_at"],
            "fingerprint": row["fingerprint"],
            "scan_status": row["scan_status"],
            "first_seen_at": row["first_seen_at"],
            "last_seen_at": row["last_seen_at"],
            "last_scan_at": row["last_scan_at"],
            "metadata": metadata if isinstance(metadata, dict) else {},
        }

    @staticmethod
    def _public_position(row) -> Dict:
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            details = {}
        return {
            "item_id": row["item_id"],
            "locator_type": row["locator_type"],
            "locator_value": row["locator_value"],
            "percent": float(row["percent"] or 0),
            "section_label": row["section_label"],
            "note": row["note"],
            "last_completed_range": row["last_completed_range"],
            "last_session_id": row["last_session_id"],
            "last_opened_at": row["last_opened_at"],
            "updated_at": row["updated_at"],
            "details": details if isinstance(details, dict) else {},
        }

    @staticmethod
    def _type_bucket(extension: str) -> str:
        if extension == ".pdf":
            return "pdf"
        if extension == ".epub":
            return "epub"
        if extension in CONVERSION_EXTENSIONS:
            return "conversion"
        return "other"

    @staticmethod
    def _scan_status(extension: str) -> str:
        if extension in CONVERSION_EXTENSIONS:
            return "conversion_needed"
        return "ready"

    @staticmethod
    def _title_from_name(stem: str) -> str:
        clean = stem.replace("_", " ").replace("-", " ")
        clean = " ".join(clean.split())
        return clean or stem

    @classmethod
    def _path_metadata(cls, path: Path, root: Dict) -> Dict:
        metadata = {}
        try:
            relative = Path(path).resolve().relative_to(Path(root["path"]).resolve())
        except (OSError, ValueError):
            relative = Path(path.name)
        parts = list(relative.parts)
        metadata["relative_path"] = str(relative)

        folder_labels = cls._folder_labels(parts[:-1])
        if folder_labels:
            metadata["collection_title"] = folder_labels[0]
        if len(folder_labels) > 1:
            metadata["section_title"] = folder_labels[-1]

        display_title = cls._lesson_title_from_name(path.stem)
        collection = metadata.get("collection_title", "")
        section = metadata.get("section_title", "")
        display_title = cls._remove_prefix_phrase(display_title, collection)
        display_title = cls._remove_prefix_phrase(display_title, section)
        metadata["display_title"] = display_title

        lesson_number = cls._lesson_number(display_title)
        if lesson_number:
            metadata["lesson_number"] = lesson_number
        return metadata

    @classmethod
    def _folder_labels(cls, folders: List[str]) -> List[str]:
        labels = []
        seen_adjacent = ""
        for folder in folders:
            label = cls._clean_source_label(folder)
            if not label:
                continue
            key = label.casefold()
            if key == seen_adjacent:
                continue
            labels.append(label)
            seen_adjacent = key
        return labels

    @classmethod
    def _lesson_title_from_name(cls, stem: str) -> str:
        clean = cls._clean_source_label(stem)
        clean = re.sub(r"^(\d+(?:\.\d+)*)\s+\d+(?:\.\d+)?\s+(.+)$", r"\1 \2", clean)
        clean = re.sub(r"^(\d+(?:\.\d+)*)\s+\d+\.\s+(.+)$", r"\1 \2", clean)
        return clean

    @classmethod
    def _clean_source_label(cls, value: str) -> str:
        clean = str(value or "").strip()
        clean = re.sub(r"^\[[^\]]+\]\s*[-_ ]\s*", "", clean)
        clean = re.sub(r"^(?:www\.)?tutsnode\.com\s*[-_ ]\s*", "", clean, flags=re.IGNORECASE)
        clean = cls._title_from_name(clean)
        return clean

    @staticmethod
    def _remove_prefix_phrase(value: str, prefix: str) -> str:
        if not value or not prefix:
            return value
        if not value.casefold().startswith(prefix.casefold()):
            return value
        trimmed = value[len(prefix):].strip(" -_:.")
        return trimmed or value

    @staticmethod
    def _lesson_number(value: str) -> str:
        match = re.match(r"^(\d+(?:\.\d+)*)\b", value or "")
        return match.group(1) if match else ""

    @staticmethod
    def _root_label(path: str) -> str:
        clean = os.path.abspath(path).rstrip("\\/")
        name = os.path.basename(clean)
        return name or clean

    @staticmethod
    def _item_id(absolute_path: str) -> str:
        digest = hashlib.sha256(os.path.normcase(absolute_path).encode("utf-8")).hexdigest()
        return f"reading-{digest[:24]}"

    @staticmethod
    def _fingerprint(absolute_path: str, file_size: int, modified_time: float) -> str:
        raw = f"{os.path.normcase(absolute_path)}|{int(file_size)}|{int(modified_time)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    @staticmethod
    def _scan_id(started_at: str) -> str:
        digest = hashlib.sha256(
            f"{started_at}|{os.getpid()}|{time.time_ns()}".encode("utf-8")
        ).hexdigest()
        return f"scan-{digest[:20]}"

    @staticmethod
    def _epub_metadata(path: Path) -> Dict:
        try:
            with zipfile.ZipFile(path) as archive:
                container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
                rootfile = container.find(".//{*}rootfile")
                if rootfile is None:
                    return {}
                package_path = rootfile.attrib.get("full-path", "")
                if not package_path:
                    return {}
                package = ElementTree.fromstring(archive.read(package_path))
        except (KeyError, OSError, zipfile.BadZipFile, ElementTree.ParseError):
            return {}

        title = ""
        author = ""
        for element in package.findall(".//{*}title"):
            title = "".join(element.itertext()).strip()
            if title:
                break
        for element in package.findall(".//{*}creator"):
            author = "".join(element.itertext()).strip()
            if author:
                break
        return {
            key: value
            for key, value in {"title": title[:300], "author": author[:300]}.items()
            if value
        }

    @staticmethod
    def _clean_text(value, limit: int) -> str:
        return str(value or "").strip()[:limit]

    @staticmethod
    def _clean_percent(value) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 0.0
        if number < 0:
            return 0.0
        if number > 100:
            return 100.0
        return round(number, 2)

    @classmethod
    def _clean_details(cls, details) -> Dict:
        if not isinstance(details, dict):
            return {}
        return {
            cls._clean_text(key, 80): cls._clean_text(value, 1000)
            for key, value in details.items()
            if cls._clean_text(key, 80) and cls._clean_text(value, 1000)
        }
