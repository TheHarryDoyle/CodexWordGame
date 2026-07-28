import base64
import hashlib
import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from daily_operations import DailyOperationsStore
from hub_stats import ActivityStore
from reading_notes import (
    DEFAULT_SPANISH_LM_CONTEXT_TOKENS,
    SPANISH_EVIDENCE_MAX_TOKENS,
    SPANISH_FINAL_MAX_TOKENS,
    SPANISH_REASONING_EFFORT,
    SPANISH_STUDY_AID_RESPONSE_FORMAT,
    SPANISH_TEMPERATURE,
    SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION,
    ReadingNoteError,
    ReadingNoteProcessor,
)


def valid_spanish_review(detail="The learner connected one useful Spanish contrast."):
    return f"""## What I Was Trying to Say

{detail}

## Main Distinction

The audited ledger keeps the central contrast concise.

## What I Produced vs. What the Coach Supplied

Learner and coach language remain separately labeled.

## Corrections Worth Remembering

No transcript-supported correction was identified.

## Words I Stopped On

Only transcript-supported words appear here.

## Glue Words and Sentence Frames

One useful sentence frame appears here.

## Memory Connections

Use a spelling or situation link without inventing etymology.

## Current Learning Status

This contrast still needs practice.

## Next Conversation

1. Reuse the central contrast once.
2. Use one glue word in context.
3. Ask for English repair when needed."""


def valid_spanish_study_aid_data(
    learner_id="L1",
    coach_id=None,
    main_id=None,
    distinction="Estar describes a current state; ser identifies or characterizes.",
):
    main_id = main_id or learner_id
    return {
        "intended_meaning": "The learner wanted to describe how they felt.",
        "natural_spanish": "Estoy cansado.",
        "english": "I am tired.",
        "main_distinction": distinction,
        "main_evidence_id": main_id,
        "learner_produced": [
            {"evidence_id": learner_id, "note": "A learner-produced attempt."}
        ],
        "coach_supplied": (
            [{"evidence_id": coach_id, "note": "Exact language supplied by the coach."}]
            if coach_id
            else []
        ),
        "corrections": [],
        "stopped_items": [],
        "glue_items": [],
        "memory_connections": [],
        "understood": [],
        "needs_practice": [
            {"claim": "Reuse the contrast in a new sentence.", "evidence_id": learner_id}
        ],
        "next_targets": [
            "Reuse the central contrast once.",
            "Use one glue word in context.",
            "Ask for English repair when needed.",
        ],
    }


def valid_spanish_study_aid_json(**kwargs):
    return json.dumps(valid_spanish_study_aid_data(**kwargs), ensure_ascii=False)


