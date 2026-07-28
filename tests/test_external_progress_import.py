import importlib.util
import unittest
from datetime import date
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "import_external_progress.py"
SPEC = importlib.util.spec_from_file_location("external_progress_import", SCRIPT_PATH)
external_progress_import = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(external_progress_import)


class ExternalProgressImportTests(unittest.TestCase):
    def test_parses_codechef_public_profile_heatmap(self):
        page = """
<meta property="og:title" content="example-user | CodeChef User Profile for Example User | CodeChef" />
<script>
var userDailySubmissionsStats = [
  {"date":"2026-6-23","value":6},
  {"date":"2026-6-24","value":1},
  {"date":"2026-7-1","value":0}
];
</script>
"""
        parsed = external_progress_import.parse_codechef_profile_html(
            page,
            date(2026, 6, 24),
        )
        self.assertEqual(parsed["evidence_count"], 1)
        self.assertEqual(parsed["heatmap_days"], 3)
        self.assertIn("Example User", parsed["title"])

    def test_parses_zero_codechef_activity_for_target_date(self):
        page = """
<script>
var userDailySubmissionsStats = [{"date":"2026-7-1","value":0}];
</script>
"""
        parsed = external_progress_import.parse_codechef_profile_html(
            page,
            date(2026, 7, 1),
        )
        self.assertEqual(parsed["evidence_count"], 0)

    def test_parses_duolingo_streak_panel_before_lesson(self):
        text = """
Streak Society
570 day streak
Do a lesson today to extend your streak!
"""
        parsed = external_progress_import.parse_duolingo_progress_text(text)
        self.assertEqual(parsed["evidence_count"], 0)
        self.assertEqual(parsed["duolingo_streak"], 570)
        self.assertTrue(parsed["streak_needs_lesson"])

    def test_parses_duolingo_streak_panel_after_lesson(self):
        text = """
Streak Society
571 day streak
You earned more XP yesterday than your average!
"""
        parsed = external_progress_import.parse_duolingo_progress_text(text)
        self.assertEqual(parsed["evidence_count"], 1)
        self.assertEqual(parsed["duolingo_streak"], 571)
        self.assertFalse(parsed["streak_needs_lesson"])
        self.assertIn("571 day streak", parsed["evidence_text"])

    def test_parses_duolingo_logged_out_page(self):
        text = """
The free, fun, and effective way to learn a language!
Get started
I already have an account
Continue with Google
"""
        parsed = external_progress_import.parse_duolingo_progress_text(text)
        self.assertEqual(parsed["evidence_count"], 0)
        self.assertTrue(parsed["duolingo_login_required"])
        self.assertFalse(parsed["duolingo_streak_panel_found"])

    def test_parses_duolingo_profile_api_current_streak(self):
        payload = {
            "users": [
                {
                    "username": "harry",
                    "streakData": {
                        "currentStreak": {
                            "length": 571,
                            "endDate": "2026-07-02",
                        }
                    },
                }
            ]
        }
        parsed = external_progress_import.parse_duolingo_api_payload(
            payload,
            date(2026, 7, 2),
        )
        self.assertEqual(parsed["evidence_count"], 1)
        self.assertEqual(parsed["duolingo_streak"], 571)
        self.assertEqual(parsed["duolingo_streak_end_date"], "2026-07-02")

    def test_parses_duolingo_profile_api_yesterday_as_needs_lesson(self):
        payload = {
            "users": [
                {
                    "username": "harry",
                    "streakData": {
                        "currentStreak": {
                            "length": 570,
                            "endDate": "2026-07-01",
                        }
                    },
                }
            ]
        }
        parsed = external_progress_import.parse_duolingo_api_payload(
            payload,
            date(2026, 7, 2),
        )
        self.assertEqual(parsed["evidence_count"], 0)
        self.assertTrue(parsed["streak_needs_lesson"])

    def test_parses_rosetta_report_dates_by_language(self):
        report = """
Progress Report: Chinese (Mandarin)
Level 1 Summary
STATUS
In Progress
LAST ATTEMPT
Jun 24, 2026
TIME SPENT
42m
Vocabulary
Completed
Jun 24, 2026
7m
"""
        parsed = external_progress_import.parse_rosetta_report_text(
            report,
            date(2026, 6, 24),
        )
        self.assertEqual(parsed["language"], "Chinese (Mandarin)")
        self.assertEqual(parsed["evidence_count"], 2)
        self.assertIn("42m", parsed["evidence_rows"][0])

    def test_normalizes_rosetta_language_aliases(self):
        self.assertEqual(
            external_progress_import.normalize_rosetta_language("chin"),
            "Chinese (Mandarin)",
        )
        self.assertEqual(
            external_progress_import.normalize_rosetta_language("jap"),
            "Japanese",
        )
        self.assertEqual(
            external_progress_import.normalize_rosetta_language("span"),
            "Spanish (Latin America)",
        )

    def test_rosetta_requested_language_must_match_report(self):
        self.assertTrue(
            external_progress_import.rosetta_report_matches_requested(
                {
                    "requested_language": "Japanese",
                    "language": "Japanese",
                    "evidence_count": 1,
                }
            )
        )
        self.assertFalse(
            external_progress_import.rosetta_report_matches_requested(
                {
                    "requested_language": "Japanese",
                    "language": "Spanish (Latin America)",
                    "evidence_count": 1,
                }
            )
        )

    def test_rosetta_page_scraper_is_retired(self):
        args = external_progress_import.parse_args(["rosetta_stone", "--dry-run"])
        status = external_progress_import.run_import(args)
        self.assertFalse(status["ok"])
        self.assertIn("page scraping is retired", status["message"])
        self.assertTrue(status["progress_unchanged"])


if __name__ == "__main__":
    unittest.main()
