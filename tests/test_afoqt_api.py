import hashlib
import importlib
import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def valid_spanish_review(detail):
    return f"""## What I Was Trying to Say

{detail}

## Main Distinction

The audited contrast is stated here.

## What I Produced vs. What the Coach Supplied

Learner and coach language are kept separate.

## Corrections Worth Remembering

No transcript-supported correction was identified.

## Words I Stopped On

Only transcript-supported words appear here.

## Glue Words and Sentence Frames

One useful sentence frame appears here.

## Memory Connections

Use a defensible situational link.

## Current Learning Status

The contrast still needs practice.

## Next Conversation

1. Reuse the contrast once.
2. Add one glue word.
3. Ask for an English repair if needed."""


def valid_spanish_study_aid_json(
    learner_id,
    coach_id=None,
    main_id=None,
    detail="The learner connected one useful Spanish contrast.",
):
    main_id = main_id or learner_id
    data = {
        "intended_meaning": detail,
        "natural_spanish": "Llego a casa.",
        "english": "I arrive home.",
        "main_distinction": "Llegar means to arrive; ir means to go.",
        "main_evidence_id": main_id,
        "learner_produced": [
            {"evidence_id": learner_id, "note": "Exact learner language."}
        ],
        "coach_supplied": (
            [{"evidence_id": coach_id, "note": "Exact coach language."}]
            if coach_id
            else []
        ),
        "corrections": [],
        "stopped_items": [],
        "glue_items": [],
        "memory_connections": [],
        "understood": [],
        "needs_practice": [
            {"claim": "Reuse the contrast in context.", "evidence_id": learner_id}
        ],
        "next_targets": [
            "Reuse llegar once.",
            "Contrast llegar with ir.",
            "Ask for an English repair if needed.",
        ],
    }
    return json.dumps(data, ensure_ascii=False)