class DailyOperationsTests(unittest.TestCase):
    def setUp(self):
        self.live_progress = Path("data/progress.json")
        self.live_progress_hash = self.file_hash(self.live_progress)
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.activity = ActivityStore(str(Path(self.temp_dir.name) / "activity.db"))
        self.store = DailyOperationsStore(self.activity)

    def tearDown(self):
        self.temp_dir.cleanup()
        self.assertEqual(self.file_hash(self.live_progress), self.live_progress_hash)

    def test_default_board_has_only_requested_routines(self):
        board = self.store.dashboard()
        self.assertEqual(
            [item["key"] for item in board["routines"]],
            ["kindle", "khan_academy", "codechef", "rosetta_stone", "duolingo"],
        )
        self.assertEqual(board["today"]["completed"], 0)
        self.assertEqual(board["today"]["total"], 5)
        self.assertTrue(all(item["month_days_missed"] == 0 for item in board["routines"]))
        kindle = board["routines"][0]
        self.assertEqual(kindle["name"], "Reading")
        self.assertEqual(kindle["external_url"], "")
        self.assertEqual(kindle["unit"], "sections")
        self.assertEqual(kindle["daily_target"], 1)
        rosetta = next(item for item in board["routines"] if item["key"] == "rosetta_stone")
        self.assertEqual(rosetta["unit"], "sessions")
        self.assertEqual(rosetta["daily_target"], 1)
        self.assertEqual(rosetta["external_url"], "https://totale.rosettastone.com/plan")
        self.assertEqual(rosetta["focus_tracking"]["language"], "Spanish (Latin America)")
        self.assertEqual(rosetta["focus_tracking"]["target_minutes"], 30)
        self.assertFalse(rosetta["focus_tracking"]["lesson_completion_inspected"])
        self.assertEqual(board["voice"]["upload_limit_mb"], 32)

    def test_rosetta_focus_is_monotonic_and_completes_active_spanish_session(self):
        partial = self.store.record_rosetta_focus(10 * 60)
        lower_retry = self.store.record_rosetta_focus(5 * 60)
        self.assertEqual(partial["focused_minutes"], 10)
        self.assertEqual(lower_retry["focused_minutes"], 10)
        self.assertFalse(partial["goal_met"])
        self.assertFalse(partial["daily_complete"])

        active = self.store.start_session("rosetta_stone")
        completed = self.store.record_rosetta_focus(30 * 60)
        repeated = self.store.record_rosetta_focus(31 * 60)

        self.assertTrue(completed["goal_met"])
        self.assertTrue(completed["daily_complete"])
        self.assertTrue(completed["auto_completed"])
        self.assertEqual(completed["session_id"], active["session_id"])
        self.assertFalse(repeated["auto_completed"])
        self.assertEqual(repeated["session_id"], active["session_id"])

        session = self.store.get_session(active["session_id"])
        self.assertEqual(session["status"], "completed")
        self.assertEqual(session["quantity"], 1)
        self.assertEqual(session["duration_seconds"], 30 * 60)
        self.assertEqual(session["details"]["rosetta_language"], "Spanish (Latin America)")
        self.assertEqual(session["details"]["progress_json_impact"], "none")
        self.assertFalse("lesson" in session["details"]["automation_signal"])

        board = self.store.dashboard()
        rosetta = next(item for item in board["routines"] if item["key"] == "rosetta_stone")
        self.assertTrue(rosetta["today_complete"])
        self.assertEqual(rosetta["today_progress"], 1)
        self.assertEqual(rosetta["focus_tracking"]["focused_minutes"], 31)

        yesterday = date.today() - timedelta(days=1)
        backfilled = self.store.record_rosetta_focus(30 * 60, target_date=yesterday)
        backfilled_session = self.store.get_session(backfilled["session_id"])
        self.assertTrue(backfilled["auto_completed"])
        self.assertEqual(backfilled_session["local_date"], yesterday.isoformat())
        self.assertTrue(backfilled_session["started_at"].startswith(yesterday.isoformat()))
        self.assertTrue(backfilled_session["completed_at"].startswith(yesterday.isoformat()))

    def test_rosetta_session_needs_no_position_or_next_step(self):
        active = self.store.start_session("rosetta_stone", {})
        self.assertEqual(active["details"], {})

        completed = self.store.complete_session(
            "rosetta_stone",
            active["session_id"],
            quantity=1,
            details={},
        )

        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["quantity"], 1)
        board = self.store.dashboard()
        rosetta = next(item for item in board["routines"] if item["key"] == "rosetta_stone")
        self.assertEqual(rosetta["profile"]["current_position"], "")
        self.assertEqual(rosetta["profile"]["next_step"], "")
        self.assertTrue(rosetta["today_complete"])
        self.assertEqual(rosetta["focus_tracking"]["focused_seconds"], 0)

    def test_start_and_complete_external_session_tracks_daily_goal(self):
        session = self.store.start_session("codechef")
        self.assertEqual(session["status"], "active")
        repeated = self.store.start_session("codechef")
        self.assertEqual(repeated["session_id"], session["session_id"])

        completed = self.store.complete_session(
            "codechef",
            session["session_id"],
            quantity=1,
            note="Completed one graph problem.",
        )
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["quantity"], 1)
        codechef = next(item for item in self.store.dashboard()["routines"] if item["key"] == "codechef")
        self.assertTrue(codechef["today_complete"])
        self.assertEqual(codechef["today_progress"], 1)

    def test_reading_session_keeps_notes_and_positions(self):
        session = self.store.start_session(
            "kindle",
            {"book_title": "Example Book", "start_position": "12%"},
        )
        note = self.store.add_text_note(session["session_id"], "The central claim depends on trust.")
        self.assertEqual(note["note_type"], "text")
        completed = self.store.complete_session(
            "kindle",
            session["session_id"],
            details={"end_position": "16%"},
        )
        bundle = self.store.session_bundle(session["session_id"])
        self.assertEqual(completed["details"]["book_title"], "Example Book")
        self.assertEqual(completed["details"]["end_position"], "16%")
        self.assertEqual(bundle["notes"][0]["text"], "The central claim depends on trust.")
        kindle = next(item for item in self.store.dashboard()["routines"] if item["key"] == "kindle")
        self.assertTrue(kindle["today_complete"])

    def test_active_reading_session_position_can_be_updated_before_finish(self):
        session = self.store.start_session(
            "kindle",
            {
                "book_title": "Example Book",
                "current_position": "Page 6",
                "start_position": "Page 6",
                "reading_item_id": "reading-example",
            },
        )

        updated = self.store.update_session_details(
            "kindle",
            session["session_id"],
            {"current_position": "Page 15"},
        )
        routine = next(item for item in self.store.dashboard()["routines"] if item["key"] == "kindle")

        self.assertEqual(updated["details"]["start_position"], "Page 6")
        self.assertEqual(updated["details"]["current_position"], "Page 15")
        self.assertEqual(routine["active_session"]["details"]["current_position"], "Page 15")
        self.assertEqual(routine["profile"]["current_position"], "Page 15")

    def test_routine_profile_and_long_study_notes_persist(self):
        session = self.store.start_session(
            "khan_academy",
            {"current_position": "Algebra 2 Unit 9 Lesson 6"},
        )
        completed = self.store.complete_session(
            "khan_academy",
            session["session_id"],
            quantity=1,
            note="Practiced horizontal scaling.",
            details={
                "current_position": "Algebra 2 Unit 9 Lesson 6",
                "next_step": "Repeat notation practice",
            },
            study_notes="x" * 5000,
        )
        profile = self.store.get_profile("khan_academy")
        self.assertEqual(profile["current_position"], "Algebra 2 Unit 9 Lesson 6")
        self.assertEqual(profile["next_step"], "Repeat notation practice")
        self.assertEqual(len(completed["study_notes"]), 5000)

    def test_khan_stats_import_backfills_minutes_without_double_counting(self):
        result = self.store.import_khan_activity_text(
            "2026-06-29 | 47 min | High school geometry | circles and trig"
        )
        self.assertEqual(result["imported_count"], 1)
        self.assertEqual(result["skipped_count"], 0)

        board = self.store.dashboard(date(2026, 6, 29))
        khan = next(item for item in board["routines"] if item["key"] == "khan_academy")
        self.assertTrue(khan["today_complete"])
        self.assertEqual(khan["today_progress"], 1)
        self.assertEqual(khan["today_duration_seconds"], 47 * 60)
        self.assertEqual(board["today"]["duration_seconds"], 47 * 60)

        session = self.store.get_session(result["imported"][0]["session_id"])
        self.assertEqual(session["details"]["import_source"], "khan_stats_import")
        self.assertEqual(session["details"]["khan_minutes"], 47)
        self.assertEqual(session["details"]["progress_json_impact"], "none")
        self.assertIn("circles and trig", session["note"])

        repeated = self.store.import_khan_activity_text(
            "2026-06-29 | 47 min | High school geometry | circles and trig"
        )
        self.assertEqual(repeated["imported_count"], 0)
        self.assertEqual(repeated["skipped_count"], 1)

    def test_khan_stats_parser_accepts_relative_and_hour_rows(self):
        rows = DailyOperationsStore.parse_khan_activity_text(
            "Yesterday 1 hr 15 min Trigonometry identities\n"
            "Jun 29 30m Algebra 2 equations",
            target_date=date(2026, 6, 30),
        )
        self.assertEqual([row["local_date"] for row in rows], ["2026-06-29", "2026-06-29"])
        self.assertEqual([row["minutes"] for row in rows], [75, 30])
        self.assertIn("Trigonometry", rows[0]["topic"])

    def test_khan_progress_table_paste_imports_one_day_with_summed_minutes(self):
        paste = """
Activity Date Level Change Correct/Total Problems Time (min)
Graphical relationship between 2^x and log_2(x)
Algebra 2
Jun 26, 2026 at 8:04 PM
-
-
-
0
Graphing exponential functions
Algebra 2
Jun 26, 2026 at 7:26 PM
-
-
-
0
Graphs of exponential functions
Algebra 2
Jun 26, 2026 at 6:54 PM
Proficient
4/4
27
Graphing exponential functions
Algebra 2
Jun 26, 2026 at 6:29 PM
-
-
-
7
Graphing exponential functions
Algebra 2
Jun 26, 2026 at 6:11 PM
-
-
-
2
Transforming exponential graphs (example 2)
Algebra 2
Jun 26, 2026 at 6:06 PM
-
-
-
5
Transforming exponential graphs (example 2)
Algebra 2
Jun 26, 2026 at 5:19 PM
-
-
-
2
Getting ready for right triangles and trigonometry
Trigonometry
Jun 26, 2026 at 1:12 PM
-
-
-
0
"""
        parsed = DailyOperationsStore.parse_khan_activity_text(paste)
        self.assertEqual(len(parsed), 5)
        self.assertEqual(sum(row["minutes"] for row in parsed), 43)

        result = self.store.import_khan_activity_text(paste)
        self.assertEqual(result["imported_count"], 1)
        self.assertEqual(result["imported"][0]["minutes"], 43)
        self.assertEqual(result["imported"][0]["activity_count"], 5)

        board = self.store.dashboard(date(2026, 6, 26))
        khan = next(item for item in board["routines"] if item["key"] == "khan_academy")
        self.assertTrue(khan["today_complete"])
        self.assertEqual(khan["today_duration_seconds"], 43 * 60)
        session = self.store.get_session(result["imported"][0]["session_id"])
        self.assertEqual(session["details"]["khan_activity_count"], 5)
        self.assertIn("Graphs of exponential functions", session["note"])

    def test_external_progress_import_backfills_codechef_without_double_counting(self):
        result = self.store.import_external_activity(
            "codechef",
            date(2026, 6, 24),
            "Imported from CodeChef public profile: 1 submission on 2026-06-24.",
            quantity=1,
            details={
                "provider": "codechef",
                "source_url": "https://www.codechef.com/users/example-user",
                "codechef_submissions_today": 1,
            },
            import_source="codechef_stats_import",
        )
        self.assertEqual(result["imported_count"], 1)
        board = self.store.dashboard(date(2026, 6, 24))
        codechef = next(item for item in board["routines"] if item["key"] == "codechef")
        self.assertTrue(codechef["today_complete"])
        self.assertEqual(codechef["today_progress"], 1)
        session = self.store.get_session(result["imported"][0]["session_id"])
        self.assertEqual(session["details"]["import_source"], "codechef_stats_import")
        self.assertEqual(session["details"]["progress_json_impact"], "none")
        self.assertEqual(session["details"]["codechef_submissions_today"], "1")

        repeated = self.store.import_external_activity(
            "codechef",
            date(2026, 6, 24),
            "Imported from CodeChef public profile: 1 submission on 2026-06-24.",
            quantity=1,
        )
        self.assertEqual(repeated["imported_count"], 0)
        self.assertEqual(repeated["skipped_count"], 1)

    def test_audio_validation_and_obsidian_export_are_local(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        vault = Path(self.temp_dir.name) / "vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.start_session(
                "kindle",
                {"book_title": "Memory Test", "start_position": "Page 10"},
            )
            self.store.add_text_note(session["session_id"], "Spacing improves later recall.")
            self.store.complete_session(
                "kindle",
                session["session_id"],
                details={"end_position": "Page 20"},
            )
            audio = base64.b64encode(b"RIFF-test-audio").decode("ascii")
            mime, decoded = processor._decode_audio(f"data:audio/wav;base64,{audio}")
            self.assertEqual(mime, "audio/wav")
            self.assertEqual(decoded, b"RIFF-test-audio")

            exported = processor.export(session["session_id"])
            output = Path(exported["obsidian_path"])
            self.assertTrue(output.exists())
            self.assertIn("2 - Source Material", str(output))
            self.assertTrue(output.name.startswith("Page 0020 - "))
            self.assertIn("Status:", output.read_text(encoding="utf-8"))
            self.assertIn("Tags:[[Memory Test]]", exported["markdown"])
            self.assertIn("Memory Test - Page 10 to Page 20", exported["markdown"])
            self.assertIn("References\n- Book: Memory Test", exported["markdown"])
            self.assertIn("Spacing improves later recall.", exported["markdown"])
            self.assertEqual(exported["template_path"], "")
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault

    def test_reading_export_uses_main_note_template_and_preserves_source_transcript(self):
        vault = Path(self.temp_dir.name) / "vault"
        template_path = vault / "5 - Templates" / "Main Note.md"
        template_path.parent.mkdir(parents=True)
        template_text = (
            "CUSTOM READING TEMPLATE\n"
            "{{date}} {{time}}\n\n"
            "Status:\n\n"
            "Tags:\n\n"
            "{{Title}}\n\n"
            "References\n"
        )
        template_path.write_text(template_text, encoding="utf-8")
        with patch.dict(os.environ, {"CODEX_OBSIDIAN_VAULT": str(vault)}):
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.start_session(
                "kindle",
                {
                    "book_title": "Algorithmic Trading",
                    "reading_author": "Ernest P. Chan",
                    "start_position": "Page 11",
                },
            )
            audio_note = self.store.add_audio_note(
                session["session_id"],
                "ignored-test-audio.wav",
                mime_type="audio/wav",
            )
            transcript = "I heard Coleman filter, but I am not sure that term is right."
            self.store.set_note_transcript(audio_note["note_id"], transcript)
            self.store.set_summary(
                session["session_id"],
                "Indexes:[[Quantitative Finance]]\n"
                "Tags:[[Algorithmic Trading]][[Mean Reversion]]\n\n"
                "## Backbone\n\nMean reversion is the working structure.\n\n"
                "## Correction Log\n\nColeman filter -> Kalman filter (source-confirmed).",
            )
            self.store.complete_session(
                "kindle",
                session["session_id"],
                details={"end_position": "Page 12"},
            )

            exported = processor.export(session["session_id"])

        self.assertEqual(template_path.read_text(encoding="utf-8"), template_text)
        self.assertEqual(Path(exported["template_path"]), template_path.resolve())
        self.assertIn("CUSTOM READING TEMPLATE", exported["markdown"])
        self.assertIn("Tags:[[Algorithmic Trading]][[Mean Reversion]]", exported["markdown"])
        self.assertIn("Algorithmic Trading - Page 11 to Page 12", exported["markdown"])
        self.assertIn("- Author: Ernest P. Chan", exported["markdown"])
        self.assertIn("- Voice notes:", exported["markdown"])
        self.assertIn("## Backbone", exported["markdown"])
        self.assertIn("## Source Notes", exported["markdown"])
        self.assertIn(transcript, exported["markdown"])

    def test_reading_export_uses_chapter_order_and_refiles_same_session(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        vault = Path(self.temp_dir.name) / "vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.start_session(
                "kindle",
                {"book_title": "Ordered Book", "start_position": "Page 5"},
            )
            self.store.add_text_note(session["session_id"], "This chapter introduces the model.")
            completed = self.store.complete_session(
                "kindle",
                session["session_id"],
                details={"end_position": "Page 12", "current_position": "Page 12"},
            )
            legacy_dir = vault / "6 - Full Notes" / "CodexReading"
            legacy_dir.mkdir(parents=True)
            legacy_file = legacy_dir / (
                f"{completed['local_date']} Ordered Book {completed['session_id'][-6:]}.md"
            )
            legacy_file.write_text("old export", encoding="utf-8")
            self.store.set_obsidian_path(completed["session_id"], str(legacy_file))

            exported = processor.export(
                completed["session_id"],
                {
                    "reading_end_page": 12,
                    "reading_section_title": "Chapter 2: Mean Reversion",
                    "reading_section_order": 4,
                },
            )

            output = Path(exported["obsidian_path"])
            self.assertEqual(output.parent.name, "Ordered Book")
            self.assertTrue(
                output.name.startswith("004 - Chapter 2 Mean Reversion - ")
            )
            self.assertFalse(legacy_file.exists())
            self.assertIn("- Section: Chapter 2: Mean Reversion", exported["markdown"])
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault

    def test_reading_export_uses_link_tags_and_preserves_existing_taxonomy_files(self):
        vault = Path(self.temp_dir.name) / "vault"
        tag_root = vault / "3 - tags"
        index_root = vault / "4 - Indexes"
        tag_root.mkdir(parents=True)
        index_root.mkdir(parents=True)
        existing_tag = tag_root / "Stationarity.md"
        existing_index = index_root / "Quantitative Finance.md"
        projects_index = index_root / "Projects.md"
        existing_tag.write_text("reader-owned tag\n", encoding="utf-8")
        existing_index.write_text("reader-owned index\n", encoding="utf-8")
        projects_index.write_text("reader-owned projects index\n", encoding="utf-8")
        with patch.dict(
            os.environ,
            {
                "CODEX_OBSIDIAN_VAULT": str(vault),
                "CODEX_OBSIDIAN_TAGS_FOLDER": "3 - tags",
                "CODEX_OBSIDIAN_INDEXES_FOLDER": "4 - Indexes",
            },
        ):
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.start_session(
                "kindle",
                {"book_title": "Algorithmic Trading", "start_position": "Page 11"},
            )
            self.store.add_text_note(session["session_id"], "What is stationarity?")
            self.store.set_summary(
                session["session_id"],
                "Indexes:[[Quantitative Finance]]\n"
                "Tags:[[stationarity]][[Cointegration]][[Money Man]]\n\n"
                "## Questions Answered\n\nStationarity means stable statistical behavior.",
            )
            self.store.complete_session(
                "kindle",
                session["session_id"],
                details={"end_position": "Page 12"},
            )

            exported = processor.export(session["session_id"])

        self.assertIn(
            "Tags:[[Stationarity]][[Cointegration]][[Money Man]]",
            exported["markdown"],
        )
        self.assertNotIn("Indexes:[[Quantitative Finance]]", exported["markdown"])
        self.assertEqual(existing_tag.read_text(encoding="utf-8"), "reader-owned tag\n")
        self.assertEqual(existing_index.read_text(encoding="utf-8"), "reader-owned index\n")
        self.assertEqual(
            projects_index.read_text(encoding="utf-8"),
            "reader-owned projects index\n",
        )
        self.assertEqual(
            (tag_root / "Cointegration.md").read_text(encoding="utf-8"),
            "[[Quantitative Finance]]\n",
        )
        self.assertEqual(
            (tag_root / "Money Man.md").read_text(encoding="utf-8"),
            "[[Projects]][[Quantitative Finance]]\n",
        )
        self.assertEqual(len(exported["created_tag_paths"]), 2)
        self.assertEqual(exported["created_index_paths"], [])
        self.assertEqual(exported["taxonomy_warnings"], [])

    def test_book_choices_include_obsidian_folders_and_prior_titles(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        vault = Path(self.temp_dir.name) / "vault"
        books = vault / "2 - Source Material" / "Books"
        (books / "Existing Book Folder").mkdir(parents=True)
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        try:
            self.store.start_session("kindle", {"book_title": "Prior Session Book"})
            processor = ReadingNoteProcessor(self.store, audio_dir=Path(self.temp_dir.name) / "audio")
            self.assertEqual(
                processor.book_choices(),
                ["Existing Book Folder", "Prior Session Book"],
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault

    def test_external_routine_notes_export_to_obsidian(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        vault = Path(self.temp_dir.name) / "vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        try:
            processor = ReadingNoteProcessor(self.store, audio_dir=Path(self.temp_dir.name) / "audio")
            session = self.store.start_session(
                "codechef",
                {"current_position": "DSA Roadmap Level 2"},
            )
            self.store.complete_session(
                "codechef",
                session["session_id"],
                quantity=1,
                note="Finished radix sort lesson.",
                details={
                    "next_step": "Solve the radix sort exercise",
                    "source_url": "https://chatgpt.com/share/12345678-abcd-efgh",
                },
                study_notes="Radix sort groups keys by digit position.",
            )
            self.store.set_study_summary(
                session["session_id"],
                "## Summary\n\nRadix sort processes one digit position at a time.",
            )
            exported = processor.export_routine(session["session_id"])
            output = Path(exported["obsidian_path"])
            self.assertTrue(output.exists())
            self.assertIn("6 - Full Notes", str(output))
            markdown = output.read_text(encoding="utf-8")
            self.assertIn("Radix sort groups", markdown)
            self.assertIn("## Organized Review", markdown)
            self.assertIn("## Original Notes and Imported Transcript", markdown)
            self.assertIn("https://chatgpt.com/share/12345678-abcd-efgh", markdown)
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault

    def test_spanish_conversation_attaches_after_focus_completion_without_second_credit(self):
        active = self.store.start_session(
            "rosetta_stone",
            {"current_position": "Basics and Beyond - Week 1 / Day 2"},
        )
        focus = self.store.record_rosetta_focus(30 * 60)
        self.assertEqual(focus["session_id"], active["session_id"])
        before = self.store.get_session(active["session_id"])
        transcript = (
            "Assistant: ¿Quieres café con leche?\n"
            "User: Sí, quiero café.\n"
            "Assistant: Muy bien. ¿Grande o pequeño?"
        )

        attached = self.store.attach_spanish_conversation(active["session_id"], transcript)
        repeated = self.store.attach_spanish_conversation(active["session_id"], transcript)
        after = self.store.get_session(active["session_id"])

        self.assertTrue(attached["added"])
        self.assertFalse(repeated["added"])
        self.assertEqual(after["study_notes"], transcript)
        self.assertEqual(after["quantity"], before["quantity"])
        self.assertEqual(after["duration_seconds"], before["duration_seconds"])
        self.assertEqual(after["status"], "completed")
        self.assertTrue(after["details"]["spanish_conversation"]["completed"])
        self.assertEqual(after["details"]["spanish_conversation"]["count"], 1)
        self.assertTrue(after["details"]["spanish_conversation"]["review_pending"])
        self.assertTrue(after["details"]["spanish_voice"]["completed"])
        self.assertEqual(
            after["details"]["spanish_voice"]["completion_method"],
            "conversation_saved",
        )
        self.assertEqual(self.store.rosetta_focus_status()["focused_seconds"], 30 * 60)
        self.assertEqual(self.store.dashboard()["routines"][3]["today_quantity"], 1)

        cleared = self.store.set_spanish_review_pending(active["session_id"], False)
        self.assertFalse(cleared["details"]["spanish_conversation"]["review_pending"])

    def test_active_rosetta_transcript_survives_later_completion(self):
        session = self.store.start_session("rosetta_stone")
        transcript = "User: Hola.\nAssistant: Hola, ¿cómo estás?"
        self.store.attach_spanish_conversation(session["session_id"], transcript)

        completed = self.store.complete_session(
            "rosetta_stone",
            session["session_id"],
            quantity=1,
        )

        self.assertEqual(completed["study_notes"], transcript)

    def test_spanish_transcript_idempotence_does_not_expire_after_twenty_saves(self):
        session = self.store.complete_session("rosetta_stone", quantity=1)
        session_id = session["session_id"]
        transcripts = [f"User: unique Spanish conversation {index}." for index in range(25)]

        for transcript in transcripts:
            self.assertTrue(
                self.store.attach_spanish_conversation(session_id, transcript)["added"]
            )

        repeated = self.store.attach_spanish_conversation(session_id, transcripts[0])
        stored = self.store.get_session(session_id)
        self.assertFalse(repeated["added"])
        self.assertEqual(stored["details"]["spanish_conversation"]["count"], 25)
        self.assertEqual(
            len(stored["details"]["spanish_conversation"]["transcript_hashes"]),
            25,
        )

    def test_spanish_conversation_export_preserves_transcript_in_new_folder(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.complete_session(
                "rosetta_stone",
                quantity=1,
                details={
                    "current_position": "Basics and Beyond - Week 1 / Day 2",
                    "next_step": "Grammar",
                },
            )
            transcript = (
                "Assistant: ¿Qué quieres beber?\n"
                "User: Quiero una café.\n"
                "Assistant: Se dice: quiero un café."
            )
            self.store.attach_spanish_conversation(session["session_id"], transcript)
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nOrdered coffee and repaired the article.",
            )

            exported = processor.export_spanish_conversation(session["session_id"])
            repeated = processor.export_spanish_conversation(session["session_id"])
            output = Path(exported["obsidian_path"])
            markdown = output.read_text(encoding="utf-8")

            self.assertEqual(repeated["obsidian_path"], exported["obsidian_path"])
            self.assertEqual(
                output.parent,
                vault / "2 - Source Material" / "Spanish" / "Conversations",
            )
            self.assertEqual(len(list(output.parent.glob("*.md"))), 1)
            self.assertIn("## Conversation Review", markdown)
            self.assertIn("## Full Conversation Transcript", markdown)
            self.assertIn(transcript, markdown)
            self.assertIn(f"- Session ID: {session['session_id']}", markdown)
            self.assertNotIn("Rosetta position", markdown)
            self.assertNotIn("Rosetta next step", markdown)

            with output.open("a", encoding="utf-8") as handle:
                handle.write("\nManual Obsidian reflection.\n")
            self.store.set_study_summary(
                session["session_id"],
                "### What I Was Trying to Say\n\nUpdated generated review.",
            )
            after_manual_edit = processor.export_spanish_conversation(session["session_id"])
            self.assertNotEqual(after_manual_edit["obsidian_path"], exported["obsidian_path"])
            self.assertIn(
                "Manual Obsidian reflection.",
                output.read_text(encoding="utf-8"),
            )
            self.assertEqual(len(list(output.parent.glob("*.md"))), 2)
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_conversation_export_requires_configured_vault(self):
        old_vault = os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-no-spanish-vault",
            )
            session = self.store.complete_session("rosetta_stone", quantity=1)
            self.store.attach_spanish_conversation(
                session["session_id"],
                "User: Yo llego a casa.\nAssistant: Bien.",
            )
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nA stored review.",
            )

            with self.assertRaises(ReadingNoteError) as caught:
                processor.export_spanish_conversation(session["session_id"])

            self.assertIn("not configured on the Hub computer", str(caught.exception))
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                "",
            )
        finally:
            if old_vault is not None:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault

    def test_spanish_export_store_failure_restores_existing_generated_file(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "existing-file-failure-vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-existing-file-failure",
            )
            session = self.store.complete_session("rosetta_stone", quantity=1)
            self.store.attach_spanish_conversation(
                session["session_id"],
                "User: Yo llego a casa.\nAssistant: Bien.",
            )
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nThe original generated review.",
            )
            first = processor.export_spanish_conversation(session["session_id"])
            output = Path(first["obsidian_path"])
            original_content = output.read_bytes()
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nA replacement that must not survive.",
            )

            with patch.object(
                self.store,
                "set_obsidian_path",
                side_effect=sqlite3.OperationalError("database is locked"),
            ):
                with self.assertRaises(ReadingNoteError) as caught:
                    processor.export_spanish_conversation(session["session_id"])

            self.assertIsInstance(caught.exception.__cause__, sqlite3.OperationalError)
            self.assertEqual(output.read_bytes(), original_content)
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                str(output),
            )
            self.assertEqual(list(output.parent.glob("*.md")), [output])
            self.assertEqual(list(output.parent.glob(".codex-spanish-*.tmp")), [])
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_export_store_failure_removes_new_candidate_and_preserves_manual_file(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "new-file-failure-vault"
        vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-new-file-failure",
            )
            session = self.store.complete_session("rosetta_stone", quantity=1)
            self.store.attach_spanish_conversation(
                session["session_id"],
                "User: Yo llego a casa.\nAssistant: Bien.",
            )
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nThe original generated review.",
            )
            first = processor.export_spanish_conversation(session["session_id"])
            output = Path(first["obsidian_path"])
            with output.open("a", encoding="utf-8") as handle:
                handle.write("\nManual reflection that must remain untouched.\n")
            manual_content = output.read_bytes()
            self.store.set_study_summary(
                session["session_id"],
                "### Conversation Snapshot\n\nA replacement requiring a new file.",
            )

            with patch.object(
                self.store,
                "set_obsidian_path",
                side_effect=sqlite3.OperationalError("database is locked"),
            ):
                with self.assertRaises(ReadingNoteError):
                    processor.export_spanish_conversation(session["session_id"])

            self.assertEqual(output.read_bytes(), manual_content)
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                str(output),
            )
            self.assertEqual(list(output.parent.glob("*.md")), [output])
            self.assertEqual(list(output.parent.glob(".codex-spanish-*.tmp")), [])
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_startup_migration_preserves_notes_and_updates_session_path(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "migration-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        destination_dir = vault / "2 - Source Material" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        destination_dir.mkdir(parents=True)
        session = self.store.complete_session("rosetta_stone", quantity=1)
        marker = f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->"
        legacy_content = (
            f"{marker}\n# Spanish Conversation\n\nManual reflection that must survive.\n"
        ).encode("utf-8")
        legacy_file = legacy_dir / "2026-07-20 Spanish Conversation.md"
        legacy_file.write_bytes(legacy_content)
        existing_file = destination_dir / legacy_file.name
        existing_file.write_text("Existing Source Material note.\n", encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            self.assertTrue(legacy_file.is_file())
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "not_run", "count": 0},
            )
            processor.migrate_legacy_spanish_notes()
            migrated_file = destination_dir / "2026-07-20 Spanish Conversation migrated.md"

            self.assertFalse(legacy_file.exists())
            self.assertEqual(existing_file.read_text(encoding="utf-8"), "Existing Source Material note.\n")
            self.assertEqual(migrated_file.read_bytes(), legacy_content)
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                str(migrated_file),
            )
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "migrated", "count": 1},
            )
            self.assertEqual(
                set(processor.status()["spanish_note_migration"]),
                {"status", "count"},
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_explicit_spanish_folder_override_skips_migration_and_controls_export(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "custom-spanish-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        legacy_file = legacy_dir / "Keep Here.md"
        legacy_file.write_text("Manual legacy note.\n", encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = "Personal Sources/Spanish"
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            processor.migrate_legacy_spanish_notes()
            session = self.store.complete_session("rosetta_stone", quantity=1)
            self.store.attach_spanish_conversation(
                session["session_id"],
                "User: Yo llego a casa.\nAssistant: Bien.",
            )
            exported = processor.export_spanish_conversation(session["session_id"])

            self.assertTrue(legacy_file.is_file())
            self.assertEqual(
                Path(exported["obsidian_path"]).parent,
                vault / "Personal Sources" / "Spanish",
            )
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "custom_folder", "count": 0},
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_migration_rejects_reparse_source_before_copy(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "reparse-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        source = legacy_dir / "Linked.md"
        source.write_text("Do not follow this source.\n", encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        original_check = ReadingNoteProcessor._path_has_reparse_point

        def fake_reparse_check(path, stop_at):
            if Path(path).name == "Linked.md":
                return True
            return original_check(path, stop_at)

        try:
            with patch.object(
                ReadingNoteProcessor,
                "_path_has_reparse_point",
                side_effect=fake_reparse_check,
            ):
                processor = ReadingNoteProcessor(
                    self.store,
                    audio_dir=Path(self.temp_dir.name) / "audio",
                )
                processor.migrate_legacy_spanish_notes()

            self.assertEqual(source.read_text(encoding="utf-8"), "Do not follow this source.\n")
            self.assertFalse((vault / "2 - Source Material" / "Spanish" / "Conversations" / source.name).exists())
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "partial", "count": 0},
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_migration_keeps_source_when_database_update_fails(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "failed-bookkeeping-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        session = self.store.complete_session("rosetta_stone", quantity=1)
        source = legacy_dir / "Conversation.md"
        source_content = (
            f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->\n"
            "# Conversation\n\nManual edit.\n"
        )
        source.write_text(source_content, encoding="utf-8")
        self.store.set_obsidian_path(session["session_id"], str(source))
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        try:
            with patch.object(
                self.store,
                "set_obsidian_path",
                side_effect=RuntimeError("database unavailable"),
            ):
                processor = ReadingNoteProcessor(
                    self.store,
                    audio_dir=Path(self.temp_dir.name) / "audio",
                )
                processor.migrate_legacy_spanish_notes()

            destination = vault / "2 - Source Material" / "Spanish" / "Conversations" / source.name
            self.assertEqual(source.read_text(encoding="utf-8"), source_content)
            self.assertFalse(destination.exists())
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                str(source),
            )
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "partial", "count": 0},
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_migration_preserves_source_changed_during_copy(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "concurrent-edit-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        session = self.store.complete_session("rosetta_stone", quantity=1)
        marker = f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->"
        original_content = f"{marker}\n# Conversation\n\nOriginal reflection.\n"
        updated_content = f"{marker}\n# Conversation\n\nEdited during sync.\n"
        source = legacy_dir / "Conversation.md"
        source.write_text(original_content, encoding="utf-8")
        self.store.set_obsidian_path(session["session_id"], str(source))
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        original_read_bytes = Path.read_bytes
        source_reads = {"count": 0}

        def change_source_before_final_check(path, *args, **kwargs):
            if Path(path) == source:
                source_reads["count"] += 1
                if source_reads["count"] == 2:
                    source.write_text(updated_content, encoding="utf-8")
            return original_read_bytes(path, *args, **kwargs)

        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            with patch.object(Path, "read_bytes", change_source_before_final_check):
                result = processor.migrate_legacy_spanish_notes()

            destination = (
                vault
                / "2 - Source Material"
                / "Spanish"
                / "Conversations"
                / source.name
            )
            self.assertEqual(result, {"status": "partial", "count": 0})
            self.assertEqual(source.read_text(encoding="utf-8"), updated_content)
            self.assertFalse(destination.exists())
            self.assertEqual(
                self.store.get_session(session["session_id"])["obsidian_path"],
                str(source),
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_migration_rejects_nested_reparse_destination_before_resolve(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "destination-reparse-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Nested"
        legacy_dir.mkdir(parents=True)
        source = legacy_dir / "Note.md"
        source.write_text("Keep this source.\n", encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        original_check = ReadingNoteProcessor._path_has_reparse_point

        def fake_destination_reparse(path, stop_at):
            parts = Path(path).parts
            if Path(path).name == "Note.md" and "2 - Source Material" in parts:
                return True
            return original_check(path, stop_at)

        try:
            with patch.object(
                ReadingNoteProcessor,
                "_path_has_reparse_point",
                side_effect=fake_destination_reparse,
            ):
                processor = ReadingNoteProcessor(
                    self.store,
                    audio_dir=Path(self.temp_dir.name) / "audio",
                )
                processor.migrate_legacy_spanish_notes()

            self.assertEqual(source.read_text(encoding="utf-8"), "Keep this source.\n")
            self.assertEqual(
                processor.status()["spanish_note_migration"],
                {"status": "partial", "count": 0},
            )
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_migration_retry_reuses_verified_link_after_unlink_failure(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "retry-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Conversations"
        legacy_dir.mkdir(parents=True)
        session = self.store.complete_session("rosetta_stone", quantity=1)
        source = legacy_dir / "Conversation.md"
        content = (
            f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->\n"
            "# Conversation\n"
        )
        source.write_text(content, encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        original_unlink = Path.unlink
        failed_once = {"value": False}

        def fail_source_unlink_once(path, *args, **kwargs):
            if Path(path) == source and not failed_once["value"]:
                failed_once["value"] = True
                raise PermissionError("source temporarily busy")
            return original_unlink(path, *args, **kwargs)

        try:
            with patch.object(Path, "unlink", fail_source_unlink_once):
                first = ReadingNoteProcessor(
                    self.store,
                    audio_dir=Path(self.temp_dir.name) / "audio-first",
                )
                first.migrate_legacy_spanish_notes()
            second = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-second",
            )
            second.migrate_legacy_spanish_notes()
            destination_dir = vault / "2 - Source Material" / "Spanish" / "Conversations"

            self.assertEqual(
                first.status()["spanish_note_migration"],
                {"status": "partial", "count": 0},
            )
            self.assertEqual(
                second.status()["spanish_note_migration"],
                {"status": "migrated", "count": 1},
            )
            self.assertFalse(source.exists())
            self.assertEqual(len(list(destination_dir.glob("*.md"))), 1)
            self.assertFalse(any(destination_dir.glob("*migrated*.md")))
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_unmarked_spanish_migration_retry_does_not_duplicate_after_unlink_failure(self):
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        vault = Path(self.temp_dir.name) / "unmarked-retry-vault"
        legacy_dir = vault / "6 - Full Notes" / "Spanish" / "Reference"
        legacy_dir.mkdir(parents=True)
        source = legacy_dir / "Manual Note.md"
        source.write_text("Manual Spanish reference note.\n", encoding="utf-8")
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
        original_unlink = Path.unlink
        failed_once = {"value": False}

        def fail_source_unlink_once(path, *args, **kwargs):
            if Path(path) == source and not failed_once["value"]:
                failed_once["value"] = True
                raise PermissionError("source temporarily busy")
            return original_unlink(path, *args, **kwargs)

        try:
            with patch.object(Path, "unlink", fail_source_unlink_once):
                first = ReadingNoteProcessor(
                    self.store,
                    audio_dir=Path(self.temp_dir.name) / "audio-first",
                )
                first.migrate_legacy_spanish_notes()
            destination_dir = vault / "2 - Source Material" / "Spanish" / "Reference"
            self.assertTrue(source.is_file())
            self.assertFalse((destination_dir / source.name).exists())

            second = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-second",
            )
            second.migrate_legacy_spanish_notes()

            self.assertEqual(
                first.status()["spanish_note_migration"],
                {"status": "partial", "count": 0},
            )
            self.assertEqual(
                second.status()["spanish_note_migration"],
                {"status": "migrated", "count": 1},
            )
            self.assertFalse(source.exists())
            self.assertEqual(len(list(destination_dir.glob("*.md"))), 1)
            self.assertFalse(any(destination_dir.glob("*migrated*.md")))
        finally:
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder

    def test_spanish_summary_prompt_is_conversation_focused(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.complete_session(
            "rosetta_stone",
            quantity=1,
            details={"current_position": "Week 1 / Day 2"},
        )
        self.store.attach_spanish_conversation(
            session["session_id"],
            "Assistant: ¿Cómo estás?\nUser: Estoy bien, pero estoy cansado.",
        )
        calls = []

        def fake_chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            calls.append(
                (
                    system_prompt,
                    user_prompt,
                    max_tokens,
                    response_format,
                    temperature,
                    reasoning_effort,
                )
            )
            if "stage 1" in system_prompt:
                return "- Intent: describe how he felt\n- Learner Spanish: estoy cansado"
            if "stage 2" in system_prompt:
                return "- Verified: estoy cansado accurately means I am tired."
            return valid_spanish_study_aid_json(
                learner_id="L1",
                coach_id="C1",
            )

        processor._chat_completion = fake_chat_completion
        result = processor.summarize_spanish_conversation(session["session_id"])

        self.assertIn("What I Was Trying to Say", result["summary"])
        self.assertEqual(
            [call[2] for call in calls],
            [SPANISH_EVIDENCE_MAX_TOKENS, 1000, SPANISH_FINAL_MAX_TOKENS],
        )
        self.assertIn("learner intent", calls[0][0])
        self.assertIn("language or explanations supplied by the coach", calls[0][0])
        self.assertIn("possible ASR errors", calls[0][0])
        self.assertIn("Ignore page chrome", calls[0][0])
        self.assertIn("Transcript chunk 1 of 1", calls[0][1])
        self.assertIn("estoy cansado", calls[0][1])
        self.assertNotIn("Week 1 / Day 2", calls[0][1])
        self.assertNotIn("Rosetta position", calls[0][1])
        self.assertIn("coach-claim accuracy", calls[1][0])
        self.assertIn("tutor explanation", calls[1][0].lower())
        self.assertIn("glue/function words", calls[1][0])
        self.assertIn("false etymology", calls[1][0])
        self.assertIn("Original transcript chunk 1 of 1 for cross-check", calls[1][1])
        self.assertIn("estoy cansado", calls[1][1])
        self.assertIn("Stage-1 evidence ledger", calls[1][1])
        final_properties = calls[2][3]["json_schema"]["schema"]["properties"]
        self.assertEqual(final_properties["main_evidence_id"]["enum"], ["L1"])
        self.assertNotIn(
            "enum",
            SPANISH_STUDY_AID_RESPONSE_FORMAT["json_schema"]["schema"]["properties"]["main_evidence_id"],
        )
        self.assertTrue(all(call[4] == SPANISH_TEMPERATURE for call in calls))
        self.assertTrue(all(call[5] == SPANISH_REASONING_EFFORT for call in calls))
        self.assertIn("structured study-aid data", calls[2][0])
        self.assertIn("main_evidence_id", calls[2][0])
        self.assertIn("Never write or paraphrase an evidence quote", calls[2][0])
        self.assertIn("L1 (learner)", calls[2][1])
        self.assertIn("C1 (coach)", calls[2][1])
        self.assertIn("Python owns the Markdown layout", calls[2][0])
        self.assertIn("exactly three specific", calls[2][0])
        self.assertIn("generic praise", calls[2][0])
        self.assertIn("## Next Conversation", result["summary"])

    def test_long_spanish_transcript_reduces_evidence_before_final_prompt(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.complete_session(
            "rosetta_stone",
            quantity=1,
            details={"current_position": "Week 1 / Day 2"},
        )
        transcript = ("User: Estoy practicando español.\nAssistant: Muy bien.\n\n" * 1200).strip()
        self.store.attach_spanish_conversation(session["session_id"], transcript)
        calls = []

        def fake_chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            calls.append((system_prompt, user_prompt, max_tokens, response_format))
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "Evidence with Spanish example. " * 35
            if max_tokens == 450:
                return "Reduced evidence. " * 35
            if max_tokens == 1000:
                return "Audited evidence. " * 150
            return valid_spanish_study_aid_json(
                learner_id="L1",
                coach_id="C1",
            )

        processor._chat_completion = fake_chat_completion
        result = processor.summarize_spanish_conversation(session["session_id"])
        final_calls = [call for call in calls if call[2] == SPANISH_FINAL_MAX_TOKENS]

        self.assertIn("Estoy practicando español", result["summary"])
        self.assertTrue(any(call[2] == 450 for call in calls))
        self.assertEqual(len(final_calls), 1)
        audit_calls = [call for call in calls if call[2] == 1000]
        evidence_calls = [
            call for call in calls if call[2] == SPANISH_EVIDENCE_MAX_TOKENS
        ]
        self.assertGreater(len(audit_calls), 1)
        self.assertEqual(len(audit_calls), len(evidence_calls))
        self.assertTrue(
            all("Original transcript chunk" in call[1] for call in audit_calls)
        )
        self.assertTrue(all("Stage-1 evidence ledger" in call[1] for call in audit_calls))
        self.assertIn("Stage-2 accuracy-audited ledger", final_calls[0][1])
        self.assertLess(
            len(json.dumps(final_calls[0][3], ensure_ascii=False).encode("utf-8")),
            20000,
        )
        self.assertEqual(self.store.get_session(session["session_id"])["study_notes"], transcript)

    def test_spanish_summary_retries_invalid_structure_once(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-structure-retry",
        )
        session = self.store.complete_session("rosetta_stone", quantity=1)
        self.store.attach_spanish_conversation(
            session["session_id"],
            "User: Yo llego a casa.\nAssistant: Llegar means to arrive.",
        )
        final_attempts = []
        hidden_reasoning = "private reasoning must stay out of repair prompts"
        truncated_response = ReadingNoteProcessor._response_text(
            {
                "choices": [
                    {
                        "message": {
                            "content": '{"intended_meaning": "cut off',
                            "reasoning_content": hidden_reasoning,
                        },
                        "finish_reason": "length",
                    }
                ]
            }
        )

        def fake_chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "- Learner produced: Yo llego a casa."
            if max_tokens == 1000:
                return "- Audited: learner produced a grammatical sentence."
            if max_tokens == SPANISH_FINAL_MAX_TOKENS:
                final_attempts.append(user_prompt)
                if len(final_attempts) == 1:
                    return truncated_response
                return valid_spanish_study_aid_json(
                    learner_id="L1",
                    coach_id="C1",
                    distinction="Llegar means to arrive; ir means to go.",
                )
            self.fail(f"Unexpected local-model request: {max_tokens}")

        processor._chat_completion = fake_chat_completion
        result = processor.summarize_spanish_conversation(session["session_id"])

        self.assertIn("Llegar means to arrive", result["summary"])
        self.assertEqual(len(final_attempts), 2)
        self.assertIn("failed evidence or output validation", final_attempts[1])
        self.assertIn("truncated at the output limit", final_attempts[1])
        self.assertNotIn(hidden_reasoning, final_attempts[1])

    def test_spanish_summary_repairs_wrong_role_evidence_id_once(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-id-repair",
        )
        transcript = "User: Yo llego a casa.\nAssistant: Bien."
        attempts = []
        response_formats = []
        invalid = valid_spanish_study_aid_data(learner_id="L1", coach_id="C1")
        invalid["coach_supplied"][0]["evidence_id"] = "L1"

        def fake_chat_completion(
            _system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "- Learner produced: Yo llego a casa."
            if max_tokens == 1000:
                return "- Audited learner and coach evidence."
            attempts.append(user_prompt)
            response_formats.append(response_format)
            if len(attempts) == 1:
                return json.dumps(invalid, ensure_ascii=False)
            return valid_spanish_study_aid_json(learner_id="L1", coach_id="C1")

        processor._chat_completion = fake_chat_completion
        summary = processor._summarize_spanish_conversation(transcript)

        self.assertEqual(len(attempts), 2)
        self.assertIn("coach-turn evidence ID", attempts[1])
        self.assertEqual(response_formats[0], response_formats[1])
        self.assertIn("Yo llego a casa", summary)
        self.assertIn("Bien", summary)
        self.assertNotIn("evidence_id", summary)
        self.assertNotIn("L1", summary)

    def test_spanish_study_aid_validator_rejects_structural_shortcuts(self):
        valid = valid_spanish_review()
        self.assertEqual(ReadingNoteProcessor._validate_spanish_study_aid(valid), [])

        fenced_errors = ReadingNoteProcessor._validate_spanish_study_aid(
            f"```markdown\n{valid}\n```"
        )
        self.assertIn("do not wrap the review in a code fence", fenced_errors)

        extra_heading_errors = ReadingNoteProcessor._validate_spanish_study_aid(
            valid.replace("## Main Distinction", "### Extra Heading\n\nExtra.\n\n## Main Distinction")
        )
        self.assertIn(
            "use the nine required headings exactly once and in order",
            extra_heading_errors,
        )

        blank_section_errors = ReadingNoteProcessor._validate_spanish_study_aid(
            valid.replace(
                "The learner connected one useful Spanish contrast.",
                "",
            )
        )
        self.assertIn("put content under every required heading", blank_section_errors)

        bad_correction_errors = ReadingNoteProcessor._validate_spanish_study_aid(
            valid.replace(
                "No transcript-supported correction was identified.",
                "- yo Lego -> yo llego",
            )
        )
        self.assertIn(
            "format every correction list item as attempt -> correction -> reason",
            bad_correction_errors,
        )

    def test_spanish_structured_review_anchors_roles_and_uncertainty(self):
        transcript = """“I am trying to understand the difference between llegas and bare.”
Assistant: Llegar means to arrive; ir means to go.
“I don't know relajante or divertido.”
Assistant: Relajante means relaxing and divertido means fun.
“I don't remember al or lugar, and I don't know así que.”
Assistant: Al means to the, lugar means place, and así que means so.
“yo Lego a mi casa”
Assistant: Yo llego a mi casa.
“I was guessing that llegar means to arrive.”
Assistant: That guess was correct."""
        data = {
            "intended_meaning": "The learner wanted to say they arrive home and compare going with arriving.",
            "natural_spanish": "Llego a casa.",
            "english": "I arrive home.",
            "main_distinction": (
                "Ir means to go and llegar means to arrive. Llegas is the ordinary present form; "
                "llegues is used for a future arrival after cuando. The heard form bare remains unclear."
            ),
            "main_evidence_id": "U1",
            "learner_produced": [
                {"evidence_id": "L4", "note": "An ASR-like attempt at llego."}
            ],
            "coach_supplied": [
                {
                    "evidence_id": "C1",
                    "note": "The coach supplied the core contrast.",
                }
            ],
            "corrections": [
                {
                    "evidence_id": "L4",
                    "correction": "Llego a casa.",
                    "reason": "Use llego for I arrive; a casa is the natural destination phrase.",
                }
            ],
            "stopped_items": [
                {
                    "item": "bare",
                    "source_form": "bare",
                    "meaning": "an unclear transcription that should be checked against the audio",
                    "uncertainty_id": "U1",
                },
                {
                    "item": "relajante",
                    "source_form": "relajante",
                    "meaning": "relaxing",
                    "uncertainty_id": "U2",
                },
                {
                    "item": "divertido",
                    "source_form": "divertido",
                    "meaning": "fun",
                    "uncertainty_id": "U2",
                },
                {
                    "item": "al",
                    "source_form": "al",
                    "meaning": "to the; a + el",
                    "uncertainty_id": "U3",
                },
                {
                    "item": "lugar",
                    "source_form": "lugar",
                    "meaning": "place",
                    "uncertainty_id": "U3",
                },
                {
                    "item": "así que",
                    "source_form": "así que",
                    "meaning": "so or therefore",
                    "uncertainty_id": "U3",
                },
            ],
            "glue_items": [
                {
                    "item": "así que",
                    "meaning": "links a reason to a result",
                    "evidence_id": "C3",
                }
            ],
            "memory_connections": [],
            "understood": [],
            "needs_practice": [
                {
                    "claim": "Contrast llegas with llegues in a future cuando sentence.",
                    "evidence_id": "L1",
                },
                {
                    "claim": "Recall llegar without relying on a guess.",
                    "evidence_id": "L5",
                },
            ],
            "next_targets": [
                "Contrast Voy a casa with Llego a casa.",
                "Use cuando llegas and cuando llegues in context.",
                "Reuse así que in one natural reply.",
            ],
        }

        uncertainty_records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        evidence_catalog = ReadingNoteProcessor._spanish_evidence_catalog(
            transcript,
            uncertainty_records,
        )
        required_stops = sum(record["required_stops"] for record in uncertainty_records)
        response_format = ReadingNoteProcessor._spanish_structured_response_format(
            required_stops,
            catalog=evidence_catalog,
        )
        self.assertEqual(required_stops, 5)
        response_properties = response_format["json_schema"]["schema"]["properties"]
        stopped_schema = response_properties["stopped_items"]
        self.assertEqual(stopped_schema["type"], "object")
        self.assertEqual(stopped_schema["required"], ["U2", "U3"])
        self.assertEqual(stopped_schema["properties"]["U2"]["minItems"], 2)
        self.assertEqual(stopped_schema["properties"]["U2"]["maxItems"], 2)
        self.assertTrue(stopped_schema["properties"]["U2"]["uniqueItems"])
        self.assertEqual(stopped_schema["properties"]["U3"]["minItems"], 3)
        self.assertEqual(stopped_schema["properties"]["U3"]["maxItems"], 3)
        self.assertEqual(response_properties["main_evidence_id"]["enum"], ["U1"])
        self.assertEqual(
            response_properties["coach_supplied"]["items"]["properties"]["evidence_id"]["enum"],
            ["C1", "C2", "C3", "C4", "C5"],
        )
        self.assertNotIn(
            "minItems",
            SPANISH_STUDY_AID_RESPONSE_FORMAT["json_schema"]["schema"]["properties"]["stopped_items"],
        )
        grouped_data = json.loads(json.dumps(data, ensure_ascii=False))
        grouped_stops = {}
        for item in grouped_data["stopped_items"]:
            uncertainty_id = item.pop("uncertainty_id")
            grouped_stops.setdefault(uncertainty_id, []).append(item)
        grouped_data["stopped_items"] = grouped_stops
        self.assertEqual(
            ReadingNoteProcessor._normalize_spanish_study_aid_data(grouped_data),
            data,
        )
        self.assertEqual(
            ReadingNoteProcessor._validate_spanish_study_aid_data(
                data,
                transcript,
                uncertainty_records=uncertainty_records,
                evidence_catalog=evidence_catalog,
            ),
            [],
        )
        roles = ReadingNoteProcessor._spanish_role_evidence(transcript)
        materialized = ReadingNoteProcessor._materialize_spanish_study_aid(
            data,
            evidence_catalog,
        )
        summary = ReadingNoteProcessor._render_spanish_study_aid(
            materialized,
            roles_reliable=roles["reliable_roles"],
        )
        self.assertEqual(ReadingNoteProcessor._validate_spanish_study_aid(summary), [])
        self.assertIn("Ir means to go and llegar means to arrive", summary)
        self.assertIn("Llegas is the ordinary present form", summary)
        self.assertIn("**relajante**", summary)
        self.assertIn("**así que**", summary)
        self.assertIn("**bare**", summary)
        self.assertNotIn("Yo voy por la mañana", summary)
        self.assertNotIn("master", summary.casefold())

        wrong_coach = json.loads(json.dumps(data, ensure_ascii=False))
        wrong_coach["coach_supplied"][0]["evidence_id"] = "L1"
        wrong_coach_errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            wrong_coach,
            transcript,
        )
        self.assertTrue(any("coach-turn evidence ID" in error for error in wrong_coach_errors))

        overclaim = json.loads(json.dumps(data, ensure_ascii=False))
        overclaim["understood"] = [
            {
                "claim": "I can correctly state the structure now.",
                "evidence_id": "L4",
            }
        ]
        overclaim_errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            overclaim,
            transcript,
        )
        self.assertTrue(
            any("unsupported ability claim" in error for error in overclaim_errors)
        )

    def test_spanish_structured_review_requires_every_confusion_turn(self):
        transcript = """“I don't know relajante.”
Assistant: Relajante means relaxing.
“I don't remember así que.”
Assistant: Así que means so."""
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "relajante",
                "source_form": "relajante",
                "meaning": "relaxing",
                "uncertainty_id": "U1",
            }
        ]
        data["needs_practice"] = []

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(data, transcript)

        self.assertTrue(any("uncertainty excerpts U2" in error for error in errors))

    def test_spanish_unresolved_uncertainty_cannot_be_marked_understood(self):
        transcript = (
            "User: I got it wrong; I don't know llegar.\n"
            "Assistant: Llegar means to arrive."
        )
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "llegar",
                "source_form": "llegar",
                "meaning": "to arrive",
                "uncertainty_id": "U1",
            }
        ]
        data["understood"] = [
            {
                "claim": "The learner understands llegar now.",
                "evidence_id": "L1",
            }
        ]
        data["needs_practice"] = []

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
        )

        self.assertTrue(any("explicit positive learner evidence" in error for error in errors))

    def test_spanish_understood_claim_is_tied_to_positive_concept(self):
        transcript = (
            "User: Now I understand llegar, but I still don't understand llegues.\n"
            "Assistant: Llegar is the infinitive; llegues is subjunctive."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "llegues",
                "source_form": "llegues",
                "meaning": "a subjunctive form of llegar",
                "uncertainty_id": "U1",
            }
        ]
        data["understood"] = [
            {
                "claim": "The learner now understands llegues.",
                "evidence_id": "L1",
            }
        ]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertTrue(any("exact concept" in error for error in errors))
        self.assertTrue(any("explicitly unresolved" in error for error in errors))

        data["understood"][0]["claim"] = "The learner now understands llegar."
        corrected_errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )
        self.assertFalse(any("exact concept" in error for error in corrected_errors))
        self.assertFalse(any("explicitly unresolved" in error for error in corrected_errors))

    def test_spanish_linked_alternatives_require_separate_stopped_items(self):
        transcript = (
            "User: I don't know relajante or divertido.\n"
            "Assistant: Relajante means relaxing and divertido means fun."
        )
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "relajante",
                "source_form": "relajante",
                "meaning": "relaxing",
                "uncertainty_id": "U1",
            }
        ]

        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertEqual(records[0]["required_stops"], 2)
        self.assertTrue(any("at least 2" in error and "U1" in error for error in errors))

        one_target_transcript = (
            "User: I don't know whether llegar is formal or just common.\n"
            "Assistant: Llegar means to arrive."
        )
        one_target_records = ReadingNoteProcessor._spanish_uncertainty_records(
            one_target_transcript
        )
        self.assertEqual(one_target_records[0]["required_stops"], 1)

    def test_spanish_stopped_item_candidates_are_tied_to_questioned_spans(self):
        transcript = (
            "User: I do not know relajante or divertido.\n"
            "Assistant: Relajante means relaxing and divertido means fun."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        candidates = records[0]["source_form_candidates"]

        self.assertIn("relajante", candidates)
        self.assertIn("divertido", candidates)
        self.assertNotIn("I", candidates)
        self.assertNotIn("know", candidates)

        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "relajante",
                "source_form": "I",
                "meaning": "relaxing",
                "uncertainty_id": "U1",
            },
            {
                "item": "divertido",
                "source_form": "know",
                "meaning": "fun",
                "uncertainty_id": "U1",
            },
        ]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertTrue(
            any("explicitly questioned exact heard or typed form" in error for error in errors)
        )

    def test_spanish_help_me_understand_creates_required_stopped_item(self):
        transcript = (
            "User: Help me understand llegar.\n"
            "Assistant: Llegar means to arrive."
        )

        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)

        self.assertEqual(records[0]["required_stops"], 1)
        self.assertEqual(records[0]["source_form_candidates"], ["llegar"])

        how_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand how llegar works.\n"
            "Assistant: Llegar means to arrive."
        )
        self.assertEqual(how_records[0]["required_stops"], 1)
        self.assertEqual(how_records[0]["source_form_candidates"], ["llegar"])

        how_to_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand how to use ser.\n"
            "Assistant: Use ser for identity or characteristics."
        )
        self.assertEqual(how_to_records[0]["required_stops"], 1)
        self.assertEqual(how_to_records[0]["source_form_candidates"], ["ser"])

        when_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand when to use ser.\n"
            "Assistant: Use ser for identity or characteristics."
        )
        self.assertEqual(when_records[0]["required_stops"], 1)
        self.assertEqual(when_records[0]["source_form_candidates"], ["ser"])

        why_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand why llegues is used.\n"
            "Assistant: Llegues is a subjunctive form."
        )
        self.assertEqual(why_records[0]["required_stops"], 1)
        self.assertEqual(why_records[0]["source_form_candidates"], ["llegues"])

        multiword_when_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand when to use por que.\n"
            "Assistant: Here is how por que is used."
        )
        self.assertEqual(multiword_when_records[0]["required_stops"], 1)
        self.assertEqual(
            multiword_when_records[0]["source_form_candidates"],
            ["por que"],
        )

        multiword_why_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand why asi que is used.\n"
            "Assistant: Asi que means so."
        )
        self.assertEqual(multiword_why_records[0]["required_stops"], 1)
        self.assertEqual(
            multiword_why_records[0]["source_form_candidates"],
            ["asi que"],
        )

        generic_records = ReadingNoteProcessor._spanish_uncertainty_records(
            "User: Help me understand what I said about it and also say in English.\n"
            "Assistant: Here is the explanation in English."
        )
        self.assertEqual(generic_records[0]["required_stops"], 0)
        self.assertEqual(generic_records[0]["source_form_candidates"], [])

    def test_spanish_stopped_item_candidates_prioritize_late_target(self):
        preamble = " ".join(f"prefix{index}" for index in range(300))
        transcript = (
            f"User: {preamble}. I do not know relajante.\n"
            "Assistant: Relajante means relaxing."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)
        response_format = ReadingNoteProcessor._spanish_structured_response_format(
            1,
            catalog=catalog,
        )
        source_enum = response_format["json_schema"]["schema"]["properties"][
            "stopped_items"
        ]["properties"]["U1"]["items"]["properties"]["source_form"]["enum"]

        self.assertIn("relajante", source_enum)
        self.assertLessEqual(len(source_enum), 256)

    def test_spanish_multiword_unknown_cannot_fill_two_alternative_slots(self):
        transcript = (
            "User: I don't know tal vez or quizas.\n"
            "Assistant: Tal vez means perhaps and quizas means perhaps."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)

        self.assertEqual(records[0]["required_stops"], 2)
        self.assertEqual(records[0]["source_form_candidates"], ["tal vez", "quizas"])

        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "tal vez",
                "source_form": "tal vez",
                "meaning": "perhaps",
                "uncertainty_id": "U1",
            },
            {
                "item": "tal",
                "source_form": "tal",
                "meaning": "such",
                "uncertainty_id": "U1",
            },
        ]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertTrue(any("at least 2" in error for error in errors))

    def test_spanish_explicit_comparison_uses_only_the_compared_pair(self):
        transcript = (
            "User: I don't know whether it is voy or vamos. What's the difference "
            "between llegas and bare?\n"
            "Assistant: Llegas and llegues are forms of llegar."
        )

        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)

        self.assertEqual(records[0]["required_stops"], 2)
        self.assertEqual(records[0]["source_form_candidates"], ["llegas", "bare"])

    def test_spanish_semantic_guardrails_reject_mismatched_review(self):
        transcript = (
            "User: I don't know the difference between llegas and bare.\n"
            "Assistant: Llegas is from llegar; the other heard form is unclear."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
            distinction="Llegas means you arrive, while vamos means we go.",
        )
        data["natural_spanish"] = "No natural Spanish provided by the user."
        data["english"] = "N/A"
        data["stopped_items"] = [
            {
                "item": "llegas",
                "source_form": "llegas",
                "meaning": "you arrive",
                "uncertainty_id": "U1",
            },
            {
                "item": "vamos",
                "source_form": "bare",
                "meaning": "we go",
                "uncertainty_id": "U1",
            },
        ]
        data["next_targets"][0] = "Master the complete contrast."

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertTrue(any("useful natural_spanish" in error for error in errors))
        self.assertTrue(any("useful english" in error for error in errors))
        self.assertTrue(any("close, explicit form" in error for error in errors))
        self.assertTrue(any("including bare" in error for error in errors))
        self.assertTrue(any("not mastery" in error for error in errors))

        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)
        sanitized = ReadingNoteProcessor._sanitize_spanish_main_distinction(
            data,
            catalog,
        )
        self.assertNotEqual(sanitized, data)
        self.assertIn("llegas versus bare", sanitized["main_distinction"])
        self.assertIn("remains unresolved", sanitized["main_distinction"])
        sanitized_errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            sanitized,
            transcript,
            uncertainty_records=records,
            evidence_catalog=catalog,
        )
        self.assertFalse(any("including bare" in error for error in sanitized_errors))

    def test_spanish_corrected_stopped_item_must_appear_in_evidence(self):
        transcript = (
            "User: I don't know confinado.\n"
            "Assistant: The intended word is confiado."
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "confirmado",
                "source_form": "confinado",
                "meaning": "confirmed",
                "uncertainty_id": "U1",
            }
        ]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
            uncertainty_records=records,
        )

        self.assertFalse(any("close, explicit form" in error for error in errors))
        self.assertTrue(any("appears in learner or coach evidence" in error for error in errors))

        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)
        sanitized = ReadingNoteProcessor._sanitize_spanish_stopped_item_targets(
            data,
            catalog,
        )
        self.assertEqual(data["stopped_items"][0]["item"], "confirmado")
        self.assertEqual(sanitized["stopped_items"][0]["item"], "confinado")
        self.assertIn("Unresolved learner", sanitized["stopped_items"][0]["meaning"])
        self.assertTrue(
            any(
                "Verify the heard form confinado" in item["claim"]
                and item["evidence_id"] == "L1"
                for item in sanitized["needs_practice"]
            )
        )
        self.assertEqual(
            ReadingNoteProcessor._validate_spanish_study_aid_data(
                sanitized,
                transcript,
                uncertainty_records=records,
                evidence_catalog=catalog,
            ),
            [],
        )

        supported = json.loads(json.dumps(data))
        supported["stopped_items"][0]["item"] = "confiado"
        supported["stopped_items"][0]["meaning"] = "confident"
        supported_result = ReadingNoteProcessor._sanitize_spanish_stopped_item_targets(
            supported,
            catalog,
        )
        self.assertEqual(supported_result["stopped_items"][0]["item"], "confiado")
        self.assertEqual(supported_result["stopped_items"][0]["meaning"], "confident")

    def test_spanish_grouped_normalization_rejects_inner_uncertainty_id(self):
        grouped = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        grouped["stopped_items"] = {
            "U1": [
                {
                    "item": "relajante",
                    "source_form": "relajante",
                    "meaning": "relaxing",
                    "uncertainty_id": "U999",
                }
            ]
        }
        before = json.loads(json.dumps(grouped))

        normalized = ReadingNoteProcessor._normalize_spanish_study_aid_data(grouped)

        self.assertEqual(normalized, before)
        self.assertIsInstance(normalized["stopped_items"], dict)

    def test_spanish_role_parser_preserves_multiline_labelled_turns(self):
        transcript = """User: First learner line.
Second learner line.

Assistant: First coach line.
Second coach line."""

        roles = ReadingNoteProcessor._spanish_role_evidence(transcript)

        self.assertTrue(roles["reliable_roles"])
        self.assertEqual(
            roles["learner"],
            ["First learner line.\nSecond learner line."],
        )
        self.assertEqual(
            roles["coach"],
            ["First coach line.\nSecond coach line."],
        )

    def test_spanish_voice_parser_does_not_adopt_coach_quotation(self):
        transcript = """“I don't know llegues.”
“Llegues” means “when you arrive” in this sentence.
"Good question. Llegar means to arrive."
“Now I understand llegar.”
That is the right meaning.
Voice chat ended
7m 38s"""

        roles = ReadingNoteProcessor._spanish_role_evidence(transcript)

        self.assertTrue(roles["reliable_roles"])
        self.assertEqual(
            roles["learner"],
            ["I don't know llegues.", "Now I understand llegar."],
        )
        self.assertIn("“Llegues” means", roles["coach"][0])
        self.assertIn('"Good question.', roles["coach"][0])

    def test_spanish_voice_parser_fails_closed_on_wholly_quoted_coach_turn(self):
        transcript = """“I tried yo llego.”
“Yo llego a casa.”
“Can you explain that?”
It means I arrive home."""

        roles = ReadingNoteProcessor._spanish_role_evidence(transcript)

        self.assertFalse(roles["reliable_roles"])
        self.assertEqual(roles["learner"], [])
        self.assertEqual(roles["coach"], [])

    def test_spanish_summary_fails_closed_when_speakers_are_unlabelled(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-unlabelled-spanish",
        )

        with patch.object(processor, "_chat_completion") as completion:
            with self.assertRaisesRegex(
                ReadingNoteError,
                "does not preserve reliable learner and coach turns",
            ):
                processor._summarize_spanish_conversation(
                    "I do not know who said this. Llegar means to arrive."
                )

        completion.assert_not_called()

    def test_spanish_one_evidence_id_cannot_cover_multiple_uncertainty_turns(self):
        transcript = """User: I don't know relajante.
Assistant: Relajante means relaxing.
User: I don't know divertido.
Assistant: Divertido means fun."""
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "relajante",
                "source_form": "relajante",
                "meaning": "relaxing",
                "uncertainty_id": "U1",
            }
        ]
        data["needs_practice"].append(
            {
                "claim": "Recall divertido.",
                "evidence_id": "L1",
            }
        )

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
        )

        self.assertTrue(any("uncertainty excerpts U2" in error for error in errors))

    def test_spanish_short_source_form_uses_word_boundaries(self):
        transcript = """User: I don't know mirar.
Assistant: Mirar means to look."""
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "ir",
                "source_form": "ir",
                "meaning": "to go",
                "uncertainty_id": "U1",
            }
        ]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
        )

        self.assertFalse(ReadingNoteProcessor._spanish_phrase_in_text("ir", "mirar"))
        self.assertTrue(ReadingNoteProcessor._spanish_phrase_in_text("al", "No sé al final"))
        self.assertTrue(ReadingNoteProcessor._spanish_phrase_in_text("a", "Voy a casa"))
        self.assertFalse(ReadingNoteProcessor._spanish_phrase_in_text("a", "casa"))
        self.assertFalse(ReadingNoteProcessor._spanish_phrase_in_text("?", "No sé?"))
        self.assertTrue(any("exact heard or typed form" in error for error in errors))

    def test_spanish_uncertainty_selection_is_bounded_and_reports_overflow(self):
        transcript = "\n".join(
            line
            for index in range(20)
            for line in (
                f"User: I don't know palabra{index}.",
                f"Assistant: palabra{index} is a test item.",
            )
        )

        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        block = ReadingNoteProcessor._spanish_uncertainty_excerpt_block(
            transcript,
            records=records,
        )

        self.assertLessEqual(len(records), 12)
        self.assertLessEqual(sum(item["required_stops"] for item in records), 12)
        self.assertIn("additional uncertainty turn(s) were omitted", block)

    def test_spanish_evidence_catalog_is_utf8_bounded_and_keeps_uncertainty_pair(self):
        transcript = "\n".join(
            [
                *(
                    line
                    for index in range(80)
                    for line in (
                        f"User: ordinary learner turn {index} with español.",
                        f"Assistant: ordinary coach turn {index} with español.",
                    )
                ),
                "User: I don't know ñpalabra.",
                "Assistant: ñpalabra is the selected coach explanation.",
            ]
        )
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)

        block = ReadingNoteProcessor._spanish_evidence_catalog_block(
            catalog,
            max_chars=512,
        )

        self.assertLessEqual(len(block.encode("utf-8")), 512)
        self.assertIn("L81 (learner)", block)
        self.assertIn("C81 (coach)", block)

    def test_spanish_duplicate_uncertainty_turns_keep_distinct_learner_ids(self):
        transcript = """User: I don't know llegar.
Assistant: Llegar means to arrive.
User: I don't know llegar.
Assistant: Let us use llegar again."""
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)

        self.assertEqual(catalog["uncertainty"]["U1"]["learner_id"], "L1")
        self.assertEqual(catalog["uncertainty"]["U2"]["learner_id"], "L2")

    def test_spanish_main_evidence_uses_learner_id_when_no_uncertainty_exists(self):
        transcript = "User: Yo llego a casa.\nAssistant: Bien."
        data = valid_spanish_study_aid_data(learner_id="L1", coach_id="C1")
        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, [])

        self.assertEqual(
            ReadingNoteProcessor._validate_spanish_study_aid_data(
                data,
                transcript,
                uncertainty_records=[],
                evidence_catalog=catalog,
            ),
            [],
        )
        materialized = ReadingNoteProcessor._materialize_spanish_study_aid(
            data,
            catalog,
        )
        self.assertEqual(materialized["main_evidence_quote"], "Yo llego a casa.")

    def test_spanish_structured_review_enforces_total_word_budget(self):
        transcript = """User: I don't know llegar.
Assistant: Llegar means to arrive."""
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": "llegar",
                "source_form": "llegar",
                "meaning": "to arrive",
                "uncertainty_id": "U1",
            }
        ]
        data["memory_connections"] = ["memory " * 501]

        errors = ReadingNoteProcessor._validate_spanish_study_aid_data(
            data,
            transcript,
        )

        self.assertTrue(any("structured field values" in error for error in errors))

    def test_spanish_ten_stopped_items_render_with_one_quote_per_uncertainty_turn(self):
        transcript_lines = []
        for index in range(1, 6):
            transcript_lines.extend(
                (
                    f"User: I don't know palabra{index}a or palabra{index}b. "
                    + ("This learner uncertainty turn has additional context. " * 5),
                    f"Assistant: palabra{index}a and palabra{index}b are practice terms.",
                )
            )
        transcript = "\n".join(transcript_lines)
        records = ReadingNoteProcessor._spanish_uncertainty_records(transcript)
        catalog = ReadingNoteProcessor._spanish_evidence_catalog(transcript, records)
        data = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        data["stopped_items"] = [
            {
                "item": f"palabra{index}{suffix}",
                "source_form": f"palabra{index}{suffix}",
                "meaning": f"practice meaning {index}{suffix}",
                "uncertainty_id": f"U{index}",
            }
            for index in range(1, 6)
            for suffix in ("a", "b")
        ]
        original = json.loads(json.dumps(data, ensure_ascii=False))

        self.assertEqual(
            ReadingNoteProcessor._validate_spanish_study_aid_data(
                data,
                transcript,
                uncertainty_records=records,
                evidence_catalog=catalog,
            ),
            [],
        )
        materialized = ReadingNoteProcessor._materialize_spanish_study_aid(data, catalog)
        summary = ReadingNoteProcessor._render_spanish_study_aid(materialized)

        self.assertEqual(data, original)
        self.assertEqual(ReadingNoteProcessor._validate_spanish_study_aid(summary), [])
        self.assertLessEqual(len(summary.split()), 650)
        stopped_section = summary.split("## Words I Stopped On", 1)[1].split(
            "## Glue Words and Sentence Frames",
            1,
        )[0]
        self.assertEqual(stopped_section.count("evidence: “I don't know palabra"), 5)

    def test_spanish_python_validation_mirrors_schema_boundaries(self):
        transcript = """User: I don't know llegar.
Assistant: Llegar means to arrive."""
        base = valid_spanish_study_aid_data(
            learner_id="L1",
            coach_id="C1",
            main_id="U1",
        )
        base["stopped_items"] = [
            {
                "item": "llegar",
                "source_form": "llegar",
                "meaning": "to arrive",
                "uncertainty_id": "U1",
            }
        ]

        unexpected = json.loads(json.dumps(base, ensure_ascii=False))
        unexpected["invented_section"] = "not allowed"
        self.assertTrue(
            any(
                "unexpected top-level fields" in error
                for error in ReadingNoteProcessor._validate_spanish_study_aid_data(
                    unexpected,
                    transcript,
                )
            )
        )

        too_many = json.loads(json.dumps(base, ensure_ascii=False))
        too_many["learner_produced"] *= 5
        self.assertTrue(
            any(
                "at most 4" in error
                for error in ReadingNoteProcessor._validate_spanish_study_aid_data(
                    too_many,
                    transcript,
                )
            )
        )

        wrong_type = json.loads(json.dumps(base, ensure_ascii=False))
        wrong_type["learner_produced"][0]["note"] = 42
        self.assertTrue(
            any(
                "non-empty strings" in error
                for error in ReadingNoteProcessor._validate_spanish_study_aid_data(
                    wrong_type,
                    transcript,
                )
            )
        )

    def test_spanish_summary_rejects_two_invalid_drafts_and_preserves_previous_review(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-structure-failure",
        )
        session = self.store.complete_session("rosetta_stone", quantity=1)
        self.store.attach_spanish_conversation(
            session["session_id"],
            "User: Yo llego a casa.\nAssistant: Bien.",
        )
        previous_review = valid_spanish_review("Previously generated review that must survive.")
        self.store.set_study_summary(session["session_id"], previous_review)
        hidden_reasoning = "never expose repeated truncated reasoning"
        truncated_response = ReadingNoteProcessor._response_text(
            {
                "choices": [
                    {
                        "message": {
                            "content": '{"intended_meaning": "cut off',
                            "reasoning_content": hidden_reasoning,
                        },
                        "finish_reason": "length",
                    }
                ]
            }
        )

        def fake_chat_completion(
            _system_prompt,
            _user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "- Evidence."
            if max_tokens == 1000:
                return "- Audited evidence."
            return truncated_response

        processor._chat_completion = fake_chat_completion
        with self.assertRaisesRegex(ReadingNoteError, "valid Spanish study aid") as caught:
            processor.summarize_spanish_conversation(session["session_id"])

        self.assertIn("truncated at the output limit", str(caught.exception))
        self.assertIn("finish_reason=length", str(caught.exception))
        self.assertNotIn(hidden_reasoning, str(caught.exception))
        self.assertEqual(
            self.store.get_session(session["session_id"])["study_summary"],
            previous_review,
        )

    def test_spanish_summary_rejects_empty_reduction(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-empty-reduction",
        )
        processor._spanish_final_source_byte_limit = (
            lambda _header, _uncertainty_block="": 100
        )
        transcript = ("User: Estoy practicando Spanish.\nAssistant: Muy bien.\n" * 1200).strip()

        def fake_chat_completion(
            _system_prompt,
            _user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "Evidence. " * 80
            if max_tokens == 1000:
                return "Audited evidence. " * 80
            if max_tokens == 450:
                return ""
            return valid_spanish_study_aid_json(
                learner_id="L1",
                coach_id="C1",
            )

        processor._chat_completion = fake_chat_completion
        with self.assertRaisesRegex(ReadingNoteError, "empty Spanish evidence reduction"):
            processor._summarize_spanish_conversation(transcript)

    def test_spanish_source_limit_is_configurable_and_clamped(self):
        old_value = os.environ.get("CODEX_SPANISH_LM_SOURCE_CHARS")
        try:
            os.environ["CODEX_SPANISH_LM_SOURCE_CHARS"] = "500"
            low = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-low",
            )
            os.environ["CODEX_SPANISH_LM_SOURCE_CHARS"] = "999999"
            high = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-high",
            )
            os.environ["CODEX_SPANISH_LM_SOURCE_CHARS"] = "not-a-number"
            fallback = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio-fallback",
            )

            self.assertEqual(low.spanish_lm_source_chars, 4000)
            self.assertEqual(high.spanish_lm_source_chars, 12000)
            self.assertEqual(fallback.spanish_lm_source_chars, 12000)
        finally:
            if old_value is None:
                os.environ.pop("CODEX_SPANISH_LM_SOURCE_CHARS", None)
            else:
                os.environ["CODEX_SPANISH_LM_SOURCE_CHARS"] = old_value

    def test_spanish_context_limit_is_configurable_and_clamped(self):
        old_value = os.environ.get("CODEX_SPANISH_LM_CONTEXT_TOKENS")
        try:
            os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = "2000"
            low = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "context-low",
            )
            os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = "16384"
            configured = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "context-configured",
            )
            os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = "999999"
            high = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "context-high",
            )
            os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = "not-a-number"
            fallback = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "context-fallback",
            )

            self.assertEqual(low.spanish_lm_context_tokens, 8192)
            self.assertEqual(configured.spanish_lm_context_tokens, 16384)
            self.assertEqual(high.spanish_lm_context_tokens, 131072)
            self.assertEqual(
                fallback.spanish_lm_context_tokens,
                DEFAULT_SPANISH_LM_CONTEXT_TOKENS,
            )
            self.assertGreater(
                low._spanish_raw_chunk_byte_limit(
                    "Language: Spanish (Latin America)\n\n"
                ),
                512,
            )
        finally:
            if old_value is None:
                os.environ.pop("CODEX_SPANISH_LM_CONTEXT_TOKENS", None)
            else:
                os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = old_value

    def test_spanish_context_default_is_sixteen_thousand_tokens(self):
        old_value = os.environ.pop("CODEX_SPANISH_LM_CONTEXT_TOKENS", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "context-default",
            )
            self.assertEqual(processor.spanish_lm_context_tokens, 16384)
            self.assertEqual(
                processor.spanish_lm_context_tokens,
                DEFAULT_SPANISH_LM_CONTEXT_TOKENS,
            )
        finally:
            if old_value is not None:
                os.environ["CODEX_SPANISH_LM_CONTEXT_TOKENS"] = old_value

    def test_spanish_blank_visible_content_retries_and_accepts_choice_text(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-visible-retry",
        )
        processor.lm_model = "test-gemma"
        hidden_reasoning = "private first-pass reasoning must not become evidence"
        responses = [
            {
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "reasoning_content": hidden_reasoning,
                        },
                        "finish_reason": "length",
                    }
                ]
            },
            {
                "choices": [
                    {
                        "message": {"content": ""},
                        "text": "- Learner produced: Yo llego a casa.",
                        "finish_reason": "stop",
                    }
                ]
            },
            {
                "choices": [
                    {
                        "message": {
                            "content": "- Audited: Yo llego a casa is grammatical."
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
            {
                "choices": [
                    {
                        "message": {
                            "content": valid_spanish_study_aid_json(
                                learner_id="L1",
                                coach_id="C1",
                                distinction="Llegar means to arrive; ir means to go.",
                            )
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
        ]

        with patch.object(processor, "_request_json", side_effect=responses) as request_json:
            result = processor._summarize_spanish_conversation(
                "User: Yo llego a casa.\nAssistant: Llegar means to arrive."
            )

        self.assertIn("Llegar means to arrive", result)
        self.assertEqual(request_json.call_count, 4)
        payloads = [call.args[1] for call in request_json.call_args_list]
        self.assertTrue(
            all(payload["reasoning_effort"] == SPANISH_REASONING_EFFORT for payload in payloads)
        )
        self.assertTrue(
            all(payload["temperature"] == SPANISH_TEMPERATURE for payload in payloads)
        )
        self.assertEqual(payloads[0]["max_tokens"], SPANISH_EVIDENCE_MAX_TOKENS)
        self.assertEqual(payloads[1]["max_tokens"], SPANISH_EVIDENCE_MAX_TOKENS)
        self.assertNotIn(
            SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION,
            payloads[0]["messages"][0]["content"],
        )
        self.assertIn(
            SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION,
            payloads[1]["messages"][0]["content"],
        )
        self.assertEqual(
            payloads[0]["messages"][1]["content"],
            payloads[1]["messages"][1]["content"],
        )
        self.assertNotIn(hidden_reasoning, str(payloads[2:]))
        final_properties = payloads[-1]["response_format"]["json_schema"]["schema"][
            "properties"
        ]
        self.assertEqual(final_properties["main_evidence_id"]["enum"], ["L1"])
        self.assertNotIn(
            "enum",
            SPANISH_STUDY_AID_RESPONSE_FORMAT["json_schema"]["schema"]["properties"]["main_evidence_id"],
        )

    def test_spanish_repeated_blank_reports_sanitized_stage_diagnostics(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-visible-failure",
        )
        processor.lm_model = "test-gemma"
        hidden_reasoning = "never expose this private reasoning text"
        blank_response = {
            "choices": [
                {
                    "message": {
                        "content": "",
                        "reasoning_content": hidden_reasoning,
                    },
                    "finish_reason": "length",
                }
            ]
        }

        with patch.object(
            processor,
            "_request_json",
            side_effect=[blank_response, blank_response],
        ) as request_json:
            with self.assertRaises(ReadingNoteError) as caught:
                processor._summarize_spanish_conversation(
                    "User: Yo llego a casa.\nAssistant: Bien."
                )

        message = str(caught.exception)
        self.assertEqual(request_json.call_count, 2)
        self.assertIn("no Spanish conversation evidence after two attempts", message)
        self.assertIn("Spanish stage-1 evidence", message)
        self.assertIn("finish_reason=length", message)
        self.assertIn(
            f"message.reasoning_content=present({len(hidden_reasoning)} chars)",
            message,
        )
        self.assertNotIn(hidden_reasoning, message)

    def test_spanish_audit_uses_evidence_token_cap_for_admitted_raw_chunk(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-audit-budget-units",
        )
        processor.spanish_lm_context_tokens = DEFAULT_SPANISH_LM_CONTEXT_TOKENS
        transcript = (
            "User: Estoy practicando español.\nAssistant: Bien, seguimos.\n" * 180
        ).strip()
        evidence = "- Transcript-supported evidence sentence. " * 80
        calls = []

        def fake_chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            calls.append((system_prompt, user_prompt, max_tokens))
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return evidence
            if max_tokens == 1000:
                return "- Accuracy-audited evidence."
            return valid_spanish_study_aid_json(
                learner_id="L1",
            )

        processor._chat_completion = fake_chat_completion
        raw_byte_limit = processor._spanish_raw_chunk_byte_limit(
            "Language: Spanish (Latin America)\n\n"
        )

        self.assertLessEqual(len(transcript), processor.spanish_lm_source_chars)
        self.assertLessEqual(len(transcript.encode("utf-8")), raw_byte_limit)
        result = processor._summarize_spanish_conversation(transcript)

        self.assertIn("Estoy practicando español", result)
        audit_call = next(call for call in calls if call[2] == 1000)
        audit_prompt_bytes = len(f"{audit_call[0]}\n{audit_call[1]}".encode("utf-8"))
        adjusted_upper_bound = (
            audit_prompt_bytes
            - len(evidence.encode("utf-8"))
            + SPANISH_EVIDENCE_MAX_TOKENS
            + 1000
            + 256
        )
        self.assertLessEqual(
            adjusted_upper_bound,
            processor.spanish_lm_context_tokens,
        )

    def test_spanish_multibyte_source_requests_fit_eight_thousand_token_override(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio-budget",
        )
        context_budget = 8192
        processor.spanish_lm_context_tokens = context_budget
        calls = []

        def fake_chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=1400,
            response_format=None,
            temperature=0.2,
            reasoning_effort=None,
        ):
            calls.append((system_prompt, user_prompt, max_tokens))
            if max_tokens == SPANISH_EVIDENCE_MAX_TOKENS:
                return "- Chunk evidence with an exact quote."
            if max_tokens == 1000:
                return "- Accuracy-audited chunk evidence."
            if max_tokens == 450:
                return "- Reduced audited evidence."
            return valid_spanish_study_aid_json(
                learner_id="L1",
            )

        processor._chat_completion = fake_chat_completion
        transcript = (
            "User: \U0001f600\u00f1 learner and coach transcript evidence.\n"
            "Assistant: Bien, seguimos.\n" * 450
        ).strip()
        result = processor._summarize_spanish_conversation(transcript)
        evidence_calls = [
            call for call in calls if call[2] == SPANISH_EVIDENCE_MAX_TOKENS
        ]
        audit_calls = [call for call in calls if call[2] == 1000]
        raw_byte_limit = processor._spanish_raw_chunk_byte_limit(
            "Language: Spanish (Latin America)\n\n"
        )

        self.assertIn("learner and coach transcript evidence", result)
        self.assertGreater(len(evidence_calls), 1)
        self.assertEqual(len(evidence_calls), len(audit_calls))
        for system_prompt, user_prompt, max_tokens in evidence_calls:
            raw_chunk = user_prompt.split("Transcript chunk ", 1)[1]
            raw_chunk = raw_chunk.split(":\n", 1)[1].rsplit("\n\nReturn compact", 1)[0]
            self.assertLessEqual(len(raw_chunk), processor.spanish_lm_source_chars)
            self.assertLessEqual(len(raw_chunk.encode("utf-8")), raw_byte_limit)
            self.assertLessEqual(
                len(f"{system_prompt}\n{user_prompt}".encode("utf-8"))
                + max_tokens
                + 256,
                context_budget,
            )
            retry_system_prompt = (
                f"{system_prompt}\n\n{SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION}"
            )
            self.assertLessEqual(
                len(f"{retry_system_prompt}\n{user_prompt}".encode("utf-8"))
                + max_tokens
                + 256,
                context_budget,
            )
        for _system_prompt, user_prompt, _max_tokens in audit_calls:
            raw_chunk = user_prompt.split("for cross-check:\n", 1)[1]
            raw_chunk = raw_chunk.split("\n\nStage-1 evidence ledger", 1)[0]
            self.assertLessEqual(len(raw_chunk.encode("utf-8")), raw_byte_limit)
        final_call = next(
            call for call in calls if call[2] == SPANISH_FINAL_MAX_TOKENS
        )
        for system_prompt, user_prompt, max_tokens in audit_calls + [final_call]:
            retry_system_prompt = (
                f"{system_prompt}\n\n{SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION}"
            )
            self.assertLessEqual(
                len(f"{retry_system_prompt}\n{user_prompt}".encode("utf-8"))
                + max_tokens
                + 256,
                context_budget,
            )

    def test_missing_cuda_runtime_falls_back_to_cpu(self):
        old_device = os.environ.pop("CODEX_WHISPER_DEVICE", None)
        try:
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
            session = self.store.start_session("kindle", {"book_title": "Fallback Test"})
            audio_path = Path(self.temp_dir.name) / "voice.webm"
            audio_path.write_bytes(b"test audio")
            note = self.store.add_audio_note(
                session["session_id"],
                str(audio_path),
                mime_type="audio/webm",
            )

            class MissingCudaModel:
                def transcribe(self, *_args, **_kwargs):
                    raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")

            class CpuModel:
                def transcribe(self, *_args, **_kwargs):
                    return [SimpleNamespace(text=" CPU transcription works. ")], {}

            calls = []

            def fake_model(force_cpu=False):
                calls.append(force_cpu)
                return CpuModel() if force_cpu else MissingCudaModel()

            processor._get_whisper_model = fake_model
            result = processor.transcribe(note["note_id"])
            self.assertEqual(result["text"], "CPU transcription works.")
            self.assertEqual(calls, [False, True])
        finally:
            if old_device is not None:
                os.environ["CODEX_WHISPER_DEVICE"] = old_device

    def test_ffmpeg_trimmed_audio_is_used_for_transcription(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        processor.ffmpeg_path = "ffmpeg"
        session = self.store.start_session("kindle", {"book_title": "Trim Test"})
        audio_path = Path(self.temp_dir.name) / "voice.webm"
        audio_path.write_bytes(b"original audio")
        note = self.store.add_audio_note(
            session["session_id"],
            str(audio_path),
            mime_type="audio/webm",
        )
        transcribed_paths = []

        class TrimAwareModel:
            def transcribe(self, path, **_kwargs):
                transcribed_paths.append(Path(path))
                return [SimpleNamespace(text=" trimmed transcript ")], {}

        def fake_run(command, **_kwargs):
            Path(command[-1]).write_bytes(b"trimmed audio")
            return SimpleNamespace(returncode=0, stderr="")

        processor._get_whisper_model = lambda force_cpu=False: TrimAwareModel()
        with patch("reading_notes.subprocess.run", fake_run):
            result = processor.transcribe(note["note_id"])

        self.assertEqual(result["text"], "trimmed transcript")
        self.assertEqual(transcribed_paths[0].name, "voice.trimmed.wav")
        updated = self.store.get_note(note["note_id"])
        self.assertEqual(updated["status"], "transcribed")
        self.assertEqual(updated["details"]["ffmpeg_trim"], "applied")
        self.assertEqual(updated["details"]["trimmed_audio_file"], "voice.trimmed.wav")

    def test_ffmpeg_trim_failure_falls_back_to_original_audio(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        processor.ffmpeg_path = "ffmpeg"
        session = self.store.start_session("kindle", {"book_title": "Trim Fallback Test"})
        audio_path = Path(self.temp_dir.name) / "voice.webm"
        audio_path.write_bytes(b"original audio")
        note = self.store.add_audio_note(
            session["session_id"],
            str(audio_path),
            mime_type="audio/webm",
        )
        transcribed_paths = []

        class OriginalAudioModel:
            def transcribe(self, path, **_kwargs):
                transcribed_paths.append(Path(path))
                return [SimpleNamespace(text=" original transcript ")], {}

        def fake_run(_command, **_kwargs):
            raise subprocess.CalledProcessError(1, "ffmpeg", stderr="ffmpeg test failure")

        processor._get_whisper_model = lambda force_cpu=False: OriginalAudioModel()
        with patch("reading_notes.subprocess.run", fake_run):
            result = processor.transcribe(note["note_id"])

        self.assertEqual(result["text"], "original transcript")
        self.assertEqual(transcribed_paths[0], audio_path)
        updated = self.store.get_note(note["note_id"])
        self.assertEqual(updated["status"], "transcribed")
        self.assertEqual(updated["details"]["ffmpeg_trim"], "failed")
        self.assertIn("ffmpeg test failure", updated["details"]["ffmpeg_error"])

    def test_failed_transcription_records_retryable_error(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.start_session("kindle", {"book_title": "Failure Test"})
        audio_path = Path(self.temp_dir.name) / "voice.webm"
        audio_path.write_bytes(b"test audio")
        note = self.store.add_audio_note(
            session["session_id"],
            str(audio_path),
            mime_type="audio/webm",
        )

        class BrokenModel:
            def transcribe(self, *_args, **_kwargs):
                raise RuntimeError("unsupported audio format")

        processor._get_whisper_model = lambda force_cpu=False: BrokenModel()
        with self.assertRaises(ReadingNoteError):
            processor.transcribe(note["note_id"])
        updated = self.store.get_note(note["note_id"])
        self.assertEqual(updated["status"], "transcription_failed")
        self.assertIn("unsupported audio format", updated["details"]["transcription_error"])

    def test_long_routine_notes_are_chunked_before_local_summary(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.start_session(
            "khan_academy",
            {"current_position": "Algebra 2 transformations"},
        )
        completed = self.store.complete_session(
            "khan_academy",
            session["session_id"],
            quantity=1,
            study_notes="\n\n".join(f"Detailed study paragraph {index} " + "x" * 500 for index in range(30)),
        )
        calls = []

        def fake_completion(system_prompt, user_prompt, max_tokens=1400):
            calls.append((system_prompt, user_prompt, max_tokens))
            return f"chunk summary {len(calls)}"

        processor._chat_completion = fake_completion
        result = processor.summarize_routine(completed["session_id"])
        self.assertGreater(len(calls), 1)
        self.assertEqual(result["summary"], f"chunk summary {len(calls)}")
        self.assertIn("chunk summary", self.store.get_session(completed["session_id"])["study_summary"])

    def test_reading_summary_answers_questions_with_pdf_context(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.start_session(
            "kindle",
            {
                "book_title": "Thinking Test",
                "start_position": "Page 5",
                "reading_author": "Example Author",
            },
        )
        self.store.add_text_note(
            session["session_id"],
            "I think the premise depends on stationarity, but I may be mixing that up. Why?",
        )
        calls = []

        def fake_completion(system_prompt, user_prompt, max_tokens=1400):
            calls.append((system_prompt, user_prompt, max_tokens))
            return (
                "Indexes:[[Quantitative Finance]]\n"
                "Tags:[[Stationarity]][[Mean Reversion]]\n\n"
                "## Backbone\n\nStationarity is a foundation for the strategy.\n\n"
                "## Questions Answered\n\nStationarity means stable statistical behavior.\n\n"
                "## Correction Log\n\nNo source-confirmed correction was needed."
            )

        processor._chat_completion = fake_completion
        result = processor.summarize(
            session["session_id"],
            {
                "reading_section_title": "Preface",
                "reading_source_pages": [5],
                "reading_source_excerpt": "[PDF page 5]\nThe strategy assumes a stationary spread.",
            },
        )

        self.assertIn("importance-based chunking", calls[0][0])
        self.assertIn("Create a faithful learning record", calls[0][0])
        self.assertIn("Questions Answered", calls[0][0])
        self.assertIn("Questions Still Open", calls[0][0])
        self.assertIn("Correction Log", calls[0][0])
        self.assertIn("generic filler", calls[0][0])
        self.assertIn("Tags:[[Specific Concept]]", calls[0][0])
        self.assertIn("I may be mixing that up", calls[0][1])
        self.assertIn("Section: Preface", calls[0][1])
        self.assertIn("SOURCE-PAGE CONTEXT", calls[0][1])
        self.assertIn("READER TRANSCRIPT", calls[0][1])
        self.assertIn("Money Man", calls[0][1])
        self.assertIn("The strategy assumes a stationary spread", calls[0][1])
        self.assertIn("Questions Answered", result["summary"])

    def test_long_reading_transcript_is_chunked_for_local_summary(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.start_session(
            "kindle",
            {"book_title": "Long Reading", "start_position": "Page 1"},
        )
        for index in range(12):
            self.store.add_text_note(
                session["session_id"],
                f"Dictated reading segment {index}. " + "detail " * 900,
            )
        calls = []

        def fake_completion(system_prompt, user_prompt, max_tokens=1400):
            calls.append((system_prompt, user_prompt, max_tokens))
            return f"compact extract {len(calls)}"

        processor._chat_completion = fake_completion
        result = processor.summarize(session["session_id"])

        self.assertGreater(len(calls), 2)
        self.assertEqual(result["summary"], f"compact extract {len(calls)}")
        self.assertTrue(any("READER TRANSCRIPT CHUNK" in user_prompt for _, user_prompt, _ in calls))
        self.assertLessEqual(max(len(user_prompt) for _, user_prompt, _ in calls), 8400)

    def test_reading_summary_without_page_context_keeps_corrections_uncertain(self):
        processor = ReadingNoteProcessor(
            self.store,
            audio_dir=Path(self.temp_dir.name) / "audio",
        )
        session = self.store.start_session(
            "kindle",
            {"book_title": "Unclear Terms", "start_position": "Chapter 1"},
        )
        self.store.add_text_note(
            session["session_id"],
            "I heard common filter, but I do not know whether that is the actual term.",
        )
        calls = []

        def fake_completion(system_prompt, user_prompt, max_tokens=1400):
            calls.append((system_prompt, user_prompt, max_tokens))
            return (
                "Indexes:[[Learning System]]\n"
                "Tags:[[Uncertain Terminology]]\n\n"
                "## Possible Misunderstandings or Uncertain Terms\n\n"
                "Common filter remains uncertain because source context was unavailable."
            )

        processor._chat_completion = fake_completion
        result = processor.summarize(session["session_id"])

        self.assertIn("Without source confirmation, keep the term uncertain", calls[0][0])
        self.assertIn("SOURCE-PAGE CONTEXT:\nUnavailable", calls[0][1])
        self.assertIn("do not guess transcription corrections", calls[0][1].lower())
        self.assertIn("remains uncertain", result["summary"])

    def test_default_pause_trim_restarts_after_silence(self):
        with patch.dict(os.environ, {"CODEX_AUDIO_TRIM_FILTER": ""}):
            processor = ReadingNoteProcessor(
                self.store,
                audio_dir=Path(self.temp_dir.name) / "audio",
            )
        self.assertIn("stop_periods=-1", processor.trim_filter)
        self.assertIn("stop_silence=0.3", processor.trim_filter)

    @staticmethod
    def file_hash(path):
        if not path.exists():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
