"""Import read-only external routine progress into Codex Study Hub.

CodeChef uses its public profile and Duolingo uses a public profile payload or
a persistent browser profile. The former Rosetta Stone DOM importer is retired;
the local focused-tab helper records time without reading lesson content. This
script never types credentials or changes Word Game progress.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from daily_operations import DailyOperationsStore  # noqa: E402
from hub_stats import ActivityStore  # noqa: E402
from settings import HUB_ACTIVITY_FILE  # noqa: E402


DEFAULT_PROFILE_URLS = {
    "codechef": "https://www.codechef.com/users/{username}",
    "duolingo": "https://www.duolingo.com/learn",
    "duolingo_api": "https://www.duolingo.com/2017-06-30/users?username={username}",
    "rosetta_stone": "https://totale.rosettastone.com/plan",
    "rosetta_report": "https://totale.rosettastone.com/reports/progress",
}
DEFAULT_STATUS_FILES = {
    "codechef": ROOT / "data" / "codechef_import_status.json",
    "duolingo": ROOT / "data" / "duolingo_import_status.json",
    "rosetta_stone": ROOT / "data" / "rosetta_stone_import_status.json",
}
DEFAULT_PROFILE_DIRS = {
    "duolingo": ROOT / "data" / "duolingo_browser_profile",
    "rosetta_stone": ROOT / "data" / "rosetta_stone_browser_profile",
}
DEFAULT_EVIDENCE_REGEX = {
    "rosetta_stone": r"(?:today.{0,80}(?:complete|completed)|(?:complete|completed).{0,80}today|([1-9][0-9]*)\s+(?:minutes|min).{0,80}(?:today|studied))",
}
BROWSER_PROVIDERS = {"duolingo", "rosetta_stone"}
ROSETTA_LANGUAGE_ALIASES = {
    "chin": "Chinese (Mandarin)",
    "chinese": "Chinese (Mandarin)",
    "chinese mandarin": "Chinese (Mandarin)",
    "jap": "Japanese",
    "japanese": "Japanese",
    "span": "Spanish (Latin America)",
    "spanish": "Spanish (Latin America)",
    "spanish latin america": "Spanish (Latin America)",
    "spanish spain": "Spanish (Spain)",
}
MONTHS = {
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


class ExternalImportError(RuntimeError):
    pass


def parse_args(argv: Optional[list[str]] = None):
    parser = argparse.ArgumentParser(
        description="Import read-only external routine progress into Codex Study Hub."
    )
    parser.add_argument(
        "provider",
        choices=("codechef", "duolingo", "rosetta_stone"),
        help="External routine to inspect.",
    )
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Local date to import, YYYY-MM-DD. Defaults to today.",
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
        default="",
        help="JSON status file written after each run.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Read external progress and print what would be imported without writing the database.",
    )
    parser.add_argument(
        "--codechef-username",
        default=os.environ.get("CODEX_CODECHEF_USERNAME", "example-user"),
        help="CodeChef username for the public profile importer.",
    )
    parser.add_argument(
        "--duolingo-username",
        default=os.environ.get("CODEX_DUOLINGO_USERNAME", ""),
        help=(
            "Duolingo username for the read-only profile importer. "
            "When set, this is tried before browser scraping."
        ),
    )
    parser.add_argument(
        "--url",
        default="",
        help="Provider progress URL. CodeChef defaults to the public profile URL.",
    )
    parser.add_argument(
        "--rosetta-report-url",
        action="append",
        default=[],
        help="Rosetta Stone report URL. Pass once per language report.",
    )
    parser.add_argument(
        "--rosetta-language",
        action="append",
        default=[],
        help=(
            "Rosetta Stone learning language to switch to before reading My Reports. "
            "Pass once per language, e.g. chin, jap, span."
        ),
    )
    parser.add_argument(
        "--profile-dir",
        default="",
        help="Persistent Playwright profile folder for browser-based providers.",
    )
    parser.add_argument(
        "--browser-channel",
        default="chrome",
        help="Playwright browser channel. Use 'chrome' for installed Google Chrome.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser-based providers headless after the first manual setup.",
    )
    parser.add_argument(
        "--setup-login",
        action="store_true",
        help="Open the provider page for manual login/calibration, then exit without importing.",
    )
    parser.add_argument(
        "--wait-login-seconds",
        type=int,
        default=600,
        help="Maximum seconds to keep the setup browser open.",
    )
    parser.add_argument(
        "--evidence-regex",
        default="",
        help="Regex that proves today's progress is visible on the configured page.",
    )
    return parser.parse_args(argv)


def file_hash(path: Path):
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_status(status_file: Path, payload: Dict) -> None:
    status_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = status_file.with_suffix(status_file.suffix + ".tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(status_file)


def provider_status_file(provider: str, explicit: str) -> Path:
    if explicit:
        return Path(explicit)
    return DEFAULT_STATUS_FILES[provider]


def provider_url(args) -> str:
    if args.url:
        return args.url
    if args.provider == "codechef":
        username = str(args.codechef_username or "").strip()
        if not username:
            raise ExternalImportError("CodeChef username is required.")
        return DEFAULT_PROFILE_URLS["codechef"].format(username=username)
    return DEFAULT_PROFILE_URLS[args.provider]


def fetch_text(url: str) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": "CodexStudyHub/1.0 read-only progress importer",
        },
    )
    with urlopen(request, timeout=30) as response:
        encoding = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(encoding, errors="replace")


def fetch_json(url: str):
    try:
        return json.loads(fetch_text(url))
    except json.JSONDecodeError as exc:
        raise ExternalImportError(f"JSON response could not be parsed from {url}.") from exc


def normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def parse_display_date(value: str):
    match = re.search(
        r"\b("
        r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
        r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t|tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
        r")\s+(\d{1,2}),\s+(\d{4})\b",
        str(value or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    month = MONTHS.get(match.group(1).lower())
    if not month:
        return None
    return date(int(match.group(3)), month, int(match.group(2)))


def parse_iso_date(value):
    if not value:
        return None
    text = str(value).strip()
    match = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def parse_duolingo_streak_date(value):
    parsed = parse_iso_date(value)
    if parsed:
        return parsed
    if isinstance(value, (int, float)):
        timestamp = float(value)
        if timestamp > 10_000_000_000:
            timestamp = timestamp / 1000
        try:
            return datetime.fromtimestamp(timestamp).date()
        except (OverflowError, OSError, ValueError):
            return None
    return parse_display_date(str(value or ""))


def normalize_codechef_date(value: str):
    parts = [int(part) for part in str(value or "").split("-")]
    if len(parts) != 3:
        return None
    return date(parts[0], parts[1], parts[2])


def parse_codechef_profile_html(page_html: str, target_date: date) -> Dict:
    title = ""
    title_match = re.search(
        r'<meta\s+property=["\']og:title["\']\s+content=["\']([^"\']+)["\']',
        page_html,
        flags=re.IGNORECASE,
    )
    if title_match:
        title = html.unescape(title_match.group(1)).strip()
    stats_match = re.search(
        r"var\s+userDailySubmissionsStats\s*=\s*(\[[\s\S]*?\]);",
        page_html,
    )
    if not stats_match:
        raise ExternalImportError("CodeChef daily submissions heatmap data was not found.")
    try:
        stats = json.loads(stats_match.group(1))
    except json.JSONDecodeError as exc:
        raise ExternalImportError("CodeChef heatmap data could not be parsed.") from exc

    evidence_count = 0
    for item in stats:
        item_date = normalize_codechef_date(item.get("date"))
        if item_date == target_date:
            evidence_count += int(item.get("value") or 0)
    return {
        "title": title,
        "evidence_count": evidence_count,
        "heatmap_days": len(stats),
    }


def parse_duolingo_progress_text(body_text: str) -> Dict:
    text = normalized_text(body_text)
    streak = None
    streak_match = re.search(
        r"\b([1-9][0-9]{0,4})\s+day\s+streak\b",
        text,
        flags=re.IGNORECASE,
    )
    if streak_match:
        streak = int(streak_match.group(1))
    elif re.search(r"\bStreak Society\b", text, flags=re.IGNORECASE):
        number_match = re.search(r"\b([1-9][0-9]{0,4})\b", text)
        if number_match:
            streak = int(number_match.group(1))

    needs_lesson = bool(
        re.search(r"Do a lesson today to extend your streak", text, flags=re.IGNORECASE)
    )
    has_streak_panel = streak is not None or bool(
        re.search(r"\bStreak Society\b", text, flags=re.IGNORECASE)
    )
    logged_out = bool(
        re.search(
            r"\b(Log in|Sign up|Get started|I already have an account|Continue with Google)\b",
            text,
            flags=re.IGNORECASE,
        )
    ) and not bool(
        re.search(r"\b(LEARN|MATCHES|LEADERBOARDS|QUESTS|SHOP|PROFILE)\b", text)
    )
    complete = has_streak_panel and not needs_lesson
    if complete:
        evidence_text = (
            f"{streak} day streak extended today"
            if streak
            else "streak extended today"
        )
    elif needs_lesson:
        evidence_text = (
            f"{streak} day streak needs a lesson today"
            if streak
            else "streak needs a lesson today"
        )
    else:
        evidence_text = ""
    return {
        "evidence_count": 1 if complete else 0,
        "duolingo_streak": streak,
        "streak_needs_lesson": needs_lesson,
        "duolingo_login_required": logged_out,
        "duolingo_streak_panel_found": has_streak_panel,
        "evidence_text": evidence_text,
    }


def first_duolingo_user(payload) -> Dict:
    if isinstance(payload, dict):
        users = payload.get("users")
        if isinstance(users, list) and users and isinstance(users[0], dict):
            return users[0]
        if any(key in payload for key in ("username", "streakData", "currentStreak", "site_streak")):
            return payload
    return {}


def int_or_none(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number


def find_first_int(mapping: Dict, keys: tuple[str, ...]):
    for key in keys:
        value = mapping.get(key)
        number = int_or_none(value)
        if number is not None:
            return number
    return None


def find_first_streak_date(mapping: Dict, keys: tuple[str, ...]):
    for key in keys:
        parsed = parse_duolingo_streak_date(mapping.get(key))
        if parsed:
            return parsed
    return None


def parse_duolingo_api_payload(payload, target_date: date) -> Dict:
    user = first_duolingo_user(payload)
    if not user:
        raise ExternalImportError("Duolingo user profile was not found in the profile response.")

    streak_data = user.get("streakData") if isinstance(user.get("streakData"), dict) else {}
    current = {}
    if isinstance(streak_data.get("currentStreak"), dict):
        current = streak_data.get("currentStreak")
    elif isinstance(user.get("currentStreak"), dict):
        current = user.get("currentStreak")

    streak = find_first_int(
        current,
        ("length", "streak", "currentStreak", "current_streak", "site_streak"),
    )
    if streak is None:
        streak = find_first_int(
            user,
            ("streak", "currentStreak", "current_streak", "site_streak"),
        )

    end_date = find_first_streak_date(
        current,
        (
            "endDate",
            "end_date",
            "lastExtendedDate",
            "last_extended_date",
            "lastActivityDate",
            "last_activity_date",
            "lastLessonDate",
            "last_lesson_date",
        ),
    )
    if end_date is None:
        end_date = find_first_streak_date(
            streak_data,
            (
                "endDate",
                "end_date",
                "lastExtendedDate",
                "last_extended_date",
                "lastActivityDate",
                "last_activity_date",
                "lastLessonDate",
                "last_lesson_date",
            ),
        )

    streak_extended_today = bool(
        current.get("streakExtendedToday")
        or streak_data.get("streakExtendedToday")
        or user.get("streakExtendedToday")
        or user.get("dailyGoalMetToday")
    )
    complete = end_date == target_date or streak_extended_today
    needs_lesson = end_date == target_date - timedelta(days=1)
    evidence_text = ""
    if complete:
        if streak:
            evidence_text = f"{streak} day streak ended on {target_date.isoformat()}"
        else:
            evidence_text = f"streak ended on {target_date.isoformat()}"
    elif needs_lesson:
        evidence_text = "streak end date is yesterday"

    return {
        "evidence_count": 1 if complete else 0,
        "duolingo_streak": streak,
        "duolingo_streak_end_date": end_date.isoformat() if end_date else "",
        "streak_needs_lesson": needs_lesson,
        "duolingo_login_required": False,
        "duolingo_streak_panel_found": end_date is not None or streak is not None,
        "duolingo_username": str(user.get("username") or "").strip(),
        "evidence_text": evidence_text,
    }


def parse_rosetta_report_text(body_text: str, target_date: date) -> Dict:
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in str(body_text or "").splitlines()
        if re.sub(r"\s+", " ", line).strip()
    ]
    text = "\n".join(lines)
    language = "Rosetta Stone"
    language_match = re.search(r"Progress Report:\s*(.+)", text, flags=re.IGNORECASE)
    if language_match:
        language = language_match.group(1).splitlines()[0].strip()
    evidence_rows = []
    for index, line in enumerate(lines):
        parsed = parse_display_date(line)
        if parsed != target_date:
            continue
        context = " | ".join(lines[max(0, index - 4) : min(len(lines), index + 5)])
        evidence_rows.append(context[:500])
    return {
        "language": language,
        "evidence_count": len(evidence_rows),
        "evidence_rows": evidence_rows,
    }


def normalized_language_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def normalize_rosetta_language(value: str) -> str:
    text = normalized_text(value)
    if not text:
        return ""
    return ROSETTA_LANGUAGE_ALIASES.get(normalized_language_key(text), text)


def rosetta_languages(args) -> list[str]:
    values = []
    values.extend(str(value).strip() for value in (args.rosetta_language or []) if str(value).strip())
    env_values = os.environ.get("CODEX_ROSETTA_LANGUAGES", "")
    values.extend(value.strip() for value in env_values.split(";") if value.strip())
    languages = []
    seen = set()
    for value in values:
        language = normalize_rosetta_language(value)
        key = language.lower()
        if language and key not in seen:
            languages.append(language)
            seen.add(key)
    return languages


def rosetta_body_text(page, timeout=5000) -> str:
    try:
        return page.locator("body").inner_text(timeout=timeout)
    except Exception:
        return ""


def rosetta_logged_in_text(text: str) -> bool:
    return bool(
        re.search(
            r"\b(Home|Explore All Content|Welcome back|Progress Report|Language Settings|My Reports|Switch Languages)\b",
            text,
            flags=re.IGNORECASE,
        )
    )


def rosetta_login_required_text(text: str) -> bool:
    return bool(
        re.search(r"\b(Sign In|Sign in|Log In|Log in|Password|Email Address)\b", text)
    ) and not rosetta_logged_in_text(text)


def rosetta_wait_for_app(page, max_seconds: int = 20, stop_on_login: bool = True) -> str:
    deadline = datetime.now() + timedelta(seconds=max(1, max_seconds))
    latest = ""
    while datetime.now() < deadline:
        page.wait_for_timeout(1000)
        latest = rosetta_body_text(page)
        if rosetta_logged_in_text(latest):
            return latest
        if stop_on_login and rosetta_login_required_text(latest):
            return latest
    return latest or rosetta_body_text(page)


def rosetta_click_locator(locator, timeout=1500) -> bool:
    try:
        if locator.count() == 0:
            return False
        target = locator.first
        if not target.is_visible(timeout=timeout):
            return False
        target.click(timeout=timeout)
        return True
    except Exception:
        return False


def rosetta_click_text(page, label: str, exact=True, timeout=1500) -> bool:
    return rosetta_click_locator(page.get_by_text(label, exact=exact), timeout=timeout)


def rosetta_click_any_text(page, labels: list[str], exact=True, timeout=1500) -> bool:
    for label in labels:
        if rosetta_click_text(page, label, exact=exact, timeout=timeout):
            return True
    return False


def rosetta_open_user_menu(page) -> bool:
    text = rosetta_body_text(page)
    if "Switch Languages" in text and "My Reports" in text:
        return True

    language_labels = [
        "Chinese (Mandarin)",
        "Japanese",
        "Spanish (Latin America)",
        "Spanish (Spain)",
        "English (American)",
        "English (British)",
    ]
    for label in language_labels:
        if rosetta_click_text(page, label, exact=True, timeout=1000):
            page.wait_for_timeout(700)
            text = rosetta_body_text(page)
            if "Switch Languages" in text or "My Reports" in text:
                return True

    selectors = [
        "[aria-label*='profile' i]",
        "[aria-label*='account' i]",
        "[aria-label*='user' i]",
        "button:has-text('My Account')",
        "[role=button]:has-text('My Account')",
    ]
    for selector in selectors:
        try:
            if rosetta_click_locator(page.locator(selector), timeout=1000):
                page.wait_for_timeout(700)
                text = rosetta_body_text(page)
                if "Switch Languages" in text or "My Reports" in text:
                    return True
        except Exception:
            continue

    viewport = page.viewport_size or {"width": 1280, "height": 720}
    for x, y in (
        (viewport["width"] - 180, 75),
        (viewport["width"] - 120, 75),
        (viewport["width"] - 60, 75),
        (viewport["width"] - 180, 120),
        (viewport["width"] - 80, 120),
    ):
        try:
            page.mouse.click(max(1, int(x)), max(1, int(y)))
            page.wait_for_timeout(700)
            text = rosetta_body_text(page)
            if "Switch Languages" in text or "My Reports" in text:
                return True
        except Exception:
            continue
    return False


def rosetta_open_language_settings(page) -> None:
    text = rosetta_body_text(page)
    if "Language Settings" in text and re.search(
        r"\bChinese \(Mandarin\)|\bJapanese\b|\bSpanish \(Latin America\)",
        text,
    ):
        return

    page.goto(DEFAULT_PROFILE_URLS["rosetta_stone"], wait_until="domcontentloaded")
    text = rosetta_wait_for_app(page)
    if rosetta_login_required_text(text):
        raise ExternalImportError("Rosetta Stone needs manual login in the Rosetta browser profile.")

    if rosetta_open_user_menu(page):
        if rosetta_click_any_text(page, ["Switch Languages", "Edit Profile"], exact=True, timeout=2500):
            page.wait_for_timeout(1500)
            text = rosetta_body_text(page)
            if "Language Settings" in text:
                return
            rosetta_click_text(page, "Language Settings", exact=True, timeout=1500)
            page.wait_for_timeout(1000)
            if "Language Settings" in rosetta_body_text(page):
                return

    direct_urls = [
        "https://totale.rosettastone.com/users/edit_language?return_to=%2Fplan",
        "https://totale.rosettastone.com/users/edit_language",
    ]
    for direct_url in direct_urls:
        try:
            page.goto(direct_url, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            text = rosetta_body_text(page)
            if "Language Settings" in text:
                return
        except Exception:
            continue
    raise ExternalImportError("Rosetta Stone language settings could not be opened.")


def rosetta_switch_language(page, language: str) -> None:
    language = normalize_rosetta_language(language)
    if not language:
        raise ExternalImportError("Rosetta Stone language name is required.")
    rosetta_open_language_settings(page)

    if not rosetta_click_text(page, language, exact=True, timeout=3000):
        raise ExternalImportError(f"Rosetta Stone language was not found: {language}")
    page.wait_for_timeout(700)
    rosetta_click_any_text(page, ["Save", "SAVE"], exact=True, timeout=3000)
    page.wait_for_timeout(1800)


def read_rosetta_reports(args, target_date: date) -> list[Dict]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ExternalImportError(
            "Install optional browser importer dependency: "
            "python -m pip install -r requirements_khan.txt"
        ) from exc

    profile_dir = Path(args.profile_dir or DEFAULT_PROFILE_DIRS[args.provider])
    profile_dir.mkdir(parents=True, exist_ok=True)
    languages = rosetta_languages(args)
    reports = []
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
            page.goto(DEFAULT_PROFILE_URLS["rosetta_stone"], wait_until="domcontentloaded")
            if args.setup_login:
                text = rosetta_wait_for_app(
                    page,
                    max(1, int(args.wait_login_seconds)),
                    stop_on_login=False,
                )
                if rosetta_login_required_text(text):
                    raise ExternalImportError(
                        "Rosetta Stone setup is still on the login page; finish login before the setup timeout."
                    )
                return []

            text = rosetta_wait_for_app(page)
            if rosetta_login_required_text(text):
                raise ExternalImportError("Rosetta Stone needs manual login in the Rosetta browser profile.")

            if languages:
                for language in languages:
                    rosetta_switch_language(page, language)
                    page.goto(DEFAULT_PROFILE_URLS["rosetta_report"], wait_until="domcontentloaded")
                    page.wait_for_timeout(2500)
                    body_text = rosetta_body_text(page)
                    parsed = parse_rosetta_report_text(body_text, target_date)
                    parsed["requested_language"] = language
                    parsed["source_url"] = DEFAULT_PROFILE_URLS["rosetta_report"]
                    reports.append(parsed)
                return reports

            for url in rosetta_report_urls(args):
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_timeout(2500)
                parsed = parse_rosetta_report_text(rosetta_body_text(page), target_date)
                parsed["source_url"] = url
                reports.append(parsed)
            return reports
        finally:
            context.close()


def run_codechef_import(args, status: Dict) -> Dict:
    target_date = date.fromisoformat(args.date)
    url = provider_url(args)
    parsed = parse_codechef_profile_html(fetch_text(url), target_date)
    evidence_count = int(parsed["evidence_count"])
    status.update(
        source_url=url,
        evidence_count=evidence_count,
        heatmap_days=int(parsed["heatmap_days"]),
        profile_title=parsed.get("title", ""),
    )
    if evidence_count <= 0:
        status.update(ok=True, message="No CodeChef submissions found for target date.")
        return status
    note = (
        f"Imported from CodeChef public profile: {evidence_count} "
        f"submission{'s' if evidence_count != 1 else ''} on {target_date.isoformat()}."
    )
    details = {
        "provider": "codechef",
        "source_url": url,
        "codechef_username": str(args.codechef_username or "").strip(),
        "codechef_submissions_today": evidence_count,
        "codechef_profile_title": parsed.get("title", ""),
    }
    if args.dry_run:
        status.update(
            ok=True,
            message="Dry run complete.",
            would_import={"routine_key": "codechef", "note": note, "details": details},
        )
        return status
    store = DailyOperationsStore(ActivityStore(args.activity_db))
    result = store.import_external_activity(
        "codechef",
        target_date,
        note,
        quantity=1,
        details=details,
        import_source="codechef_stats_import",
    )
    status.update(
        ok=True,
        imported_count=int(result.get("imported_count", 0)),
        skipped_count=int(result.get("skipped_count", 0)),
        message=(
            "CodeChef activity import complete."
            if result.get("imported_count")
            else "CodeChef activity was already logged for target date."
        ),
    )
    return status


def read_browser_text(args, url: str) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ExternalImportError(
            "Install optional browser importer dependency: "
            "python -m pip install -r requirements_khan.txt"
        ) from exc

    profile_dir = Path(args.profile_dir or DEFAULT_PROFILE_DIRS[args.provider])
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
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            if args.setup_login:
                page.wait_for_timeout(max(1, int(args.wait_login_seconds)) * 1000)
                return ""
            return page.locator("body").inner_text(timeout=5000)
        finally:
            context.close()


def read_duolingo_streak_text(args, url: str) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ExternalImportError(
            "Install optional browser importer dependency: "
            "python -m pip install -r requirements_khan.txt"
        ) from exc

    profile_dir = Path(args.profile_dir or DEFAULT_PROFILE_DIRS[args.provider])
    profile_dir.mkdir(parents=True, exist_ok=True)
    captures = []

    def is_streak_text(text: str) -> bool:
        return bool(re.search(r"\bday streak\b|Do a lesson today", text, flags=re.IGNORECASE))

    def is_app_text(text: str) -> bool:
        return bool(
            re.search(
                r"\b(LEARN|MATCHES|LEADERBOARDS|QUESTS|SHOP|PROFILE)\b",
                text,
            )
            or is_streak_text(text)
        )

    def is_login_text(text: str) -> bool:
        parsed = parse_duolingo_progress_text(text)
        return bool(parsed.get("duolingo_login_required"))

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
            page.goto(url, wait_until="domcontentloaded")

            def capture() -> str:
                try:
                    text = page.locator("body").inner_text(timeout=5000)
                except Exception:
                    text = ""
                if text:
                    captures.append(text)
                return text

            def wait_for_ready(max_seconds: int) -> str:
                deadline = datetime.now() + timedelta(seconds=max(1, max_seconds))
                latest = ""
                while datetime.now() < deadline:
                    page.wait_for_timeout(1000)
                    latest = capture()
                    if is_app_text(latest) or is_login_text(latest):
                        return latest
                return latest or capture()

            if args.setup_login:
                latest = wait_for_ready(max(1, int(args.wait_login_seconds)))
                if not is_app_text(latest):
                    if is_login_text(latest):
                        raise ExternalImportError(
                            "Duolingo setup is still on the login/start page; finish login before the setup timeout."
                        )
                    raise ExternalImportError(
                        "Duolingo setup did not reach the logged-in Learn page before the timeout."
                    )
                return latest

            first_text = wait_for_ready(15)
            if is_login_text(first_text):
                return "\n".join(captures)
            selectors = [
                "[data-test*='streak']",
                "[aria-label*='streak' i]",
                "button:has-text('Streak')",
                "[role=button]:has-text('Streak')",
            ]
            for selector in selectors:
                try:
                    locator = page.locator(selector).first
                    if locator.count() == 0:
                        continue
                    locator.hover(timeout=1000)
                    page.wait_for_timeout(300)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                    locator.click(timeout=1000)
                    page.wait_for_timeout(500)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                except Exception:
                    continue

            candidates = page.locator("button, [role=button], a, div").filter(
                has_text=re.compile(r"^\s*[1-9][0-9]{0,4}\s*$")
            )
            for index in range(min(candidates.count(), 12)):
                try:
                    candidate = candidates.nth(index)
                    candidate.hover(timeout=1000)
                    page.wait_for_timeout(300)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                    candidate.click(timeout=1000)
                    page.wait_for_timeout(500)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                except Exception:
                    continue

            viewport = page.viewport_size or {"width": 1280, "height": 720}
            top_y = min(140, max(80, int(viewport["height"] * 0.12)))
            for x_fraction in (0.58, 0.62, 0.66, 0.70, 0.74):
                try:
                    x = int(viewport["width"] * x_fraction)
                    page.mouse.move(x, top_y)
                    page.wait_for_timeout(350)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                    page.mouse.click(x, top_y)
                    page.wait_for_timeout(650)
                    text = capture()
                    if is_streak_text(text):
                        return "\n".join(captures)
                except Exception:
                    continue
            return "\n".join(captures)
        finally:
            context.close()


def run_duolingo_import(args, status: Dict) -> Dict:
    target_date = date.fromisoformat(args.date)
    url = provider_url(args)
    if args.setup_login:
        read_duolingo_streak_text(args, url)
        status.update(ok=True, source_url=url, message="Duolingo browser profile is ready.")
        return status

    parsed = None
    username = str(args.duolingo_username or "").strip()
    if username:
        api_url = DEFAULT_PROFILE_URLS["duolingo_api"].format(username=quote(username))
        try:
            api_parsed = parse_duolingo_api_payload(fetch_json(api_url), target_date)
            api_parsed["source_url"] = api_url
            api_parsed["duolingo_source"] = "profile_api"
            if api_parsed.get("duolingo_streak_end_date") or api_parsed.get("evidence_count"):
                parsed = api_parsed
        except Exception as exc:
            status["duolingo_api_error"] = str(exc)

    if parsed is None:
        parsed = parse_duolingo_progress_text(read_duolingo_streak_text(args, url))
        parsed["source_url"] = url
        parsed["duolingo_source"] = "browser"

    evidence_count = int(parsed.get("evidence_count", 0))
    status.update(
        source_url=parsed.get("source_url") or url,
        evidence_count=evidence_count,
        duolingo_streak=parsed.get("duolingo_streak"),
        duolingo_streak_end_date=parsed.get("duolingo_streak_end_date", ""),
        duolingo_source=parsed.get("duolingo_source", ""),
        duolingo_login_required=parsed.get("duolingo_login_required", False),
        duolingo_streak_panel_found=parsed.get("duolingo_streak_panel_found", False),
        streak_needs_lesson=parsed.get("streak_needs_lesson", False),
    )
    if evidence_count <= 0:
        if parsed.get("duolingo_login_required"):
            status.update(
                ok=True,
                message=(
                    "Duolingo browser profile is not logged in. "
                    "Rerun setup-login or use --duolingo-username if the profile endpoint is available."
                ),
            )
        elif not parsed.get("duolingo_streak_panel_found"):
            status.update(
                ok=True,
                message="Duolingo loaded, but no streak panel or streak end date was found.",
            )
        else:
            status.update(ok=True, message="No Duolingo streak extension found for target date.")
        return status
    evidence_text = parsed.get("evidence_text") or "streak extended today"
    note = f"Imported from Duolingo visible progress: {evidence_text}."
    details = {
        "provider": "duolingo",
        "source_url": parsed.get("source_url") or url,
        "duolingo_source": parsed.get("duolingo_source", ""),
        "evidence_text": evidence_text,
        "duolingo_streak": parsed.get("duolingo_streak") or "",
        "duolingo_streak_end_date": parsed.get("duolingo_streak_end_date", ""),
        "streak_needs_lesson": parsed.get("streak_needs_lesson", False),
    }
    if args.dry_run:
        status.update(
            ok=True,
            message="Dry run complete.",
            would_import={"routine_key": "duolingo", "note": note, "details": details},
        )
        return status
    store = DailyOperationsStore(ActivityStore(args.activity_db))
    result = store.import_external_activity(
        "duolingo",
        target_date,
        note,
        quantity=1,
        details=details,
        import_source="duolingo_visible_progress_import",
    )
    status.update(
        ok=True,
        imported_count=int(result.get("imported_count", 0)),
        skipped_count=int(result.get("skipped_count", 0)),
        message=(
            "Duolingo activity import complete."
            if result.get("imported_count")
            else "Duolingo activity was already logged for target date."
        ),
    )
    return status


def rosetta_report_urls(args) -> list[str]:
    urls = []
    urls.extend(str(url).strip() for url in (args.rosetta_report_url or []) if str(url).strip())
    env_urls = os.environ.get("CODEX_ROSETTA_REPORT_URLS", "")
    urls.extend(url.strip() for url in env_urls.split(";") if url.strip())
    if args.url:
        urls.append(str(args.url).strip())
    if not urls:
        urls.append(DEFAULT_PROFILE_URLS["rosetta_report"])
    return urls


def rosetta_report_matches_requested(report: Dict) -> bool:
    requested = report.get("requested_language", "")
    if not requested:
        return True
    actual = report.get("language", "")
    return normalized_language_key(requested) == normalized_language_key(actual)


def run_rosetta_import(args, status: Dict) -> Dict:
    target_date = date.fromisoformat(args.date)
    if args.setup_login:
        read_rosetta_reports(args, target_date)
        status.update(
            ok=True,
            source_url=DEFAULT_PROFILE_URLS["rosetta_stone"],
            message="Rosetta Stone browser profile is ready.",
        )
        return status

    reports = read_rosetta_reports(args, target_date)

    active_reports = [
        report
        for report in reports
        if int(report.get("evidence_count", 0)) > 0 and rosetta_report_matches_requested(report)
    ]
    evidence_count = len(active_reports)
    source_urls = [report.get("source_url", "") for report in reports if report.get("source_url")]
    status.update(
        source_url=(source_urls[0] if source_urls else DEFAULT_PROFILE_URLS["rosetta_report"]),
        source_urls=source_urls,
        evidence_count=evidence_count,
        rosetta_reports=[
            {
                "requested_language": report.get("requested_language", ""),
                "language": report.get("language", "Rosetta Stone"),
                "evidence_count": report.get("evidence_count", 0),
                "language_matched": rosetta_report_matches_requested(report),
                "source_url": report.get("source_url", ""),
            }
            for report in reports
        ],
    )
    if evidence_count <= 0:
        status.update(ok=True, message="No Rosetta Stone report activity found for target date.")
        return status

    languages = [report.get("language", "Rosetta Stone") for report in active_reports]
    note = (
        f"Imported from Rosetta Stone reports: {evidence_count} language "
        f"signal{'s' if evidence_count != 1 else ''} on {target_date.isoformat()}: "
        f"{', '.join(languages)}."
    )
    details = {
        "provider": "rosetta_stone",
        "source_urls": " | ".join(source_urls),
        "rosetta_languages": ", ".join(languages),
        "rosetta_report_count": evidence_count,
    }
    if args.dry_run:
        status.update(
            ok=True,
            message="Dry run complete.",
            would_import={"routine_key": "rosetta_stone", "note": note, "details": details},
        )
        return status
    store = DailyOperationsStore(ActivityStore(args.activity_db))
    result = store.import_external_activity(
        "rosetta_stone",
        target_date,
        note,
        quantity=evidence_count,
        details=details,
        import_source="rosetta_stone_reports_import",
    )
    status.update(
        ok=True,
        imported_count=int(result.get("imported_count", 0)),
        skipped_count=int(result.get("skipped_count", 0)),
        message=(
            "Rosetta Stone activity import complete."
            if result.get("imported_count")
            else "Rosetta Stone activity was already logged for target date."
        ),
    )
    return status


def browser_evidence_count(match: re.Match) -> int:
    for group in match.groups():
        if group and str(group).isdigit():
            return max(1, int(group))
    return 1


def run_browser_import(args, status: Dict) -> Dict:
    target_date = date.fromisoformat(args.date)
    url = provider_url(args)
    regex = args.evidence_regex or DEFAULT_EVIDENCE_REGEX.get(args.provider, "")
    if not regex:
        raise ExternalImportError("Browser provider needs --evidence-regex.")
    if args.setup_login:
        read_browser_text(args, url)
        status.update(ok=True, source_url=url, message=f"{args.provider} browser profile is ready.")
        return status
    body_text = read_browser_text(args, url)

    match = re.search(regex, body_text, flags=re.IGNORECASE | re.MULTILINE)
    if not match:
        status.update(
            ok=True,
            source_url=url,
            evidence_count=0,
            message=f"No {args.provider} completion evidence matched the configured page.",
        )
        return status

    evidence_count = browser_evidence_count(match)
    evidence_text = re.sub(r"\s+", " ", match.group(0)).strip()[:200]
    status.update(source_url=url, evidence_count=evidence_count)
    note = (
        f"Imported from {args.provider.replace('_', ' ').title()} visible progress: "
        f"{evidence_text}."
    )
    details = {
        "provider": args.provider,
        "source_url": url,
        "evidence_text": evidence_text,
        "evidence_regex": regex[:500],
    }
    if args.dry_run:
        status.update(
            ok=True,
            message="Dry run complete.",
            would_import={"routine_key": args.provider, "note": note, "details": details},
        )
        return status
    store = DailyOperationsStore(ActivityStore(args.activity_db))
    result = store.import_external_activity(
        args.provider,
        target_date,
        note,
        quantity=1,
        details=details,
        import_source=f"{args.provider}_visible_progress_import",
    )
    status.update(
        ok=True,
        imported_count=int(result.get("imported_count", 0)),
        skipped_count=int(result.get("skipped_count", 0)),
        message=(
            f"{args.provider.replace('_', ' ').title()} activity import complete."
            if result.get("imported_count")
            else f"{args.provider.replace('_', ' ').title()} activity was already logged for target date."
        ),
    )
    return status


def run_import(args) -> Dict:
    target_date = date.fromisoformat(args.date)
    progress_path = Path(args.progress_file)
    progress_hash_before = file_hash(progress_path)
    status = {
        "ok": False,
        "provider": args.provider,
        "target_date": target_date.isoformat(),
        "ran_at": datetime.now().isoformat(timespec="seconds"),
        "dry_run": bool(args.dry_run),
        "imported_count": 0,
        "skipped_count": 0,
        "message": "",
    }
    try:
        if args.provider == "codechef":
            return run_codechef_import(args, status)
        if args.provider == "duolingo":
            return run_duolingo_import(args, status)
        if args.provider == "rosetta_stone":
            raise ExternalImportError(
                "Rosetta Stone page scraping is retired. Load the local helper from "
                "browser_extensions/rosetta_focus and keep Codex Study Hub running."
            )
        if args.provider in BROWSER_PROVIDERS:
            return run_browser_import(args, status)
        raise ExternalImportError(f"Unsupported provider: {args.provider}")
    except Exception as exc:
        status.update(ok=False, message=str(exc), error_type=exc.__class__.__name__)
        return status
    finally:
        progress_hash_after = file_hash(progress_path)
        status["progress_hash_before"] = progress_hash_before
        status["progress_hash_after"] = progress_hash_after
        status["progress_unchanged"] = progress_hash_before == progress_hash_after


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    status = run_import(args)
    write_status(provider_status_file(args.provider, args.status_file), status)
    print(json.dumps(status, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if status.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