class AfoqtApiTests(unittest.TestCase):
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
        cls.old_activity_db = os.environ.get("CODEX_ACTIVITY_DB")
        cls.old_progress_file = os.environ.get("CODEX_PROGRESS_FILE")
        cls.old_health_token_file = os.environ.get("CODEX_HEALTH_TOKEN_FILE")
        cls.old_obsidian_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        os.environ["CODEX_ACTIVITY_DB"] = str(Path(cls.temp_dir.name) / "activity.db")
        os.environ["CODEX_PROGRESS_FILE"] = str(Path(cls.temp_dir.name) / "progress.json")
        os.environ["CODEX_HEALTH_TOKEN_FILE"] = str(Path(cls.temp_dir.name) / "health_tokens.json")
        test_vault = Path(cls.temp_dir.name) / "obsidian-vault"
        test_vault.mkdir()
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(test_vault)
        cls.progress_path = Path(os.environ["CODEX_PROGRESS_FILE"])
        if "web_app" in sys.modules:
            cls.web_app = importlib.reload(sys.modules["web_app"])
        else:
            cls.web_app = importlib.import_module("web_app")
        cls.progress_hash = cls.file_hash(cls.progress_path)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.web_app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        if cls.old_activity_db is None:
            os.environ.pop("CODEX_ACTIVITY_DB", None)
        else:
            os.environ["CODEX_ACTIVITY_DB"] = cls.old_activity_db
        if cls.old_obsidian_vault is None:
            os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
        else:
            os.environ["CODEX_OBSIDIAN_VAULT"] = cls.old_obsidian_vault
        if cls.old_progress_file is None:
            os.environ.pop("CODEX_PROGRESS_FILE", None)
        else:
            os.environ["CODEX_PROGRESS_FILE"] = cls.old_progress_file
        if cls.old_health_token_file is None:
            os.environ.pop("CODEX_HEALTH_TOKEN_FILE", None)
        else:
            os.environ["CODEX_HEALTH_TOKEN_FILE"] = cls.old_health_token_file
        cls.temp_dir.cleanup()
        for path, original_hash in cls.live_data_hashes.items():
            if cls.file_hash(path) != original_hash:
                raise AssertionError(f"AFOQT API tests modified live {path}")

    def test_questions_endpoint_hides_answer_key(self):
        payload = self.get_json("/api/afoqt/verbal-analogies/questions")
        self.assertEqual(payload["section_format"]["question_count"], 25)
        self.assertEqual(payload["section_format"]["minutes"], 8)
        self.assertEqual(len(payload["questions"]), 250)
        self.assertEqual(payload["official_question_ids"], [])
        self.assertNotIn("correct_choice", payload["questions"][0])
        self.assertIn("diagnostics", payload)
        self.assertIn("relationship_diagnostics", payload)
        self.assertEqual(len(payload["relationship_choices"]), 12)
        self.assertEqual(payload["deck_coverage"]["total_words"], len(self.web_app.SESSION.vocab.entries))
        self.assertGreater(payload["deck_coverage"]["represented_words"], 0)
        self.assertEqual(
            payload["candidate_summary"]["candidate_records"],
            len(json.loads(Path("data/vocab_analogy_candidates.json").read_text(encoding="utf-8"))),
        )
        self.assertEqual(payload["candidate_summary"]["verified_candidates"], 200)
        self.assertGreaterEqual(payload["candidate_summary"]["candidate_coverage"], 600)
        self.assertEqual(len(payload["targeted_question_ids"]), 10)
        self.assertEqual(len(set(payload["targeted_question_ids"])), 10)
        self.assertGreater(payload["deck_coverage"]["synonym_covered_words"], 0)
        self.assertGreater(payload["deck_coverage"]["antonym_covered_words"], 0)

    def test_all_application_routes_render_the_shared_shell(self):
        for path in ("/", "/vocab", "/gre", "/gre/text-completion", "/gre/quant", "/gre/writing", "/afoqt", "/afoqt/verbal-analogies", "/afoqt/word-knowledge", "/afoqt/reading-comprehension", "/afoqt/official-samples", "/certifications", "/certifications/aws-devops", "/certifications/terraform", "/certifications/pmp", "/math", "/logs", "/factorization", "/transformations", "/roots", "/daily", "/health", "/reading", "/miner", "/stats"):
            with self.subTest(path=path):
                with urlopen(f"{self.base_url}{path}", timeout=5) as response:
                    body = response.read().decode("utf-8")
                self.assertEqual(response.status, 200)
                self.assertIn('id="app"', body)

    def test_vocabulary_answer_token_blocks_duplicate_submit(self):
        state = self.web_app.SESSION.start("definition")
        token = state["question"]["token"]
        answer = self.web_app.SESSION.current_question.correct_answer
        before_total = self.web_app.SESSION.progress["total_questions_answered"]

        first = self.web_app.SESSION.answer(answer, question_token=token)
        after_first_total = self.web_app.SESSION.progress["total_questions_answered"]
        duplicate = self.web_app.SESSION.answer(answer, question_token=token)

        self.assertEqual(after_first_total, before_total + 1)
        self.assertTrue(duplicate["stale_answer"])
        self.assertEqual(self.web_app.SESSION.progress["total_questions_answered"], after_first_total)
        self.assertEqual(duplicate["round_answered"], first["round_answered"])

    def test_vocabulary_roots_api_tracks_separate_activity_only(self):
        progress_hash = self.file_hash(self.progress_path)
        payload = self.get_json("/api/roots/questions")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["summary"]["curated_root_groups"], 8)
        self.assertEqual(payload["summary"]["question_count"], 32)
        self.assertEqual(len(payload["study_question_ids"]), 12)
        self.assertNotIn("correct_choice", payload["questions"][0])
        question = self.web_app.VOCAB_BUILDER_ROOT_BANK.get(payload["questions"][0]["id"])
        result = self.post_json(
            "/api/roots/answer",
            {
                "question_id": question["id"],
                "answer": question["correct_choice"],
                "mode": "study",
                "response_seconds": 3,
            },
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["correct"])
        self.assertEqual(result["curation_status"], "curated_original")
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)
        summary = self.get_json("/api/hub/stats")
        self.assertEqual(summary["by_module"]["roots"]["answered"], 1)

    def test_imported_gre_and_certification_routes_are_explicitly_unavailable(self):
        progress_hash = self.file_hash(self.progress_path)
        verbal = self.get_json("/api/gre/text-completion/questions")
        self.assertFalse(verbal["available"])
        self.assertEqual(verbal["question_count"], 0)
        self.assertEqual(verbal["questions"], [])
        self.assertIn("not included", verbal["unavailable_reason"])

        certification = self.get_json("/api/certifications/terraform/questions")
        self.assertFalse(certification["available"])
        self.assertEqual(certification["question_count"], 0)
        self.assertEqual(certification["questions"], [])

        writing = self.get_json("/api/gre/writing/prompts")
        self.assertFalse(writing["available"])
        self.assertEqual(writing["question_count"], 0)
        self.assertEqual(writing["prompts"], [])

        result = self.post_json(
            "/api/imported-practice/answer",
            {
                "section_key": "gre_verbal",
                "question_id": "not-present",
                "answers": ["A"],
                "mode": "study",
                "response_seconds": 4,
            },
        )
        self.assertFalse(result["ok"])
        self.assertFalse(result["available"])
        self.assertIn("not included", result["message"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_daily_operations_api_does_not_change_vocabulary_progress(self):
        progress_hash = self.file_hash(self.progress_path)
        dashboard = self.get_json("/api/daily")
        self.assertEqual(
            [item["key"] for item in dashboard["routines"]],
            ["kindle", "khan_academy", "codechef", "rosetta_stone", "duolingo"],
        )
        started = self.post_json(
            "/api/daily/start",
            {"routine_key": "codechef"},
        )
        self.assertTrue(started["ok"])
        completed = self.post_json(
            "/api/daily/complete",
            {
                "routine_key": "codechef",
                "session_id": started["session"]["session_id"],
                "quantity": 1,
            },
        )
        self.assertTrue(completed["ok"])
        codechef = next(
            item for item in completed["dashboard"]["routines"] if item["key"] == "codechef"
        )
        self.assertTrue(codechef["today_complete"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_daily_payload_includes_existing_word_game_plan(self):
        progress_hash = self.file_hash(self.progress_path)
        dashboard = self.get_json("/api/daily")
        self.assertIn("word_game", dashboard)
        self.assertIn("health", dashboard)
        self.assertEqual(dashboard["word_game"]["daily_goal"], 120)
        self.assertEqual(dashboard["today"]["total"], 7)
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_rosetta_active_session_keeps_spanish_voice_locked(self):
        progress_hash = self.file_hash(self.progress_path)
        started = self.post_json(
            "/api/daily/start",
            {"routine_key": "rosetta_stone", "details": {}},
        )
        session_id = started["session"]["session_id"]
        try:
            self.assertTrue(started["ok"])
            self.assertIsNone(started["dashboard"]["spanish_session"])
            blocked = self.post_json(
                "/api/daily/spanish-conversation",
                {
                    "session_id": session_id,
                    "transcript": "User: Esta conversación todavía no debe guardarse.",
                },
            )
            self.assertFalse(blocked["ok"])
            self.assertIn("Finish Rosetta", blocked["message"])
        finally:
            self.post_json("/api/daily/cancel", {"session_id": session_id})
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_rosetta_focus_api_records_only_local_active_time(self):
        progress_hash = self.file_hash(self.progress_path)
        result = self.post_json(
            "/api/daily/rosetta-focus",
            {
                "local_date": date.today().isoformat(),
                "focused_seconds": 120,
            },
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["focus"]["focused_minutes"], 2)
        self.assertFalse(result["focus"]["daily_complete"])
        self.assertFalse(result["focus"]["lesson_completion_inspected"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

        extension_request = Request(
            f"{self.base_url}/api/daily/rosetta-focus",
            data=json.dumps(
                {
                    "local_date": date.today().isoformat(),
                    "focused_seconds": 130,
                }
            ).encode("utf-8"),
            headers={
                "Content-Type": "text/plain",
                "Origin": "chrome-extension://abcdefghijklmnopabcdefghijklmnop",
            },
            method="POST",
        )
        with urlopen(extension_request, timeout=5) as extension_response:
            extension_payload = json.loads(extension_response.read().decode("utf-8"))
        self.assertTrue(extension_payload["ok"])
        self.assertEqual(extension_payload["focus"]["focused_seconds"], 130)

        blocked_request = Request(
            f"{self.base_url}/api/daily/rosetta-focus",
            data=json.dumps(
                {
                    "local_date": date.today().isoformat(),
                    "focused_seconds": 1800,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "text/plain", "Origin": "https://example.com"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as blocked:
            urlopen(blocked_request, timeout=5)
        self.assertEqual(blocked.exception.code, 403)
        blocked_payload = json.loads(blocked.exception.read().decode("utf-8"))
        self.assertFalse(blocked_payload["ok"])

        stale = self.post_json(
            "/api/daily/rosetta-focus",
            {
                "local_date": "2000-01-01",
                "focused_seconds": 1800,
            },
        )
        self.assertFalse(stale["ok"])
        self.assertIn("today or yesterday", stale["message"])

    def test_spanish_conversation_api_attaches_after_rosetta_completion(self):
        progress_hash = self.file_hash(self.progress_path)
        focused = self.post_json(
            "/api/daily/rosetta-focus",
            {
                "local_date": date.today().isoformat(),
                "focused_seconds": 30 * 60,
            },
        )
        session_id = focused["focus"]["session_id"]
        transcript = (
            "Assistant: ¿Qué haces hoy?\n"
            "User: Yo trabajo y después estudio español.\n"
            "Assistant: Perfecto."
        )
        original_chat_completion = self.web_app.READING_NOTES._chat_completion
        original_share_fetch = self.web_app.READING_NOTES.shared_chat_importer.fetch

        def fake_spanish_review(*_args, **kwargs):
            if kwargs.get("response_format"):
                return valid_spanish_study_aid_json(
                    learner_id="L1",
                    coach_id="C1",
                    detail="The learner discussed today's plans.",
                )
            return "Transcript-supported Spanish evidence."

        self.web_app.READING_NOTES._chat_completion = fake_spanish_review
        self.web_app.READING_NOTES.shared_chat_importer.fetch = lambda *_args, **_kwargs: (
            (_ for _ in ()).throw(AssertionError("Spanish paste must not fetch a share page."))
        )
        try:
            saved = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": transcript},
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            self.web_app.READING_NOTES.shared_chat_importer.fetch = original_share_fetch

        self.assertTrue(saved["ok"])
        self.assertTrue(saved["transcript_added"])
        self.assertTrue(saved["summary_ok"])
        stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
        previous_summary = stored["study_summary"]
        previous_obsidian_path = stored["obsidian_path"]
        previous_note = Path(previous_obsidian_path)
        previous_note_hash = self.file_hash(previous_note)
        self.assertTrue(previous_note.is_file())
        self.assertEqual(stored["quantity"], 1)
        self.assertEqual(stored["study_notes"], transcript)
        self.assertTrue(saved["session"]["details"]["spanish_conversation"]["completed"])
        self.assertFalse(saved["session"]["details"]["spanish_conversation"]["review_pending"])
        self.assertTrue(saved["session"]["details"]["spanish_voice"]["completed"])
        self.assertEqual(
            saved["session"]["details"]["spanish_voice"]["completion_method"],
            "conversation_saved",
        )
        self.assertNotIn(
            "transcript_hashes",
            saved["session"]["details"]["spanish_conversation"],
        )
        self.assertNotIn("study_notes", saved["session"])
        self.assertNotIn("study_summary", saved["session"])
        self.assertEqual(
            saved["dashboard"]["spanish_session"]["session"]["session_id"],
            session_id,
        )
        spanish_status = saved["dashboard"]["spanish_session"]["session"]
        self.assertNotIn("study_notes", spanish_status)
        self.assertNotIn("study_summary", spanish_status)
        self.assertNotIn("obsidian_path", spanish_status)
        self.assertTrue(spanish_status["details"]["spanish_conversation"]["completed"])
        self.assertFalse(
            spanish_status["details"]["spanish_conversation"]["review_pending"]
        )
        rosetta = next(
            item for item in saved["dashboard"]["routines"] if item["key"] == "rosetta_stone"
        )
        self.assertEqual(rosetta["today_quantity"], 1)
        self.assertEqual(rosetta["focus_tracking"]["focused_seconds"], 30 * 60)
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

        original_export = self.web_app.READING_NOTES.export_spanish_conversation

        def duplicate_must_not_reprocess(*_args, **_kwargs):
            raise AssertionError("A duplicate transcript must not rerun Gemma or Obsidian export.")

        self.web_app.READING_NOTES._chat_completion = duplicate_must_not_reprocess
        self.web_app.READING_NOTES.export_spanish_conversation = duplicate_must_not_reprocess
        try:
            duplicate = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": transcript},
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            self.web_app.READING_NOTES.export_spanish_conversation = original_export
        self.assertTrue(duplicate["ok"])
        self.assertFalse(duplicate["transcript_added"])
        self.assertTrue(duplicate["processing_skipped"])
        self.assertFalse(duplicate["review_pending"])
        self.assertIn("No new Gemma review or Obsidian write", duplicate["message"])
        self.assertEqual(self.file_hash(previous_note), previous_note_hash)

        second_transcript = "User: No entiendo.\nAssistant: Está bien. Hablamos más despacio."

        def unavailable_gemma(*_args, **_kwargs):
            raise self.web_app.ReadingNoteError("LM Studio test failure")

        self.web_app.READING_NOTES._chat_completion = unavailable_gemma
        try:
            fallback = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": second_transcript},
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
        self.assertTrue(fallback["ok"])
        self.assertFalse(fallback["summary_ok"])
        self.assertFalse(fallback["export_ok"])
        self.assertFalse(fallback["summary_committed"])
        self.assertTrue(fallback["review_pending"])
        self.assertTrue(fallback["prior_review_preserved"])
        self.assertIn("stored on the Hub", fallback["message"])
        self.assertIn("previous review", fallback["message"])
        self.assertIn("not attempted", fallback["export_error"])
        fallback_stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
        self.assertTrue(
            fallback_stored["details"]["spanish_conversation"]["review_pending"]
        )
        self.assertTrue(
            fallback["dashboard"]["spanish_session"]["session"]["details"]
            ["spanish_conversation"]["review_pending"]
        )
        refreshed = self.get_json("/api/daily")
        self.assertTrue(
            refreshed["spanish_session"]["session"]["details"]
            ["spanish_conversation"]["review_pending"]
        )
        self.assertEqual(fallback_stored["study_summary"], previous_summary)
        self.assertEqual(fallback_stored["obsidian_path"], previous_obsidian_path)
        self.assertIn(transcript, fallback_stored["study_notes"])
        self.assertIn(second_transcript, fallback_stored["study_notes"])
        self.assertEqual(self.file_hash(previous_note), previous_note_hash)
        self.assertEqual(fallback_stored["quantity"], 1)
        self.assertNotIn("markdown", fallback)
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

        today = date.today().isoformat()
        yesterday = (date.today() - self.web_app.timedelta(days=1)).isoformat()
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute(
                "UPDATE routine_sessions SET local_date = ? WHERE session_id = ?",
                (yesterday, session_id),
            )
        def after_midnight_review(*_args, **kwargs):
            if kwargs.get("response_format"):
                return valid_spanish_study_aid_json(
                    learner_id="L3",
                    detail="The late conversation was preserved.",
                )
            return "Transcript-supported Spanish evidence."

        self.web_app.READING_NOTES._chat_completion = after_midnight_review
        try:
            after_midnight = self.post_json(
                "/api/daily/spanish-conversation",
                {"transcript": "User: Terminamos después de medianoche."},
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            with self.web_app.DAILY_OPERATIONS.connect() as connection:
                connection.execute(
                    "UPDATE routine_sessions SET local_date = ? WHERE session_id = ?",
                    (today, session_id),
                )
        self.assertTrue(after_midnight["ok"])
        self.assertEqual(
            after_midnight["dashboard"]["spanish_session"]["session"]["local_date"],
            yesterday,
        )
        self.assertEqual(
            self.web_app.DAILY_OPERATIONS.get_session(session_id)["quantity"],
            1,
        )
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

        blocked_request = Request(
            f"{self.base_url}/api/daily/spanish-conversation",
            data=json.dumps(
                {"session_id": session_id, "transcript": "User: No debe guardarse."}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json", "Origin": "https://example.com"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as blocked:
            urlopen(blocked_request, timeout=5)
        self.assertEqual(blocked.exception.code, 403)

    def test_spanish_save_restores_previous_review_when_export_fails(self):
        progress_hash = self.file_hash(self.progress_path)
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        first_transcript = "User: Yo llego a casa.\nAssistant: Llegar means to arrive."
        second_transcript = "User: Tambien voy al trabajo.\nAssistant: Ir means to go."
        vault = Path(self.temp_dir.name) / "spanish-save-export-failure-vault"
        vault.mkdir(exist_ok=True)
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        original_chat_completion = self.web_app.READING_NOTES._chat_completion
        original_export = self.web_app.READING_NOTES.export_spanish_conversation
        review_detail = {"value": "The first review must remain available."}
        review_evidence = {"learner": "L1", "coach": "C1"}

        def fake_spanish_review(*args, **kwargs):
            user_prompt = args[1] if len(args) > 1 else ""
            if "Tambien voy al trabajo." in user_prompt:
                review_evidence.update(
                    learner="L2",
                    coach="C2",
                )
            if kwargs.get("response_format"):
                return valid_spanish_study_aid_json(
                    learner_id=review_evidence["learner"],
                    coach_id=review_evidence["coach"],
                    detail=review_detail["value"],
                )
            return "Transcript-supported Spanish evidence."

        self.web_app.READING_NOTES._chat_completion = fake_spanish_review
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = (
            "2 - Source Material/Spanish/Export Failure Test"
        )
        try:
            first = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": first_transcript},
            )
            self.assertTrue(first["ok"])
            self.assertTrue(first["summary_ok"])
            self.assertTrue(first["export_ok"])
            self.assertTrue(first["summary_committed"])
            self.assertFalse(first["review_pending"])

            previous_session = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            previous_summary = previous_session["study_summary"]
            previous_obsidian_path = previous_session["obsidian_path"]
            previous_note = Path(previous_obsidian_path)
            previous_note_hash = self.file_hash(previous_note)
            self.assertTrue(previous_note.is_file())
            self.assertIn("first review must remain", previous_summary.lower())

            review_detail["value"] = "This replacement must be rolled back after export fails."

            def fail_export(*_args, **_kwargs):
                previous_note.write_text(
                    "partial replacement that must be rolled back",
                    encoding="utf-8",
                )
                raise self.web_app.ReadingNoteError("Obsidian export test failure")

            self.web_app.READING_NOTES.export_spanish_conversation = fail_export
            failed = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": second_transcript},
            )

            self.assertTrue(failed["ok"])
            self.assertTrue(failed["summary_ok"])
            self.assertFalse(failed["export_ok"])
            self.assertFalse(failed["summary_committed"])
            self.assertTrue(failed["review_pending"])
            self.assertTrue(failed["prior_review_preserved"])
            self.assertEqual(failed["obsidian_path"], previous_obsidian_path)
            self.assertIn("Obsidian export test failure", failed["export_error"])
            self.assertIn("previous stored review and note link were restored", failed["message"])

            stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            self.assertEqual(stored["study_summary"], previous_summary)
            self.assertEqual(stored["obsidian_path"], previous_obsidian_path)
            self.assertIn(first_transcript, stored["study_notes"])
            self.assertIn(second_transcript, stored["study_notes"])
            self.assertEqual(self.file_hash(previous_note), previous_note_hash)
            self.assertEqual(stored["quantity"], 1)
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            self.web_app.READING_NOTES.export_spanish_conversation = original_export
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_spanish_save_without_vault_preserves_previous_note_and_stays_pending(self):
        progress_hash = self.file_hash(self.progress_path)
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        first_transcript = "User: Yo llego a casa.\nAssistant: Llegar means to arrive."
        second_transcript = "User: Yo voy al trabajo.\nAssistant: Ir means to go."
        original_chat_completion = self.web_app.READING_NOTES._chat_completion
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        review_evidence = {"learner": "L1", "coach": "C1"}

        def fake_spanish_review(*args, **kwargs):
            user_prompt = args[1] if len(args) > 1 else ""
            if "Yo voy al trabajo." in user_prompt:
                review_evidence.update(
                    learner="L2",
                    coach="C2",
                )
            if kwargs.get("response_format"):
                return valid_spanish_study_aid_json(
                    learner_id=review_evidence["learner"],
                    coach_id=review_evidence["coach"],
                    detail="A vault-configuration rollback review.",
                )
            return "Transcript-supported Spanish evidence."

        self.web_app.READING_NOTES._chat_completion = fake_spanish_review
        try:
            first = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": first_transcript},
            )
            self.assertTrue(first["ok"])
            previous_session = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            previous_summary = previous_session["study_summary"]
            previous_path = previous_session["obsidian_path"]
            previous_note = Path(previous_path)
            previous_hash = self.file_hash(previous_note)

            os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            failed = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": second_transcript},
            )

            self.assertTrue(failed["ok"])
            self.assertTrue(failed["summary_ok"])
            self.assertFalse(failed["export_ok"])
            self.assertFalse(failed["summary_committed"])
            self.assertTrue(failed["review_pending"])
            self.assertIn("OBSIDIAN", failed["export_error"].upper())
            stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            self.assertEqual(stored["study_summary"], previous_summary)
            self.assertEqual(stored["obsidian_path"], previous_path)
            self.assertEqual(self.file_hash(previous_note), previous_hash)
            self.assertTrue(
                stored["details"]["spanish_conversation"]["review_pending"]
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_spanish_status_backfills_pending_for_legacy_invalid_review(self):
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        transcript = "User: Yo llego a casa."
        transcript_hash = hashlib.sha256(transcript.encode("utf-8")).hexdigest()
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute(
                """
                UPDATE routine_sessions
                SET study_notes = ?, study_summary = ?, details_json = ?
                WHERE session_id = ?
                """,
                (
                    transcript,
                    "### Conversation Snapshot\n\nLegacy review with the old headings.",
                    json.dumps(
                        {
                            "spanish_conversation": {
                                "completed": True,
                                "count": 1,
                                "transcript_hashes": [transcript_hash],
                            }
                        }
                    ),
                    session_id,
                ),
            )

        status = self.web_app.Handler.spanish_session_status(
            self.web_app.DAILY_OPERATIONS.get_session(session_id)
        )
        self.assertTrue(status["details"]["spanish_conversation"]["review_pending"])

        original_chat_completion = self.web_app.READING_NOTES._chat_completion
        original_export = self.web_app.READING_NOTES.export_spanish_conversation

        def duplicate_must_not_reprocess(*_args, **_kwargs):
            raise AssertionError("A legacy duplicate must not rerun processing.")

        self.web_app.READING_NOTES._chat_completion = duplicate_must_not_reprocess
        self.web_app.READING_NOTES.export_spanish_conversation = duplicate_must_not_reprocess
        try:
            duplicate = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": transcript},
            )
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            self.web_app.READING_NOTES.export_spanish_conversation = original_export

        self.assertTrue(duplicate["processing_skipped"])
        self.assertTrue(duplicate["review_pending"])
        self.assertFalse(duplicate["summary_committed"])
        self.assertFalse(duplicate["export_ok"])
        self.assertTrue(
            duplicate["session"]["details"]["spanish_conversation"]["review_pending"]
        )

    def test_spanish_rebuild_requests_are_serialized(self):
        progress_hash = self.file_hash(self.progress_path)
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        self.web_app.DAILY_OPERATIONS.attach_spanish_conversation(
            session_id,
            "User: Yo llego a casa.\nAssistant: Bien.",
        )
        original_summarize = self.web_app.READING_NOTES.summarize_spanish_conversation
        state_guard = threading.Lock()
        first_entered = threading.Event()
        second_entered = threading.Event()
        release_first = threading.Event()
        state = {"calls": 0, "active": 0, "max_active": 0}
        responses = [None, None]

        def slow_summary(stored_session_id):
            with state_guard:
                state["calls"] += 1
                call_number = state["calls"]
                state["active"] += 1
                state["max_active"] = max(state["max_active"], state["active"])
            try:
                if call_number == 1:
                    first_entered.set()
                    if not release_first.wait(timeout=3):
                        raise AssertionError("Timed out waiting to release the first rebuild.")
                else:
                    second_entered.set()
                summary = valid_spanish_review("Serialized Spanish rebuild.")
                self.web_app.DAILY_OPERATIONS.set_study_summary(
                    stored_session_id,
                    summary,
                )
                return {"summary": summary}
            finally:
                with state_guard:
                    state["active"] -= 1

        def worker(index):
            handler = object.__new__(self.web_app.Handler)
            responses[index] = handler.rebuild_spanish_conversation(
                {"session_id": session_id}
            )

        self.web_app.READING_NOTES.summarize_spanish_conversation = slow_summary
        threads = [threading.Thread(target=worker, args=(index,)) for index in range(2)]
        try:
            threads[0].start()
            self.assertTrue(first_entered.wait(timeout=2))
            threads[1].start()
            self.assertFalse(
                second_entered.wait(timeout=0.15),
                "The second rebuild entered processing before the first released the lock.",
            )
            release_first.set()
            for thread in threads:
                thread.join(timeout=5)
        finally:
            release_first.set()
            for thread in threads:
                if thread.is_alive():
                    thread.join(timeout=5)
            self.web_app.READING_NOTES.summarize_spanish_conversation = original_summarize

        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertTrue(second_entered.is_set())
        self.assertEqual(state["max_active"], 1)
        self.assertTrue(all(response and response["ok"] for response in responses))
        self.assertTrue(all(not response["review_pending"] for response in responses))
        stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
        self.assertFalse(
            stored["details"]["spanish_conversation"]["review_pending"]
        )
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_spanish_conversation_rebuild_uses_stored_transcript_and_protects_edits(self):
        progress_hash = self.file_hash(self.progress_path)
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        transcript = (
            "Assistant: Que recuerdas de Rosetta Stone?\n"
            "User: Practique llegar e ir.\n"
            "Assistant: Muy bien. Hablemos de cuando llegas a casa."
        )
        vault = Path(self.temp_dir.name) / "spanish-rebuild-vault"
        vault.mkdir(exist_ok=True)
        old_vault = os.environ.get("CODEX_OBSIDIAN_VAULT")
        old_spanish_folder = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER")
        original_chat_completion = self.web_app.READING_NOTES._chat_completion
        original_summarize = self.web_app.READING_NOTES.summarize_spanish_conversation
        original_export = self.web_app.READING_NOTES.export_spanish_conversation
        model_responses = iter(
            (
                "Evidence: learner practiced llegar and ir.",
                "Audited evidence: llegar means to arrive; ir means to go.",
                valid_spanish_study_aid_json(
                    learner_id="L1",
                    coach_id="C1",
                    detail="First review: the learner contrasted llegar and ir.",
                ),
                "Evidence: learner connected llegar with arriving home.",
                "Audited evidence: the transcript supports that connection.",
                valid_spanish_study_aid_json(
                    learner_id="L1",
                    coach_id="C2",
                    detail="Rebuilt review: connect llegar with the routine of arriving home.",
                ),
            )
        )
        self.web_app.READING_NOTES._chat_completion = (
            lambda *_args, **_kwargs: next(model_responses)
        )
        os.environ["CODEX_OBSIDIAN_VAULT"] = str(vault)
        os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = (
            "2 - Source Material/Spanish/Conversations"
        )
        try:
            missing = self.post_json(
                "/api/daily/spanish-conversation/rebuild",
                {"session_id": session_id},
            )
            self.assertFalse(missing["ok"])
            self.assertIn("No saved Spanish transcript", missing["message"])

            saved = self.post_json(
                "/api/daily/spanish-conversation",
                {"session_id": session_id, "transcript": transcript},
            )
            self.assertTrue(saved["ok"])
            original_note = Path(saved["obsidian_path"])
            self.assertTrue(original_note.is_file())
            manually_edited = original_note.read_text(encoding="utf-8") + (
                "\nUser-added reflection that must not be overwritten.\n"
            )
            original_note.write_text(manually_edited, encoding="utf-8")

            rebuilt = self.post_json(
                "/api/daily/spanish-conversation/rebuild",
                {"session_id": session_id},
            )
            self.assertTrue(rebuilt["ok"])
            self.assertTrue(rebuilt["summary_ok"])
            self.assertTrue(rebuilt["export_ok"])
            self.assertFalse(rebuilt["review_pending"])
            self.assertFalse(
                rebuilt["dashboard"]["spanish_session"]["session"]["details"]
                ["spanish_conversation"]["review_pending"]
            )
            self.assertNotIn("transcript", rebuilt)
            self.assertNotIn("markdown", rebuilt)
            self.assertNotIn("study_notes", rebuilt["session"])
            self.assertNotIn("study_summary", rebuilt["session"])
            rebuilt_note = Path(rebuilt["obsidian_path"])
            self.assertTrue(rebuilt_note.is_file())
            self.assertNotEqual(rebuilt_note, original_note)
            self.assertEqual(original_note.read_text(encoding="utf-8"), manually_edited)
            rebuilt_markdown = rebuilt_note.read_text(encoding="utf-8")
            self.assertIn("Rebuilt review: connect llegar", rebuilt_markdown)
            self.assertIn(transcript, rebuilt_markdown)
            stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            self.assertEqual(stored["study_notes"], transcript)
            self.assertIn("Rebuilt review: connect llegar", stored["study_summary"])
            previous_summary = stored["study_summary"]
            previous_obsidian_path = stored["obsidian_path"]
            previous_note_hash = self.file_hash(rebuilt_note)

            def unavailable_gemma(*_args, **_kwargs):
                raise self.web_app.ReadingNoteError("LM Studio rebuild test failure")

            self.web_app.READING_NOTES._chat_completion = unavailable_gemma
            failed = self.post_json(
                "/api/daily/spanish-conversation/rebuild",
                {"session_id": session_id},
            )
            self.assertFalse(failed["ok"])
            self.assertFalse(failed["summary_ok"])
            self.assertFalse(failed["export_ok"])
            self.assertFalse(failed["summary_committed"])
            self.assertTrue(failed["review_pending"])
            self.assertTrue(failed["prior_review_preserved"])
            self.assertIn("LM Studio rebuild test failure", failed["summary_error"])
            self.assertIn("not attempted", failed["export_error"])
            failed_session = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            self.assertTrue(
                failed_session["details"]["spanish_conversation"]["review_pending"]
            )
            self.assertEqual(failed_session["study_summary"], previous_summary)
            self.assertEqual(failed_session["obsidian_path"], previous_obsidian_path)
            self.assertEqual(self.file_hash(rebuilt_note), previous_note_hash)

            def generate_replacement(stored_session_id):
                replacement = valid_spanish_review(
                    "This generated replacement must be rolled back after export fails."
                )
                self.web_app.DAILY_OPERATIONS.set_study_summary(
                    stored_session_id,
                    replacement,
                )
                return {"summary": replacement}

            def fail_export(*_args, **_kwargs):
                rebuilt_note.write_text(
                    "partial rebuild export that must be rolled back",
                    encoding="utf-8",
                )
                raise self.web_app.ReadingNoteError("Obsidian rebuild export test failure")

            self.web_app.READING_NOTES.summarize_spanish_conversation = generate_replacement
            self.web_app.READING_NOTES.export_spanish_conversation = fail_export
            export_failed = self.post_json(
                "/api/daily/spanish-conversation/rebuild",
                {"session_id": session_id},
            )
            self.assertFalse(export_failed["ok"])
            self.assertTrue(export_failed["summary_ok"])
            self.assertFalse(export_failed["export_ok"])
            self.assertFalse(export_failed["summary_committed"])
            self.assertTrue(export_failed["review_pending"])
            self.assertTrue(export_failed["prior_review_preserved"])
            self.assertEqual(export_failed["obsidian_path"], previous_obsidian_path)
            self.assertIn(
                "previous stored review and note link were restored",
                export_failed["message"],
            )
            self.assertIn(
                "Obsidian rebuild export test failure",
                export_failed["export_error"],
            )
            export_failed_session = self.web_app.DAILY_OPERATIONS.get_session(session_id)
            self.assertTrue(
                export_failed_session["details"]["spanish_conversation"]["review_pending"]
            )
            self.assertEqual(export_failed_session["study_summary"], previous_summary)
            self.assertEqual(export_failed_session["obsidian_path"], previous_obsidian_path)
            self.assertEqual(self.file_hash(rebuilt_note), previous_note_hash)

            blocked_request = Request(
                f"{self.base_url}/api/daily/spanish-conversation/rebuild",
                data=json.dumps({"session_id": session_id}).encode("utf-8"),
                headers={"Content-Type": "application/json", "Origin": "https://example.com"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as blocked:
                urlopen(blocked_request, timeout=5)
            self.assertEqual(blocked.exception.code, 403)
        finally:
            self.web_app.READING_NOTES._chat_completion = original_chat_completion
            self.web_app.READING_NOTES.summarize_spanish_conversation = original_summarize
            self.web_app.READING_NOTES.export_spanish_conversation = original_export
            if old_vault is None:
                os.environ.pop("CODEX_OBSIDIAN_VAULT", None)
            else:
                os.environ["CODEX_OBSIDIAN_VAULT"] = old_vault
            if old_spanish_folder is None:
                os.environ.pop("CODEX_OBSIDIAN_SPANISH_FOLDER", None)
            else:
                os.environ["CODEX_OBSIDIAN_SPANISH_FOLDER"] = old_spanish_folder
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_spanish_conversation_rebuild_accepts_explicit_older_saved_session(self):
        progress_hash = self.file_hash(self.progress_path)
        session = self.web_app.DAILY_OPERATIONS.complete_session(
            "rosetta_stone",
            quantity=1,
        )
        session_id = session["session_id"]
        transcript = "User: Practique una conversacion antigua que quiero conservar."
        self.web_app.DAILY_OPERATIONS.set_study_notes(session_id, transcript)
        with self.web_app.DAILY_OPERATIONS.connect() as connection:
            connection.execute(
                "UPDATE routine_sessions SET local_date = ? WHERE session_id = ?",
                ("2024-01-15", session_id),
            )

        original_summarize = self.web_app.READING_NOTES.summarize_spanish_conversation
        original_export = self.web_app.READING_NOTES.export_spanish_conversation
        calls = []

        def summarize(stored_session_id):
            calls.append(("summarize", stored_session_id))
            self.web_app.DAILY_OPERATIONS.set_study_summary(
                stored_session_id,
                "### Historical Review\n\nThe saved transcript was rebuilt.",
            )
            return {"summary": "### Historical Review"}

        def export(stored_session_id):
            calls.append(("export", stored_session_id))
            return {
                "markdown": "not returned by the API",
                "obsidian_path": str(Path(self.temp_dir.name) / "historical-spanish.md"),
            }

        self.web_app.READING_NOTES.summarize_spanish_conversation = summarize
        self.web_app.READING_NOTES.export_spanish_conversation = export
        try:
            rebuilt = self.post_json(
                "/api/daily/spanish-conversation/rebuild",
                {"session_id": session_id},
            )
        finally:
            self.web_app.READING_NOTES.summarize_spanish_conversation = original_summarize
            self.web_app.READING_NOTES.export_spanish_conversation = original_export

        self.assertTrue(rebuilt["ok"])
        self.assertTrue(rebuilt["summary_ok"])
        self.assertTrue(rebuilt["export_ok"])
        self.assertEqual(
            calls,
            [("summarize", session_id), ("export", session_id)],
        )
        self.assertNotIn("transcript", rebuilt)
        self.assertNotIn("markdown", rebuilt)
        stored = self.web_app.DAILY_OPERATIONS.get_session(session_id)
        self.assertEqual(stored["local_date"], "2024-01-15")
        self.assertEqual(stored["study_notes"], transcript)
        self.assertIn("### Historical Review", stored["study_summary"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_health_sample_import_is_disabled_and_sync_fails_closed(self):
        day = date.today().isoformat()
        self.web_app.HEALTH_INTEGRATIONS.record_observations(
            [
                {
                    "observation_id": f"google-health-derived-walking_distance-{day}",
                    "provider": "google_health",
                    "metric_key": "walking_distance",
                    "observed_at": f"{day}T12:00:00",
                    "local_date": day,
                    "value": 6.48,
                    "unit": "mi",
                    "details": {"import_method": "step_count_estimate"},
                }
            ],
            provider_hint="google_health",
        )
        with self.web_app.HEALTH_INTEGRATIONS.connect() as connection:
            rows_before = [tuple(row) for row in connection.execute(
                "SELECT observation_id, value FROM health_observations ORDER BY observation_id"
            ).fetchall()]
        before = self.get_json("/api/health")
        self.assertEqual(before["observations_today"], 0)

        with self.assertRaises(HTTPError) as error:
            self.post_json("/api/health/sample-import", {})
        self.assertEqual(error.exception.code, 410)

        after = self.get_json("/api/health")
        self.assertEqual(after["observations_today"], 0)
        with self.web_app.HEALTH_INTEGRATIONS.connect() as connection:
            rows_after = [tuple(row) for row in connection.execute(
                "SELECT observation_id, value FROM health_observations ORDER BY observation_id"
            ).fetchall()]
        self.assertEqual(rows_before, rows_after)
        sync = self.post_json("/api/health/sync", {"provider": "withings"})
        self.assertFalse(sync["ok"])
        self.assertIn("not connected", sync["message"])

    def test_local_env_loader_reads_file_without_overwriting_existing_values(self):
        env_path = Path(self.temp_dir.name) / "sample.env"
        env_path.write_text(
            "CODEX_TEST_ENV_NEW=from_file\n"
            "CODEX_TEST_ENV_BLANK=from_file\n"
            "CODEX_TEST_ENV_EXISTING=from_file\n",
            encoding="utf-8",
        )
        os.environ["CODEX_TEST_ENV_EXISTING"] = "already_set"
        os.environ["CODEX_TEST_ENV_BLANK"] = ""
        os.environ.pop("CODEX_TEST_ENV_NEW", None)
        try:
            loaded = self.web_app.load_local_env(str(env_path))
            self.assertTrue(loaded)
            self.assertEqual(os.environ["CODEX_TEST_ENV_NEW"], "from_file")
            self.assertEqual(os.environ["CODEX_TEST_ENV_BLANK"], "from_file")
            self.assertEqual(os.environ["CODEX_TEST_ENV_EXISTING"], "already_set")
        finally:
            os.environ.pop("CODEX_TEST_ENV_NEW", None)
            os.environ.pop("CODEX_TEST_ENV_BLANK", None)
            os.environ.pop("CODEX_TEST_ENV_EXISTING", None)

    def test_health_callback_url_uses_https_server_scheme(self):
        original_public_base_url = self.web_app.PUBLIC_BASE_URL
        self.web_app.PUBLIC_BASE_URL = ""
        fake_request = SimpleNamespace(
            headers={"Host": "192.168.86.40:8000"},
            server=SimpleNamespace(codex_scheme="https"),
        )
        fake_request.request_scheme = self.web_app.Handler.request_scheme.__get__(fake_request)
        try:
            self.assertEqual(
                self.web_app.Handler.provider_callback_url(fake_request, "withings"),
                "https://192.168.86.40:8000/api/health/withings/callback",
            )
        finally:
            self.web_app.PUBLIC_BASE_URL = original_public_base_url

    def test_health_callback_url_prefers_public_base_url(self):
        original_public_base_url = self.web_app.PUBLIC_BASE_URL
        self.web_app.PUBLIC_BASE_URL = "https://health.example.test"
        fake_request = SimpleNamespace(headers={"Host": "127.0.0.1:8000"}, server=SimpleNamespace())
        try:
            self.assertEqual(
                self.web_app.Handler.provider_callback_url(fake_request, "fitbit"),
                "https://health.example.test/api/health/fitbit/callback",
            )
        finally:
            self.web_app.PUBLIC_BASE_URL = original_public_base_url

    def test_google_health_callback_url_defaults_to_desktop_loopback(self):
        original_redirect = os.environ.get("CODEX_GOOGLE_HEALTH_REDIRECT_URI")
        original_legacy_redirect = os.environ.get("CODEX_FITBIT_REDIRECT_URI")
        os.environ.pop("CODEX_GOOGLE_HEALTH_REDIRECT_URI", None)
        os.environ.pop("CODEX_FITBIT_REDIRECT_URI", None)
        fake_request = SimpleNamespace(headers={"Host": "192.168.86.40:8000"}, server=SimpleNamespace())
        try:
            self.assertEqual(
                self.web_app.Handler.google_health_callback_url(fake_request),
                "http://127.0.0.1:8000/api/health/google/callback",
            )
        finally:
            if original_redirect is None:
                os.environ.pop("CODEX_GOOGLE_HEALTH_REDIRECT_URI", None)
            else:
                os.environ["CODEX_GOOGLE_HEALTH_REDIRECT_URI"] = original_redirect
            if original_legacy_redirect is None:
                os.environ.pop("CODEX_FITBIT_REDIRECT_URI", None)
            else:
                os.environ["CODEX_FITBIT_REDIRECT_URI"] = original_legacy_redirect

    def test_function_transformation_answer_records_separate_activity(self):
        progress_hash = self.file_hash(self.progress_path)
        payload = self.get_json("/api/transformations/problems")
        self.assertEqual(len(payload["problems"]), 36)
        problem = self.web_app.TRANSFORMATION_BANK.get("horizontal-compress-3")
        result = self.post_json(
            "/api/transformations/answer",
            {
                "problem_id": problem["id"],
                "choice": problem["correct_choice"],
                "response_seconds": 5,
            },
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["correct"])
        self.assertTrue(result["progress"][problem["id"]]["last_correct"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_adaptive_transformation_run_and_reinforcement_use_safe_questions(self):
        progress_hash = self.file_hash(self.progress_path)
        original_planner = self.web_app.TRANSFORMATION_TUTOR.plan_adaptive_drill
        self.web_app.TRANSFORMATION_TUTOR.plan_adaptive_drill = lambda _diagnostics, count: [
            "inverse_rewrite"
        ] * count
        try:
            payload = self.post_json("/api/transformations/adaptive-start", {})
        finally:
            self.web_app.TRANSFORMATION_TUTOR.plan_adaptive_drill = original_planner
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["problems"]), 10)
        self.assertEqual(payload["source"], "local Gemma weak-skill plan")
        self.assertTrue(all(item["skill"] == "inverse_rewrite" for item in payload["problems"]))
        self.assertTrue(all("correct_choice" not in item for item in payload["problems"]))

        source = payload["problems"][0]
        source_answer = self.web_app.TRANSFORMATION_BANK.get(source["id"])["correct_choice"]
        answered = self.post_json(
            "/api/transformations/answer",
            {"problem_id": source["id"], "choice": source_answer, "response_seconds": 4},
        )
        self.assertTrue(answered["correct"])
        self.assertNotIn(source["id"], answered["progress"])
        reinforcement = self.post_json(
            "/api/transformations/reinforcement",
            {"problem_id": source["id"]},
        )
        self.assertTrue(reinforcement["ok"])
        self.assertEqual(reinforcement["problem"]["skill"], "inverse_rewrite")
        self.assertNotIn("correct_choice", reinforcement["problem"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_reading_notes_export_through_api(self):
        progress_hash = self.file_hash(self.progress_path)
        started = self.post_json(
            "/api/daily/start",
            {
                "routine_key": "kindle",
                "details": {"book_title": "API Reading Test", "start_position": "Page 3"},
            },
        )
        session_id = started["session"]["session_id"]
        note = self.post_json(
            "/api/daily/reading/note",
            {"session_id": session_id, "text": "The argument depends on a hidden assumption."},
        )
        self.assertTrue(note["ok"])
        completed = self.post_json(
            "/api/daily/complete",
            {
                "routine_key": "kindle",
                "session_id": session_id,
                "details": {"end_position": "Page 11"},
            },
        )
        self.assertTrue(completed["ok"])
        exported = self.post_json(
            "/api/daily/reading/export",
            {"session_id": session_id},
        )
        self.assertTrue(exported["ok"])
        self.assertIn("Status:", exported["markdown"])
        self.assertIn("Tags:[[API Reading Test]]", exported["markdown"])
        self.assertIn("API Reading Test - Page 3 to Page 11", exported["markdown"])
        self.assertIn("References\n- Book: API Reading Test", exported["markdown"])
        self.assertIn("hidden assumption", exported["markdown"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_correct_answer_records_activity_and_partial_vocab_credit(self):
        progress_hash = self.file_hash(self.progress_path)
        question = self.web_app.AFOQT_ANALOGIES_BANK.questions[0]
        result = self.post_json(
            "/api/afoqt/verbal-analogies/answer",
            {
                "question_id": question["id"],
                "choice": question["correct_choice"],
                "mode": "study",
                "response_seconds": 4.25,
            },
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["correct"])
        self.assertEqual(result["progress"][question["id"]]["attempts"], 1)
        summary = self.get_json("/api/hub/stats")
        self.assertEqual(summary["by_module"]["afoqt"]["answered"], 1)
        self.assertTrue(result["vocab_credit"])
        self.assertTrue(all(item["credit_type"] == "partial_vocab_rep" for item in result["vocab_credit"]))
        self.assertTrue(all(item["points"] == 0.25 for item in result["vocab_credit"]))
        self.assertNotEqual(self.file_hash(self.progress_path), progress_hash)

    def test_verified_vocab_question_credits_its_declared_deck_terms(self):
        question = next(
            item
            for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["source_type"] == "vocab_verified"
        )
        result = self.post_json(
            "/api/afoqt/verbal-analogies/answer",
            {
                "question_id": question["id"],
                "choice": question["correct_choice"],
                "mode": "study",
                "response_seconds": 5.0,
            },
        )
        credited = {item["word"] for item in result["vocab_credit"]}
        self.assertTrue(result["correct"])
        self.assertEqual(credited, set(question["vocab_credit_eligibility"]))
        self.assertGreaterEqual(len(credited), 2)

    def test_explicit_analogy_term_can_join_word_game(self):
        question = next(
            item
            for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["prompt"].startswith("RIVET")
        )
        result = self.post_json(
            "/api/afoqt/verbal-analogies/add-vocab",
            {"question_id": question["id"], "word": "rivet"},
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["added"])
        self.assertTrue(result["flagged"])
        self.assertIsNotNone(self.web_app.SESSION.vocab.get("rivet"))
        saved = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertIn("rivet", {item["word"] for item in saved["custom_vocab"]})
        self.assertIn("rivet", saved["missed_words"])
        self.assertEqual(saved["per_word"]["rivet"]["status"], "weak")

        repeated = self.post_json(
            "/api/afoqt/verbal-analogies/add-vocab",
            {"question_id": question["id"], "word": "rivet"},
        )
        self.assertFalse(repeated["added"])
        self.assertTrue(repeated["flagged"])

    def test_wrong_answer_records_exposure_without_mastery_penalty(self):
        question = self.web_app.AFOQT_ANALOGIES_BANK.questions[0]
        wrong_choice = next(letter for letter in "ABCDE" if letter != question["correct_choice"])
        eligible = []
        for term in question["pair_terms"]["prompt"] + question["pair_terms"]["choices"][wrong_choice]:
            entry = self.web_app.SESSION.vocab.get(term)
            if entry and entry.word not in eligible:
                eligible.append(entry.word)
        before = {
            word: self.web_app.SESSION.progress_manager.ensure_word(word)["mastery_score"]
            for word in eligible
        }
        result = self.post_json(
            "/api/afoqt/verbal-analogies/answer",
            {
                "question_id": question["id"],
                "choice": wrong_choice,
                "mode": "study",
                "response_seconds": 6.0,
            },
        )
        self.assertFalse(result["correct"])
        self.assertEqual({item["word"] for item in result["vocab_credit"]}, set(eligible))
        self.assertTrue(all(item["credit_type"] == "exposure_only" for item in result["vocab_credit"]))
        saved = json.loads(self.progress_path.read_text(encoding="utf-8"))
        self.assertEqual({word: saved["per_word"][word]["mastery_score"] for word in eligible}, before)

    def test_wrong_answer_records_confusion_details(self):
        question = next(
            item
            for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["relationship"] == "tool_user"
            and "worker_workplace" in item["choice_relationships"].values()
        )
        wrong_choice = next(
            letter
            for letter in "ABCDE"
            if letter != question["correct_choice"]
            and question["choice_relationships"][letter] == "worker_workplace"
        )
        result = self.post_json(
            "/api/afoqt/verbal-analogies/answer",
            {
                "question_id": question["id"],
                "choice": wrong_choice,
                "mode": "study",
                "response_seconds": 7.5,
            },
        )
        self.assertFalse(result["correct"])
        self.assertEqual(result["relation_type"], "tool_user")
        self.assertEqual(result["selected_relation_type"], "worker_workplace")
        self.assertEqual(result["diagnostics"]["confusions"][0]["count"], 1)
        with self.web_app.ACTIVITY_STORE.connect() as connection:
            row = connection.execute(
                "SELECT details_json FROM activity_events WHERE item_key = ? ORDER BY id DESC LIMIT 1",
                (question["id"],),
            ).fetchone()
        details = json.loads(row["details_json"])
        self.assertEqual(details["confusion_type"], "tool_user_confused_with_worker_workplace")

    def test_relationship_recognition_records_relationship_attempt(self):
        question = next(
            item for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["prompt"].startswith("COALESCE")
        )
        before = self.get_json("/api/afoqt/verbal-analogies/questions")["progress"].get(question["id"], {}).get("attempts", 0)
        result = self.post_json(
            "/api/afoqt/verbal-analogies/relationship-answer",
            {
                "question_id": question["id"],
                "relationship": "synonym",
                "drill_mode": "relationship_recognition",
                "response_seconds": 2.5,
            },
        )
        self.assertTrue(result["ok"])
        self.assertTrue(result["correct"])
        self.assertEqual(result["relation_type"], "synonym")
        diagnostics = result["relationship_diagnostics"]
        self.assertGreaterEqual(diagnostics["answered"], 1)
        after = self.get_json("/api/afoqt/verbal-analogies/questions")["progress"].get(question["id"], {}).get("attempts", 0)
        self.assertEqual(after, before)

    def test_later_full_analogy_miss_is_linked_to_recognition_attempt(self):
        question = next(
            item for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["source_type"] == "vocab_verified"
            and item["relation_type"] == "synonym"
            and not item["prompt"].startswith(("CAJOLE", "COALESCE"))
        )
        before = self.web_app.ACTIVITY_STORE.afoqt_relationship_diagnostics()["later_full_analogy_misses"]
        recognition = self.post_json(
            "/api/afoqt/verbal-analogies/relationship-answer",
            {
                "question_id": question["id"],
                "relationship": "synonym",
                "drill_mode": "relationship_recognition",
                "response_seconds": 2.0,
            },
        )
        self.assertTrue(recognition["correct"])
        wrong_choice = next(letter for letter in "ABCDE" if letter != question["correct_choice"])
        self.post_json(
            "/api/afoqt/verbal-analogies/answer",
            {
                "question_id": question["id"],
                "choice": wrong_choice,
                "mode": "study",
                "response_seconds": 4.0,
            },
        )
        after = self.web_app.ACTIVITY_STORE.afoqt_relationship_diagnostics()["later_full_analogy_misses"]
        self.assertEqual(after, before + 1)

    def test_synonym_antonym_drill_records_confusion_pattern_and_words(self):
        question = next(
            item for item in self.web_app.AFOQT_ANALOGIES_BANK.questions
            if item["prompt"].startswith("CAJOLE")
        )
        result = self.post_json(
            "/api/afoqt/verbal-analogies/relationship-answer",
            {
                "question_id": question["id"],
                "relationship": "antonym",
                "drill_mode": "synonym_antonym",
                "response_seconds": 3.0,
            },
        )
        self.assertFalse(result["correct"])
        diagnostics = result["relationship_diagnostics"]
        self.assertGreaterEqual(diagnostics["synonym_mistaken_for_antonym"], 1)
        confusion = next(
            item for item in diagnostics["confusions"]
            if item["confusion_type"] == "synonym_confused_with_antonym"
        )
        self.assertIn("cajole", confusion["words"])
        self.assertIn("coax", confusion["words"])
        self.assertIn("Synonym vs Antonym", diagnostics["recommended_drill"])
        self.assertTrue(result["vocab_terms"])
        self.assertTrue(all(item["definition"] for item in result["vocab_terms"]))
        self.assertTrue(result["vocab_credit"])

    def test_word_knowledge_endpoint_covers_the_deck_without_answer_keys(self):
        payload = self.get_json("/api/afoqt/word-knowledge/questions")
        self.assertEqual(len(payload["questions"]), len(self.web_app.SESSION.vocab.entries))
        self.assertEqual(payload["official_questions"], [])
        self.assertEqual(payload["section_format"]["question_count"], 25)
        self.assertEqual(payload["section_format"]["minutes"], 5)
        self.assertNotIn("correct_choice", payload["questions"][0])
        self.assertNotIn("definition", payload["questions"][0])
        self.assertEqual(len(payload["study_question_ids"]), 20)
        self.assertEqual(len(set(payload["study_question_ids"])), 20)
        self.assertEqual(len(payload["targeted_question_ids"]), 20)
        self.assertEqual(len(payload["unseen_question_ids"]), 20)
        self.assertEqual(len(payload["timed_question_ids"]), 25)

    def test_word_knowledge_correct_answer_updates_shared_mastery(self):
        question = self.web_app.AFOQT_WORD_KNOWLEDGE_BANK.questions[300]
        before = self.web_app.SESSION.progress_manager.ensure_word(question["word"]).copy()
        result = self.post_json(
            "/api/afoqt/word-knowledge/answer",
            {
                "question_id": question["id"],
                "choice": question["correct_choice"],
                "mode": "study",
                "response_seconds": 3.5,
            },
        )
        self.assertTrue(result["correct"])
        self.assertEqual(result["word"], question["word"])
        self.assertEqual(result["definition"], question["definition"])
        self.assertEqual(result["vocab_credit"][0]["credit_type"], "full_vocab_rep")
        self.assertEqual(result["vocab_credit"][0]["points"], 1.0)
        saved = json.loads(self.progress_path.read_text(encoding="utf-8"))["per_word"][question["word"]]
        self.assertEqual(saved["seen_count"], before.get("seen_count", 0) + 1)
        self.assertEqual(saved["correct_count"], before.get("correct_count", 0) + 1)
        self.assertEqual(saved["mastery_score"], before.get("mastery_score", 0) + 1)

    def test_word_knowledge_wrong_answer_records_full_miss_and_diagnostics(self):
        question = self.web_app.AFOQT_WORD_KNOWLEDGE_BANK.questions[301]
        wrong_choice = next(letter for letter in "ABCDE" if letter != question["correct_choice"])
        before = self.web_app.SESSION.progress_manager.ensure_word(question["word"]).copy()
        result = self.post_json(
            "/api/afoqt/word-knowledge/answer",
            {
                "question_id": question["id"],
                "choice": wrong_choice,
                "mode": "targeted",
                "response_seconds": 6.0,
            },
        )
        self.assertFalse(result["correct"])
        self.assertEqual(result["correct_answer"], question["definition"])
        self.assertEqual(result["vocab_credit"][0]["credit_type"], "full_vocab_rep")
        self.assertEqual(result["vocab_credit"][0]["points"], 0.0)
        saved = json.loads(self.progress_path.read_text(encoding="utf-8"))["per_word"][question["word"]]
        self.assertEqual(saved["seen_count"], before.get("seen_count", 0) + 1)
        self.assertEqual(saved["missed_count"], before.get("missed_count", 0) + 1)
        self.assertEqual(saved["mastery_score"], before.get("mastery_score", 0) - 2)
        self.assertIn(question["word"], self.web_app.SESSION.progress["missed_words"])
        self.assertGreaterEqual(result["diagnostics"]["wrong"], 1)

    def test_reading_endpoint_hides_keys_and_returns_all_run_modes(self):
        payload = self.get_json("/api/afoqt/reading-comprehension/questions")
        self.assertEqual(len(payload["questions"]), 50)
        self.assertNotIn("correct_choice", payload["questions"][0])
        self.assertNotIn("explanation", payload["questions"][0])
        self.assertEqual(len(payload["study_question_ids"]), 10)
        self.assertEqual(len(set(payload["study_question_ids"])), 10)
        self.assertEqual(len(payload["targeted_question_ids"]), 10)
        self.assertEqual(len(payload["timed_question_ids"]), 25)
        self.assertEqual(payload["section_format"]["minutes"], 24)

    def test_reading_context_answer_records_skill_and_partial_vocab_credit(self):
        question = self.web_app.AFOQT_READING_BANK.get("afoqt-rc-004")
        word = question["vocab_word"]
        before = self.web_app.SESSION.progress_manager.ensure_word(word).copy()
        result = self.post_json(
            "/api/afoqt/reading-comprehension/answer",
            {
                "question_id": question["id"],
                "choice": question["correct_choice"],
                "mode": "study",
                "response_seconds": 18.0,
            },
        )
        self.assertTrue(result["correct"])
        self.assertEqual(result["question_type"], "vocabulary_in_context")
        self.assertEqual([item["word"] for item in result["vocab_credit"]], [word])
        self.assertEqual(result["vocab_credit"][0]["credit_type"], "partial_vocab_rep")
        after = self.web_app.SESSION.progress_manager.ensure_word(word)
        self.assertGreater(after["mastery_score"], before["mastery_score"])
        skill = next(
            item
            for item in result["diagnostics"]["by_skill"]
            if item["question_type"] == "vocabulary_in_context"
        )
        self.assertEqual(skill["correct"], 1)

    def test_reading_non_vocab_miss_does_not_change_vocabulary_progress(self):
        question = self.web_app.AFOQT_READING_BANK.get("afoqt-rc-001")
        wrong_choice = next(
            letter for letter in "ABCDE" if letter != question["correct_choice"]
        )
        progress_hash = self.file_hash(self.progress_path)
        result = self.post_json(
            "/api/afoqt/reading-comprehension/answer",
            {
                "question_id": question["id"],
                "choice": wrong_choice,
                "mode": "targeted",
                "response_seconds": 22.0,
            },
        )
        self.assertFalse(result["correct"])
        self.assertEqual(result["vocab_credit"], [])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_source_locked_samples_endpoint_is_explicitly_unavailable(self):
        payload = self.get_json("/api/afoqt/official-samples/questions")
        self.assertFalse(payload["available"])
        self.assertEqual(payload["questions"], [])
        self.assertEqual(payload["sections"], [])
        self.assertFalse(payload["summary"]["available"])
        self.assertIn("not included", payload["unavailable_reason"])

    def test_source_locked_sample_answer_is_rejected_without_progress_change(self):
        progress_hash = self.file_hash(self.progress_path)
        result = self.post_json(
            "/api/afoqt/official-samples/answer",
            {
                "question_id": "not-present",
                "choice": "A",
                "mode": "section",
                "response_seconds": 11.5,
            },
        )
        self.assertFalse(result["ok"])
        self.assertFalse(result["available"])
        self.assertIn("unavailable", result["message"])
        self.assertEqual(self.file_hash(self.progress_path), progress_hash)

    def test_review_export_contains_pattern_diagnosis_fields(self):
        script = Path("web/app.js").read_text(encoding="utf-8")
        self.assertIn("## Pattern Diagnosis", script)
        self.assertIn("Relationship confused with", script)
        self.assertIn("Words to send to Word Game", script)
        self.assertIn("Exposure-only words from this miss", script)

    def test_rosetta_daily_ui_uses_the_no_form_workflow(self):
        script = Path("web/app.js").read_text(encoding="utf-8")
        controller = Path("web/rosetta_session_controller.js").read_text(encoding="utf-8")
        self.assertIn("Nothing to type.", script)
        self.assertIn("Start Rosetta", script)
        self.assertIn("I finished with Rosetta", script)
        self.assertIn("I already studied on phone", script)
        self.assertIn('routineKey !== "rosetta_stone"', script)
        self.assertIn("const details = isRosetta ? {}", script)
        self.assertIn("Start Spanish Voice", script)
        self.assertIn("I finished Spanish Voice", script)
        self.assertIn("/api/daily/spanish-voice/complete", script)
        self.assertIn("Optional: Spanish conversation archive", script)
        self.assertIn("Load an existing .txt or .md transcript", script)
        self.assertNotIn("Use copied chat", script)
        self.assertNotIn("function useCopiedSpanishConversation", script)
        self.assertIn("SPANISH_CHATGPT_PROJECT_URL", script)
        self.assertIn("Reply LISTO and wait for Voice.", script)
        self.assertIn("first ask one short question about what I just practiced", script)
        self.assertIn("if I do not know or remember, accept that and continue normally", script)
        self.assertIn("Do not assume or claim my exact Rosetta Stone lesson", script)
        self.assertIn("use short, natural Spanish and cover one idea at a time", script)
        self.assertIn("explain accurately in English", script)
        self.assertIn("never claim I have mastered something", script)
        self.assertIn("do not add or speak a date, time, or timestamp", script)
        self.assertIn("Rebuild review from stored transcript", script)
        self.assertIn("no paste or file is needed", script)
        self.assertIn("Review rebuild pending", script)
        self.assertIn("stored on Hub", script)
        self.assertIn("/api/daily/spanish-conversation/rebuild", script)
        self.assertIn("async function rebuildSpanishConversation()", script)
        self.assertIn('target="_blank"', script)
        self.assertIn('rel="noopener"', script)
        self.assertIn("async function copySpanishConversationStarter()", script)
        self.assertIn("openTrackedRosettaTab", script)
        self.assertIn("finishRosettaAfterTabClosed", script)
        self.assertIn("createRosettaSessionController", controller)

    def test_health_recent_workouts_are_collapsed_by_default(self):
        script = Path("web/app.js").read_text(encoding="utf-8")
        styles = Path("web/styles.css").read_text(encoding="utf-8")
        workout_panel = script.split("function renderHealthWorkoutPanel", 1)[1].split(
            "function renderHealthWorkoutCard",
            1,
        )[0]

        self.assertIn('<details class="stats-section health-workout-panel">', workout_panel)
        self.assertIn('<summary class="health-workout-summary">', workout_panel)
        self.assertNotIn("<details open", workout_panel)
        self.assertIn(".health-workout-panel[open] .health-workout-chevron", styles)

    def test_health_active_zone_panel_uses_section_separator(self):
        script = Path("web/app.js").read_text(encoding="utf-8")
        active_zone_panel = script.split(
            "function renderHealthActiveZoneMinutesPanel",
            1,
        )[1].split("function renderHealthLoadDot", 1)[0]

        self.assertIn(
            '<section class="stats-section health-load-section">',
            active_zone_panel,
        )
        self.assertIn(
            '<div class="health-load-panel ${escapeHtml(status)}">',
            active_zone_panel,
        )
        self.assertNotIn('<section class="health-load-panel', active_zone_panel)

    def get_json(self, path):
        with urlopen(f"{self.base_url}{path}", timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))

    def post_json(self, path, payload):
        request = Request(
            f"{self.base_url}{path}",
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
