"""Import Khan Academy Progress activity into Codex Study Hub.

This script is intentionally deterministic: it reads Khan's visible Progress
table, normalizes date/minute/course/activity rows, and hands those rows to the
existing DailyOperationsStore importer. It never stores or types Khan
credentials.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from daily_operations import DailyOperationsStore  # noqa: E402
from hub_stats import ActivityStore  # noqa: E402
from settings import HUB_ACTIVITY_FILE  # noqa: E402


PROGRESS_URL = "https://www.khanacademy.org/profile/me/progress"
DEFAULT_PROFILE_DIR = ROOT / "data" / "khan_browser_profile"
DEFAULT_STATUS_FILE = ROOT / "data" / "khan_import_status.json"
DEFAULT_MAX_PAGES = 10


class KhanImportError(RuntimeError):
    pass


def parse_args(argv: Optional[List[str]] = None):
    parser = argparse.ArgumentParser(
        description="Import Khan Academy Progress rows into Codex Study Hub."
    )
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Local date to import, YYYY-MM-DD. Defaults to today.",
    )
    parser.add_argument(
        "--profile-dir",
        default=str(DEFAULT_PROFILE_DIR),
        help="Persistent browser profile folder used only for Khan import.",
    )
    parser.add_argument(
        "--activity-db",
        default=os.environ.get("CODEX_ACTIVITY_DB", HUB_ACTIVITY_FILE),
        help="Study Hub activity database path.",
    )
    parser.add_argument(
        "--progress-file",
        default=os.environ.get("CODEX_PROGRESS_FILE", "data/progress.json"),
        help="Vocabulary progress file to verify unchanged when it exists.",
    )
    parser.add_argument(
        "--status-file",
        default=os.environ.get("CODEX_KHAN_IMPORT_STATUS_FILE", str(DEFAULT_STATUS_FILE)),
        help="JSON status file written after each run.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help="Maximum Khan Progress pages to scan.",
    )
    parser.add_argument(
        "--browser-channel",
        default="chrome",
        help="Playwright browser channel. Use 'chrome' for installed Google Chrome.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser headless. Headed mode is more reliable for first setup.",
    )
    parser.add_argument(
        "--setup-login",
        action="store_true",
        help="Open Khan Progress and wait for manual login, then exit without importing.",
    )
    parser.add_argument(
        "--wait-login-seconds",
        type=int,
        default=600,
        help="Maximum seconds to wait in setup-login mode.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Read Khan rows and print what would be imported without writing the database.",
    )
    return parser.parse_args(argv)


def file_hash(path: Path):
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_khan_date(value: str):
    value = " ".join(str(value or "").split())
    for fmt in ("%b %d, %Y at %I:%M %p", "%B %d, %Y at %I:%M %p"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def clean_number(value):
    try:
        number = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def useful_fact(value):
    text = str(value or "").strip()
    return text and text not in {"-", "\u2013", "\u2014"}


def normalize_dom_rows(dom_rows: Iterable[Dict]) -> List[Dict]:
    normalized = []
    for row in dom_rows:
        cells = row.get("cells") or []
        activity = str(row.get("activity") or "").strip()
        course = str(row.get("course") or "").strip()
        if (not activity or not course) and cells:
            parts = [
                part.strip()
                for part in str(cells[0]).splitlines()
                if part.strip()
            ]
            if parts:
                activity = activity or " ".join(parts[:-1]).strip()
                course = course or parts[-1]
        row_date = parse_khan_date(row.get("date") or (cells[1] if len(cells) > 1 else ""))
        minutes = clean_number(row.get("minutes") or (cells[5] if len(cells) > 5 else ""))
        if not row_date or minutes is None:
            continue
        normalized.append(
            {
                "local_date": row_date.isoformat(),
                "minutes": minutes,
                "course": course or "Khan Academy",
                "activity": activity or "Khan Academy activity",
                "level": str(row.get("level") or (cells[2] if len(cells) > 2 else "")).strip(),
                "change": str(row.get("change") or (cells[3] if len(cells) > 3 else "")).strip(),
                "correct_total": str(
                    row.get("correctTotal") or (cells[4] if len(cells) > 4 else "")
                ).strip(),
            }
        )
    return normalized


def import_text_for_date(rows: Iterable[Dict], target_date: date) -> str:
    lines = []
    for row in rows:
        if row["local_date"] != target_date.isoformat():
            continue
        minutes = float(row["minutes"])
        if minutes <= 0:
            continue
        note = row["activity"]
        facts = [
            value
            for value in (row.get("level"), row.get("correct_total"))
            if useful_fact(value)
        ]
        if facts:
            note = f"{note} ({', '.join(facts)})"
        lines.append(f"{row['local_date']} | {clean_number(minutes)} min | {row['course']} | {note}")
    return "\n".join(lines)


def write_status(status_file: Path, payload: Dict) -> None:
    status_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = status_file.with_suffix(status_file.suffix + ".tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(status_file)


def row_dates(rows: Iterable[Dict]):
    dates = []
    for row in rows:
        parsed = parse_khan_date(row.get("date", ""))
        if parsed:
            dates.append(parsed)
    return dates


def browser_rows(page):
    return page.evaluate(
        """
        () => Array.from(document.querySelectorAll('table tbody tr')).map(row => {
          const cells = Array.from(row.cells).map(cell => cell.innerText.trim());
          const parts = (cells[0] || '').split(/\\n+/).map(part => part.trim()).filter(Boolean);
          return {
            cells,
            activity: parts.slice(0, -1).join(' '),
            course: parts[parts.length - 1] || '',
            date: cells[1] || '',
            level: cells[2] || '',
            change: cells[3] || '',
            correctTotal: cells[4] || '',
            minutes: cells[5] || '',
          };
        })
        """
    )


def ensure_progress_page(page, setup_login=False, wait_login_seconds=600):
    page.goto(PROGRESS_URL, wait_until="domcontentloaded")
    if setup_login:
        page.wait_for_selector("table tbody tr", timeout=wait_login_seconds * 1000)
        return
    try:
        page.wait_for_selector("table tbody tr", timeout=20000)
    except Exception as exc:
        text = page.locator("body").inner_text(timeout=3000)
        if "Log in" in text or "Sign up" in text or "Continue with Google" in text:
            raise KhanImportError("Khan Academy needs manual login in the Khan browser profile.") from exc
        raise KhanImportError("Khan Progress table was not found.") from exc


def scan_khan_rows(page, target_date: date, max_pages: int):
    all_rows = []
    pages_scanned = 0
    for _page_index in range(max(1, max_pages)):
        dom_rows = browser_rows(page)
        pages_scanned += 1
        all_rows.extend(dom_rows)
        dates = row_dates(dom_rows)
        if dates and max(dates) < target_date:
            break
        if dates and min(dates) < target_date:
            break
        next_button = page.get_by_role("link", name="Next")
        if next_button.count() == 0:
            next_button = page.get_by_role("button", name="Next")
        try:
            if not next_button.is_enabled(timeout=1000):
                break
            first_date = dom_rows[0]["date"] if dom_rows else ""
            next_button.click(timeout=5000)
            page.wait_for_timeout(900)
            for _attempt in range(8):
                new_rows = browser_rows(page)
                if not new_rows or new_rows[0].get("date") != first_date:
                    break
                page.wait_for_timeout(250)
        except Exception:
            break
    return all_rows, pages_scanned


def run_import(args) -> Dict:
    target_date = date.fromisoformat(args.date)
    progress_path = Path(args.progress_file)
    progress_hash_before = file_hash(progress_path)
    status = {
        "ok": False,
        "target_date": target_date.isoformat(),
        "ran_at": datetime.now().isoformat(timespec="seconds"),
        "dry_run": bool(args.dry_run),
        "pages_scanned": 0,
        "imported_count": 0,
        "skipped_count": 0,
        "total_minutes": 0,
        "message": "",
    }

    try:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise KhanImportError(
                "Install optional Khan importer dependency: "
                "python -m pip install -r requirements_khan.txt"
            ) from exc

        profile_dir = Path(args.profile_dir)
        profile_dir.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as playwright:
            launch_options = {"headless": bool(args.headless)}
            if args.browser_channel:
                launch_options["channel"] = args.browser_channel
            context = playwright.chromium.launch_persistent_context(
                str(profile_dir),
                **launch_options,
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                ensure_progress_page(
                    page,
                    setup_login=bool(args.setup_login),
                    wait_login_seconds=int(args.wait_login_seconds),
                )
                if args.setup_login:
                    status.update(ok=True, message="Khan login profile is ready.")
                    return status
                dom_rows, pages_scanned = scan_khan_rows(page, target_date, args.max_pages)
            finally:
                context.close()

        normalized = normalize_dom_rows(dom_rows)
        import_text = import_text_for_date(normalized, target_date)
        status["pages_scanned"] = pages_scanned
        status["total_minutes"] = sum(
            float(row["minutes"])
            for row in normalized
            if row["local_date"] == target_date.isoformat() and float(row["minutes"]) > 0
        )
        if not import_text:
            status.update(ok=True, message="No nonzero Khan minutes found for target date.")
            return status
        if args.dry_run:
            status.update(ok=True, message="Dry run complete.", import_text=import_text)
            return status

        store = DailyOperationsStore(ActivityStore(args.activity_db))
        result = store.import_khan_activity_text(import_text, target_date=target_date)
        status.update(
            ok=True,
            imported_count=int(result.get("imported_count", 0)),
            skipped_count=int(result.get("skipped_count", 0)),
            message="Khan activity import complete.",
        )
        return status
    except Exception as exc:
        status.update(ok=False, message=str(exc), error_type=exc.__class__.__name__)
        return status
    finally:
        progress_hash_after = file_hash(progress_path)
        status["progress_hash_before"] = progress_hash_before
        status["progress_hash_after"] = progress_hash_after
        status["progress_unchanged"] = progress_hash_before == progress_hash_after


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    status = run_import(args)
    write_status(Path(args.status_file), status)
    print(json.dumps(status, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if status.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
