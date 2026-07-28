import base64
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from shared_chat import ChatGPTShareImporter, SharedChatImportError


DEFAULT_LM_STUDIO_ENDPOINT = "http://127.0.0.1:1234/v1/chat/completions"
MAX_AUDIO_BYTES = 32 * 1024 * 1024
MAX_AUDIO_MB = MAX_AUDIO_BYTES // (1024 * 1024)
MAX_LM_SOURCE_CHARS = 6000
DEFAULT_SPANISH_LM_SOURCE_CHARS = 12000
MIN_SPANISH_LM_SOURCE_CHARS = 4000
MAX_SPANISH_LM_SOURCE_CHARS = 12000
DEFAULT_SPANISH_LM_CONTEXT_TOKENS = 16384
MIN_SPANISH_LM_CONTEXT_TOKENS = 8192
MAX_SPANISH_LM_CONTEXT_TOKENS = 131072
SPANISH_LM_CONTEXT_RESERVE_TOKENS = 256
SPANISH_EVIDENCE_MAX_TOKENS = 1400
SPANISH_AUDIT_MAX_TOKENS = 1000
SPANISH_REDUCTION_MAX_TOKENS = 450
SPANISH_FINAL_MAX_TOKENS = 2800
SPANISH_FINAL_REPAIR_RESERVE_BYTES = 640
SPANISH_REASONING_EFFORT = "none"
SPANISH_TEMPERATURE = 0.0
SPANISH_STRUCTURED_MAX_WORDS = 500
SPANISH_RENDERED_MAX_WORDS = 650
SPANISH_MAX_EVIDENCE_QUOTE_CHARS = 320
SPANISH_MATERIALIZED_EVIDENCE_CHARS = 160
SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION = (
    "The previous response contained no visible answer. Respond immediately in the visible answer field with "
    "only the requested output. Do not analyze, reason, explain your process, or emit hidden thinking."
)
MAX_READING_EXCERPT_CHARS = 3600
MAX_READING_SYNTHESIS_SOURCE_CHARS = 7600
MAX_OBSIDIAN_INDEX_LINKS = 2
MAX_OBSIDIAN_TAG_LINKS = 5
DEFAULT_OBSIDIAN_SPANISH_FOLDER = "2 - Source Material/Spanish/Conversations"
LEGACY_OBSIDIAN_SPANISH_FOLDER = "6 - Full Notes/Spanish"
DEFAULT_OBSIDIAN_SPANISH_ROOT = "2 - Source Material/Spanish"
SPANISH_REVIEW_HEADINGS = (
    "What I Was Trying to Say",
    "Main Distinction",
    "What I Produced vs. What the Coach Supplied",
    "Corrections Worth Remembering",
    "Words I Stopped On",
    "Glue Words and Sentence Frames",
    "Memory Connections",
    "Current Learning Status",
    "Next Conversation",
)
SPANISH_UNCERTAINTY_MARKERS = (
    "don't know",
    "do not know",
    "don't understand",
    "do not understand",
    "i forget",
    "don't remember",
    "do not remember",
    "difference between",
    "i was guessing",
    "i'm guessing",
    "help me understand",
)
SPANISH_POSITIVE_UNDERSTANDING_MARKERS = (
    "i understand now",
    "now i understand",
    "that makes sense",
    "i get it now",
    "i got it now",
)
SPANISH_STUDY_AID_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "spanish_conversation_study_aid",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "intended_meaning": {"type": "string", "maxLength": 320},
                "natural_spanish": {"type": "string", "maxLength": 240},
                "english": {"type": "string", "maxLength": 320},
                "main_distinction": {"type": "string", "maxLength": 420},
                "main_evidence_id": {"type": "string", "maxLength": 8},
                "learner_produced": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "evidence_id": {"type": "string", "maxLength": 8},
                            "note": {"type": "string", "maxLength": 240},
                        },
                        "required": ["evidence_id", "note"],
                    },
                },
                "coach_supplied": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "evidence_id": {"type": "string", "maxLength": 8},
                            "note": {"type": "string", "maxLength": 240},
                        },
                        "required": ["evidence_id", "note"],
                    },
                },
                "corrections": {
                    "type": "array",
                    "maxItems": 6,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "evidence_id": {"type": "string", "maxLength": 8},
                            "correction": {"type": "string", "maxLength": 240},
                            "reason": {"type": "string", "maxLength": 240},
                        },
                        "required": ["evidence_id", "correction", "reason"],
                    },
                },
                "stopped_items": {
                    "type": "array",
                    "maxItems": 12,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "item": {"type": "string", "maxLength": 100},
                            "source_form": {"type": "string", "maxLength": 100},
                            "meaning": {"type": "string", "maxLength": 240},
                            "uncertainty_id": {"type": "string", "maxLength": 8},
                        },
                        "required": [
                            "item",
                            "source_form",
                            "meaning",
                            "uncertainty_id",
                        ],
                    },
                },
                "glue_items": {
                    "type": "array",
                    "maxItems": 6,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "item": {"type": "string", "maxLength": 120},
                            "meaning": {"type": "string", "maxLength": 240},
                            "evidence_id": {"type": "string", "maxLength": 8},
                        },
                        "required": ["item", "meaning", "evidence_id"],
                    },
                },
                "memory_connections": {
                    "type": "array",
                    "maxItems": 3,
                    "items": {"type": "string", "maxLength": 260},
                },
                "understood": {
                    "type": "array",
                    "maxItems": 4,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "claim": {"type": "string", "maxLength": 240},
                            "evidence_id": {"type": "string", "maxLength": 8},
                        },
                        "required": ["claim", "evidence_id"],
                    },
                },
                "needs_practice": {
                    "type": "array",
                    "maxItems": 6,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "claim": {"type": "string", "maxLength": 240},
                            "evidence_id": {"type": "string", "maxLength": 8},
                        },
                        "required": ["claim", "evidence_id"],
                    },
                },
                "next_targets": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {"type": "string", "maxLength": 200},
                },
            },
            "required": [
                "intended_meaning",
                "natural_spanish",
                "english",
                "main_distinction",
                "main_evidence_id",
                "learner_produced",
                "coach_supplied",
                "corrections",
                "stopped_items",
                "glue_items",
                "memory_connections",
                "understood",
                "needs_practice",
                "next_targets",
            ],
        },
    },
}
DEFAULT_READING_TEMPLATE = (
    "{{date}} {{time}}\n\n"
    "Status:\n\n"
    "Tags:\n\n"
    "{{Title}}\n\n"
    "References"
)
DEFAULT_READING_PERSONAL_CONTEXT = (
    "Money Man is the reader's algorithmic-trading research project. It covers gridbot "
    "backtesting, mean-reversion assumptions, inventory, fees, drawdown, capital allocation, "
    "chronological validation, and possible future L2 order-book research. Mention it only when "
    "the reading tests a real project assumption, metric, warning, or research direction."
)
READING_SUMMARY_SYSTEM_PROMPT = (
    "Create a faithful learning record, not a polished book report. Untangle the reader's dictated or "
    "typed ramble without summarizing away their explanations, uncertainty, self-corrections, examples, "
    "comparisons, questions, project connections, or emotional reactions that reveal cognitive load. "
    "Use importance-based chunking: establish a backbone, explain why ideas matter, group concepts by "
    "meaningful relationships, and show clean inter-chunk relationships instead of an unordered term list. "
    "Treat every proposed structure as the reader's current working model, not final mastery. "
    "The READER TRANSCRIPT is evidence of what the reader thought. SOURCE-PAGE CONTEXT is verification "
    "evidence for what the book said. Never turn speculation into a book claim, invent examples, add generic "
    "filler, or silently repair technical wording. Put a source-confirmed repair in Correction Log with the "
    "original phrase, corrected phrase, and confidence. Without source confirmation, keep the term uncertain. "
    "Answer each question that can be resolved from source context or reliable general knowledge. Clearly "
    "distinguish a source-grounded answer from background explanation when that distinction matters. Put only "
    "questions that genuinely require later pages or verification in Questions Still Open, ordered as: "
    "foundation, relationship/comparison, then individual technical detail. Do not duplicate answered questions. "
    "Do not label ordinary confusion, curiosity, or overwhelm as a misunderstanding. "
    "Start with exactly these two taxonomy lines using Obsidian links, never hashtags or YAML:\n"
    "Indexes:[[Broad Index]]\nTags:[[Specific Concept]][[Another Concept]]\n"
    "Choose one or two durable broad indexes and two to five reusable tags. Prefer existing names. Include "
    "one book/source tag when useful, one to three durable concept tags, and a project tag only for a genuine "
    "connection. Do not make a tag for every named test or minor term. "
    "Then use these Markdown headings in order: Backbone; My Current Understanding; Concept Map; Important "
    "Details; Reader Reactions; Questions Answered; Possible Misunderstandings or Uncertain Terms; Project or "
    "Real-World Connection; Correction Log; Questions Still Open; Recall Check; Follow-Ups. Backbone is two to "
    "four sentences about the central structure, importance, and larger topic. Concept Map uses short nested "
    "bullets or ASCII arrows to show relationships. Questions Answered gives direct teaching with a small example "
    "or contrast when useful. Recall Check contains three to six higher-order prompts with short answers, favoring "
    "why, relationships, assumptions, explanation without jargon, and real application over name-a-list recall. "
    "Follow-Ups contains only useful next reading or verification work. Omit an optional heading only when it has "
    "no meaningful material."
)
SPANISH_EVIDENCE_SYSTEM_PROMPT = (
    "You are stage 1 of a small Spanish-conversation review pipeline. Extract evidence only. This was a "
    "conversation, not a vocabulary quiz. Return a compact bullet ledger that clearly separates: learner intent; "
    "Spanish the learner produced independently; language or explanations supplied by the coach; explicit repair "
    "or correction moments; words and glue/function words where the learner stopped; and possible ASR errors. "
    "Quote short Spanish fragments exactly when useful. For chunked input, prefix every evidence bullet with the "
    "provided chunk number so later stages can trace it, and preserve exact quoted spans. Treat the coach's "
    "explanations and praise as claims, not "
    "ground truth. Do not infer pronunciation from text, infer mastery from encouragement, invent Rosetta Stone "
    "content, or silently repair uncertain speech. Ignore page chrome, product labels, navigation, buttons, the "
    "Voice-ended marker, and displayed duration."
)
SPANISH_ACCURACY_AUDIT_SYSTEM_PROMPT = (
    "You are stage 2 of a small Spanish-conversation review pipeline. Audit the evidence ledger for Spanish and "
    "coach-claim accuracy. Return a compact, self-contained audited ledger for the final writer. Keep learner "
    "intent, independently produced Spanish, coach-supplied language, and ASR uncertainty separate. Check grammar, "
    "word meaning, conjugation, and natural phrasing; label uncertain items instead of guessing. A tutor explanation "
    "is evidence, not ground truth. Do not infer pronunciation from a text transcript or mastery from generic praise. "
    "Call out useful high-frequency glue/function words and sentence frames, including articles, pronouns, "
    "prepositions, conjunctions, and short linking phrases such as así que, ya, al, and que when present. Memory "
    "hooks may use sound, spelling, contrast, or a "
    "personal image, but must never claim a false etymology. Add no drills, Rosetta content, or page chrome."
)
SPANISH_CONVERSATION_SYSTEM_PROMPT = (
    "You are stage 3 of a small Spanish-conversation review pipeline. Return only the structured study-aid data "
    "required by the supplied JSON schema; Python owns the Markdown layout. Keep the result concise and useful in "
    "plain English, with short Spanish examples. Python supplies an evidence catalog. Use only its exact IDs: L IDs "
    "for learner turns, C IDs for coach turns, and U IDs for learner uncertainty excerpts. main_evidence_id must be "
    "the U ID for the learner's central explicit question or confusion when one exists; if no U IDs exist, use the "
    "most relevant L ID. learner_produced, corrections, "
    "understood, and needs_practice take L evidence IDs; coach_supplied takes C evidence IDs; glue_items may take an L "
    "or C evidence ID. Follow the supplied stopped_items shape exactly: when it is grouped by U keys, put each "
    "questioned item under its required U key and do not repeat the U ID inside the item. Never write or paraphrase "
    "an evidence quote yourself. "
    "Keep learner-produced language strictly separate from coach-supplied language. A correction may be your "
    "accuracy-audited recommendation, but never claim the coach supplied it. Cover the central uncertainty and every "
    "learner-uncertainty excerpt with a positive stopped_items minimum; zero-minimum excerpts are optional supporting "
    "evidence. Put explicitly questioned words in stopped_items and obey every per-excerpt minimum. "
    "Use source_form for the exact learner/ASR wording; when its schema supplies an enum, copy one value exactly. "
    "Each stopped item's meaning must define that selected source_form, not a different nearby word. Keep item equal "
    "to source_form unless the coach explicitly supports the corrected spelling or intended form; do not infer a mapping "
    "merely because two words occur in the same turn. Use item for the corrected target only when the intended word "
    "is clear; do not relabel an unasked production error as a word the learner stopped to ask about. The main_distinction "
    "must answer the central comparison directly by naming and explaining the compared forms, not merely name a broad "
    "grammar category. Preserve the learner's intended time and facts in natural_spanish; do not add tomorrow or another "
    "unstated detail. Treat function/glue words "
    "as meaningful learning targets. Memory connections are optional; use an empty array instead of inventing one. "
    "Claims in understood require a learner evidence ID that demonstrates the claim after or during repair. Never use "
    "generic praise or claim mastery, fluency, confidence, or ease. next_targets must contain exactly three specific "
    "conversation targets phrased as bounded use, contrast, or recall practice, never as mastering a topic. Keep all field "
    "values together under 500 words and keep each explanation to one short "
    "sentence. Do not include page chrome, raw transcript blocks, flashcards, quizzes, or unrelated words."
)
ALLOWED_AUDIO_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
}


class ReadingNoteError(RuntimeError):
    pass


class _ChatCompletionText(str):
    """Visible completion text with non-content response diagnostics attached."""

    def __new__(cls, value, diagnostics=None):
        instance = super().__new__(cls, value)
        instance.response_diagnostics = dict(diagnostics or {})
        return instance


class ReadingNoteProcessor:
    """Stores browser recordings and processes them on the Study Hub computer."""

    def __init__(self, store, audio_dir="data/reading_audio", timeout=120):
        self.store = store
        self.audio_dir = Path(audio_dir)
        self.timeout = timeout
        self.lm_endpoint = os.environ.get("CODEX_NOTES_ENDPOINT", DEFAULT_LM_STUDIO_ENDPOINT)
        self.lm_model = os.environ.get("CODEX_NOTES_MODEL", "").strip()
        self.spanish_lm_source_chars = self._bounded_environment_integer(
            "CODEX_SPANISH_LM_SOURCE_CHARS",
            DEFAULT_SPANISH_LM_SOURCE_CHARS,
            MIN_SPANISH_LM_SOURCE_CHARS,
            MAX_SPANISH_LM_SOURCE_CHARS,
        )
        self.spanish_lm_context_tokens = self._bounded_environment_integer(
            "CODEX_SPANISH_LM_CONTEXT_TOKENS",
            DEFAULT_SPANISH_LM_CONTEXT_TOKENS,
            MIN_SPANISH_LM_CONTEXT_TOKENS,
            MAX_SPANISH_LM_CONTEXT_TOKENS,
        )
        self.reading_personal_context = os.environ.get(
            "CODEX_READING_PERSONAL_CONTEXT",
            DEFAULT_READING_PERSONAL_CONTEXT,
        ).strip()
        self.whisper_model_name = os.environ.get("CODEX_WHISPER_MODEL", "base.en").strip()
        self.whisper_device = os.environ.get("CODEX_WHISPER_DEVICE", "auto").strip().lower()
        self.whisper_compute = os.environ.get("CODEX_WHISPER_COMPUTE", "default").strip()
        self.ffmpeg_path = os.environ.get("CODEX_FFMPEG_PATH", "").strip() or shutil.which("ffmpeg") or ""
        self.trim_silence = (
            os.environ.get("CODEX_AUDIO_TRIM_SILENCE", "1").strip().lower()
            not in {"0", "false", "no", "off"}
        )
        self.trim_filter = os.environ.get("CODEX_AUDIO_TRIM_FILTER", "").strip() or (
            "silenceremove="
            "start_periods=1:start_duration=0.35:start_threshold=-45dB:"
            "stop_periods=-1:stop_duration=2:stop_threshold=-45dB:stop_silence=0.3"
        )
        self._whisper_model = None
        self._whisper_lock = threading.Lock()
        self.shared_chat_importer = ChatGPTShareImporter()
        self._validate_local_endpoint(self.lm_endpoint)
        self._spanish_note_migration = {"status": "not_run", "count": 0}

    def status(self):
        return {
            "whisper_installed": importlib.util.find_spec("faster_whisper") is not None,
            "whisper_model": self.whisper_model_name,
            "whisper_device": self.whisper_device,
            "ffmpeg_available": bool(self.ffmpeg_path),
            "silence_trim_enabled": bool(self.ffmpeg_path and self.trim_silence),
            "upload_limit_mb": MAX_AUDIO_MB,
            "lm_studio_endpoint": self.lm_endpoint,
            "spanish_lm_context_tokens": self.spanish_lm_context_tokens,
            "obsidian_configured": bool(os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()),
            "spanish_note_migration": dict(self._spanish_note_migration),
            "book_choices": self.book_choices(),
            "books_folder": os.environ.get(
                "CODEX_OBSIDIAN_BOOKS_FOLDER", "2 - Source Material/Books"
            ).strip(),
            "recording_note": (
                "Direct recording needs a secure browser context. Audio-file capture remains available."
            ),
        }

    def migrate_legacy_spanish_notes(self):
        """Run the explicit Hub-startup migration and retain its redacted status."""
        self._spanish_note_migration = self._migrate_legacy_spanish_notes()
        return dict(self._spanish_note_migration)

    def save_audio(self, session_id: str, data_url: str, duration_seconds=0):
        mime_type, audio_bytes = self._decode_audio(data_url)
        bundle = self.store.session_bundle(session_id)
        if bundle["session"]["routine_key"] != "kindle":
            raise ReadingNoteError("Voice notes are currently attached to Kindle reading sessions.")
        session_dir = self.audio_dir / self._safe_token(session_id)
        session_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.now().strftime('%H%M%S-%f')}{ALLOWED_AUDIO_TYPES[mime_type]}"
        audio_path = session_dir / filename
        audio_path.write_bytes(audio_bytes)
        note = self.store.add_audio_note(
            session_id,
            str(audio_path),
            mime_type=mime_type,
            duration_seconds=duration_seconds,
            file_size_bytes=len(audio_bytes),
        )
        try:
            note = self.transcribe(note["note_id"])
            return {"note": note, "transcribed": True, "message": "Voice note transcribed locally."}
        except ReadingNoteError as exc:
            note = self.store.set_note_status(
                note["note_id"],
                "transcription_failed",
                {"transcription_error": str(exc)},
            )
            return {
                "note": note,
                "transcribed": False,
                "message": f"Audio saved on the Hub computer. {exc}",
            }

    def transcribe(self, note_id: str):
        note = self.store.get_note(note_id)
        bundle = self.store.session_bundle(note["session_id"])
        source = next(
            (item for item in bundle["notes"] if item["note_id"] == note_id),
            None,
        )
        if not source or not source["has_audio"]:
            raise ReadingNoteError("This note has no recording to transcribe.")
        with self.store.connect() as connection:
            row = connection.execute(
                "SELECT audio_path FROM reading_notes WHERE note_id = ?",
                (note_id,),
            ).fetchone()
        audio_path = Path(row["audio_path"])
        if not audio_path.exists():
            raise ReadingNoteError("The saved recording could not be found.")
        transcription_path = self._prepare_transcription_audio(note_id, audio_path)
        try:
            model = self._get_whisper_model()
            transcript = self._run_transcription(model, transcription_path)
        except Exception as exc:
            if not self._can_fallback_to_cpu(exc):
                error = ReadingNoteError(f"Whisper could not read this recording: {exc}")
                self.store.set_note_status(
                    note_id,
                    "transcription_failed",
                    {"transcription_error": str(error)},
                )
                raise error from exc
            try:
                transcript = self._run_transcription(
                    self._get_whisper_model(force_cpu=True),
                    transcription_path,
                )
            except Exception as cpu_exc:
                error = ReadingNoteError(
                    f"Whisper GPU startup failed ({exc}); CPU fallback also failed: {cpu_exc}"
                )
                self.store.set_note_status(
                    note_id,
                    "transcription_failed",
                    {"transcription_error": str(error)},
                )
                raise error from cpu_exc
        if not transcript:
            error = ReadingNoteError("Whisper did not detect speech in this recording.")
            self.store.set_note_status(
                note_id,
                "transcription_failed",
                {"transcription_error": str(error)},
            )
            raise error
        return self.store.set_note_transcript(note_id, transcript)

    def transcribe_session(self, session_id: str):
        bundle = self.store.session_bundle(session_id)
        results = []
        errors = []
        for note in bundle["notes"]:
            if note["note_type"] != "audio" or note["text"]:
                continue
            try:
                results.append(self.transcribe(note["note_id"]))
            except ReadingNoteError as exc:
                errors.append(str(exc))
        return {
            "notes": results,
            "message": (
                f"Transcribed {len(results)} saved voice note{'s' if len(results) != 1 else ''}."
                if results
                else (errors[0] if errors else "No untranscribed voice notes remain.")
            ),
        }

    def summarize(self, session_id: str, reading_context=None):
        bundle = self._with_reading_context(
            self.store.session_bundle(session_id),
            reading_context,
        )
        source_notes = [
            (
                f"{('Voice note' if note['note_type'] == 'audio' else 'Typed note')} "
                f"{note['created_at'][11:16]}:\n{note['text'].strip()}"
            )
            for note in bundle["notes"]
            if note["note_type"] in {"text", "audio"} and note["text"].strip()
        ]
        if not source_notes:
            raise ReadingNoteError("Add or transcribe at least one reading note before summarizing.")
        details = bundle["session"]["details"]
        summary = self._summarize_reading_notes(details, source_notes)
        if not summary:
            raise ReadingNoteError("LM Studio returned an empty reading summary.")
        note = self.store.set_summary(session_id, summary)
        return {"summary": summary, "note": note, "model": self.lm_model or "auto"}

    def export(self, session_id: str, reading_context=None):
        bundle = self._with_reading_context(
            self.store.session_bundle(session_id),
            reading_context,
        )
        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        vault_path = None
        template_text = ""
        template_path = ""
        taxonomy_catalog = {"indexes": [], "tags": []}
        if vault:
            vault_path = Path(vault).expanduser().resolve()
            if not vault_path.is_dir():
                raise ReadingNoteError("CODEX_OBSIDIAN_VAULT does not point to an existing folder.")
            template_text, template_path = self._reading_template(vault_path)
            taxonomy_catalog = self._obsidian_taxonomy_catalog(vault_path)
        details = bundle["session"]["details"]
        summary = self._latest_summary(bundle)
        taxonomy = self._summary_taxonomy(summary, details)
        taxonomy = self._canonicalize_taxonomy(taxonomy, taxonomy_catalog)
        markdown = self.build_markdown(
            bundle,
            template_text=template_text,
            taxonomy=taxonomy,
        )
        output_path = ""
        taxonomy_result = {
            "created_tag_paths": [],
            "created_index_paths": [],
            "taxonomy_warnings": [],
        }
        if vault_path is not None:
            books_folder = os.environ.get(
                "CODEX_OBSIDIAN_BOOKS_FOLDER", "2 - Source Material/Books"
            ).strip()
            title = self._safe_filename(details.get("book_title", "Reading Session"))
            output_dir = self._vault_subdir(vault_path, books_folder) / title
            output_dir = output_dir.resolve()
            self._confirm_inside_vault(vault_path, output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            filename = self._reading_export_filename(bundle, title)
            output_file = output_dir / filename
            output_file.write_text(markdown, encoding="utf-8")
            self._remove_replaced_reading_export(
                vault_path,
                bundle["session"].get("obsidian_path", ""),
                output_file,
                session_id,
            )
            output_path = str(output_file)
            self.store.set_obsidian_path(session_id, output_path)
            taxonomy_result = self._ensure_obsidian_taxonomy(vault_path, taxonomy)
        return {
            "markdown": markdown,
            "obsidian_path": output_path,
            "template_path": template_path,
            **taxonomy_result,
        }

    @staticmethod
    def _with_reading_context(bundle, reading_context):
        if not reading_context:
            return bundle
        return {
            **bundle,
            "session": {
                **bundle["session"],
                "details": {
                    **bundle["session"].get("details", {}),
                    **dict(reading_context),
                },
            },
        }

    @classmethod
    def _reading_export_filename(cls, bundle, title):
        session = bundle["session"]
        details = session.get("details", {})
        local_date = session["local_date"]
        suffix = session["session_id"][-6:]
        raw_section_title = str(details.get("reading_section_title", "")).strip()
        section_title = cls._safe_filename(raw_section_title) if raw_section_title else ""
        section_order = cls._positive_int(details.get("reading_section_order", 0))
        page = cls._reading_page(details)
        if section_title:
            prefix = f"{section_order:03d}" if section_order else f"Page {page:04d}"
            return f"{prefix} - {section_title} - {local_date} - {suffix}.md"
        if page:
            return f"Page {page:04d} - {local_date} - {suffix}.md"
        return f"{local_date} {title} {suffix}.md"

    @staticmethod
    def _positive_int(value):
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _reading_page(details):
        direct = ReadingNoteProcessor._positive_int(details.get("reading_end_page", 0))
        if direct:
            return direct
        for key in ("end_position", "current_position"):
            match = re.search(r"\bpage\s*(\d+)\b", str(details.get(key, "")), flags=re.IGNORECASE)
            if match:
                return max(1, int(match.group(1)))
        return 0

    @classmethod
    def _remove_replaced_reading_export(
        cls,
        vault_path,
        previous_path,
        output_file,
        session_id,
    ):
        if not previous_path:
            return
        try:
            previous_file = Path(previous_path).expanduser().resolve()
            output_file = output_file.resolve()
        except OSError:
            return
        if previous_file == output_file or not previous_file.is_file():
            return
        if session_id[-6:] not in previous_file.stem:
            return
        try:
            cls._confirm_inside_vault(vault_path, previous_file)
        except ReadingNoteError:
            return
        try:
            previous_file.unlink()
        except OSError:
            return

    @staticmethod
    def _latest_summary(bundle):
        return next(
            (
                note["text"]
                for note in reversed(bundle.get("notes", []))
                if note.get("note_type") == "summary"
            ),
            "",
        )

    @classmethod
    def _summary_taxonomy(cls, summary, details=None):
        details = details or {}
        indexes = cls._taxonomy_field_links(
            summary,
            r"Index(?:es)?",
            MAX_OBSIDIAN_INDEX_LINKS,
        )
        tags = cls._taxonomy_field_links(
            summary,
            r"Tags?",
            MAX_OBSIDIAN_TAG_LINKS,
        )
        fallback_indexes, fallback_tags = cls._fallback_taxonomy(details)
        if not indexes:
            indexes = fallback_indexes
        if not tags:
            tags = fallback_tags
        index_keys = {name.casefold() for name in indexes}
        tags = [name for name in tags if name.casefold() not in index_keys] or fallback_tags
        return {
            "indexes": cls._dedupe_names(indexes)[:MAX_OBSIDIAN_INDEX_LINKS],
            "tags": cls._dedupe_names(tags)[:MAX_OBSIDIAN_TAG_LINKS],
        }

    @classmethod
    def _canonicalize_taxonomy(cls, taxonomy, catalog):
        index_names = {name.casefold(): name for name in catalog.get("indexes", [])}
        tag_names = {name.casefold(): name for name in catalog.get("tags", [])}
        indexes = [
            index_names.get(name.casefold(), name)
            for name in taxonomy.get("indexes", [])
        ]
        tags = [tag_names.get(name.casefold(), name) for name in taxonomy.get("tags", [])]
        return {
            "indexes": cls._dedupe_names(indexes)[:MAX_OBSIDIAN_INDEX_LINKS],
            "tags": cls._dedupe_names(tags)[:MAX_OBSIDIAN_TAG_LINKS],
        }

    @classmethod
    def _taxonomy_field_links(cls, summary, label_pattern, limit):
        match = re.search(
            rf"(?im)^\s*(?:[-*]\s*)?{label_pattern}\s*:\s*(.*?)\s*$",
            str(summary or ""),
        )
        if not match:
            return []
        value = match.group(1)
        candidates = re.findall(r"\[\[([^\]\n]+)\]\]", value)
        if not candidates:
            candidates = re.split(r"[,;|]", value)
        names = [cls._normalize_taxonomy_name(candidate) for candidate in candidates]
        return cls._dedupe_names(name for name in names if name)[:limit]

    @classmethod
    def _normalize_taxonomy_name(cls, value):
        name = str(value or "").split("|", 1)[0].split("#", 1)[0].strip()
        if not name:
            return ""
        name = name.replace("\\", "/").rsplit("/", 1)[-1]
        name = cls._safe_filename(name)
        if name.casefold() in {"n a", "na", "none", "untagged"}:
            return ""
        return name

    @staticmethod
    def _dedupe_names(names):
        result = []
        seen = set()
        for name in names:
            key = str(name).casefold()
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(str(name))
        return result

    @classmethod
    def _fallback_taxonomy(cls, details):
        title = str(details.get("book_title", "Reading")).strip()
        section = str(details.get("reading_section_title", "")).strip()
        haystack = f"{title} {section} {details.get('reading_author', '')}".casefold()
        index_rules = (
            ("Quantitative Finance", ("trading", "finance", "portfolio", "market", "cointegration")),
            ("Machine Learning", ("machine learning", "neural", "classification", "regression")),
            ("Computer Science", ("algorithm", "programming", "computer", "data structure")),
            ("Math", ("math", "algebra", "calculus", "geometry", "statistics")),
            ("Languages", ("language", "vocabulary", "latin", "gre word")),
        )
        index_name = next(
            (name for name, tokens in index_rules if any(token in haystack for token in tokens)),
            "Learning System",
        )
        generic_sections = {"", "preface", "introduction", "foreword", "prologue"}
        tags = [cls._normalize_taxonomy_name(title)]
        if section.casefold() not in generic_sections:
            section_tag = re.sub(
                r"(?i)^(?:chapter|section|part|unit)\s+[A-Za-z0-9.:-]+\s*[:.-]?\s*",
                "",
                section,
            ).strip()
            tags.append(cls._normalize_taxonomy_name(section_tag))
        tags = cls._dedupe_names(name for name in tags if name)
        return [index_name], tags[:MAX_OBSIDIAN_TAG_LINKS] or ["Reading"]

    @classmethod
    def _indexes_for_tag(cls, tag_name, default_indexes):
        normalized = str(tag_name or "").casefold()
        if normalized == "money man":
            return ["Projects", "Quantitative Finance"]
        rules = (
            (
                "Quantitative Finance",
                (
                    "algorithmic trading",
                    "mean reversion",
                    "stationarity",
                    "cointegration",
                    "portfolio",
                    "market microstructure",
                    "gridbot",
                ),
            ),
            ("Machine Learning", ("machine learning", "neural", "classification", "regression")),
            ("Computer Science", ("algorithm", "programming", "data structure", "database")),
            ("Math", ("algebra", "calculus", "geometry", "number theory")),
            ("Languages", ("language", "vocabulary", "latin", "gre")),
        )
        for index_name, tokens in rules:
            if any(token in normalized for token in tokens):
                return [index_name]
        return list(default_indexes) or ["Learning System"]

    def _reading_template(self, vault_path):
        relative_path = os.environ.get(
            "CODEX_OBSIDIAN_READING_TEMPLATE",
            "5 - Templates/Main Note.md",
        ).strip()
        template_path = (vault_path / self._safe_folder(relative_path)).resolve()
        try:
            self._confirm_inside_vault(vault_path, template_path)
            if not template_path.is_file() or template_path.stat().st_size > 64 * 1024:
                return "", ""
            return template_path.read_text(encoding="utf-8-sig"), str(template_path)
        except (OSError, UnicodeError, ReadingNoteError):
            return "", ""

    @staticmethod
    def _strip_taxonomy_lines(summary):
        lines = [
            line
            for line in str(summary or "").splitlines()
            if not re.match(r"(?i)^\s*(?:[-*]\s*)?(?:Index(?:es)?|Tags?)\s*:", line)
        ]
        return "\n".join(lines).strip()

    def _ensure_obsidian_taxonomy(self, vault_path, taxonomy):
        tags_folder = os.environ.get("CODEX_OBSIDIAN_TAGS_FOLDER", "3 - tags").strip()
        indexes_folder = os.environ.get("CODEX_OBSIDIAN_INDEXES_FOLDER", "4 - Indexes").strip()
        tags_root = self._vault_subdir(vault_path, tags_folder)
        indexes_root = self._vault_subdir(vault_path, indexes_folder)
        created_tag_paths = []
        created_index_paths = []
        warnings = []
        try:
            tags_root.mkdir(parents=True, exist_ok=True)
            indexes_root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return {
                "created_tag_paths": [],
                "created_index_paths": [],
                "taxonomy_warnings": [f"Obsidian taxonomy folders could not be prepared: {exc}"],
            }

        indexes = taxonomy.get("indexes", [])
        tags = taxonomy.get("tags", [])
        existing_index_names = {
            name.casefold(): name
            for name in self._obsidian_taxonomy_catalog(vault_path).get("indexes", [])
        }
        tag_indexes = {
            name: [
                existing_index_names.get(index.casefold(), index)
                for index in self._indexes_for_tag(name, indexes)
            ]
            for name in tags
        }
        required_indexes = self._dedupe_names(
            [*indexes, *(index for names in tag_indexes.values() for index in names)]
        )
        for name in required_indexes:
            path = (indexes_root / f"{self._safe_filename(name)}.md").resolve()
            try:
                self._confirm_inside_vault(vault_path, path)
                try:
                    path.open("x", encoding="utf-8").close()
                except FileExistsError:
                    pass
                else:
                    created_index_paths.append(str(path))
            except OSError as exc:
                warnings.append(f"Index {name} was not created: {exc}")

        for name in tags:
            path = (tags_root / f"{self._safe_filename(name)}.md").resolve()
            index_links = "".join(f"[[{index}]]" for index in tag_indexes[name])
            try:
                self._confirm_inside_vault(vault_path, path)
                try:
                    with path.open("x", encoding="utf-8") as tag_file:
                        tag_file.write(f"{index_links}\n" if index_links else "")
                except FileExistsError:
                    pass
                else:
                    created_tag_paths.append(str(path))
            except OSError as exc:
                warnings.append(f"Tag {name} was not created: {exc}")
        return {
            "created_tag_paths": created_tag_paths,
            "created_index_paths": created_index_paths,
            "taxonomy_warnings": warnings,
        }

    def _obsidian_taxonomy_catalog(self, vault_path=None):
        if vault_path is None:
            vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
            if not vault:
                return {"indexes": [], "tags": []}
            vault_path = Path(vault).expanduser().resolve()
        if not vault_path.is_dir():
            return {"indexes": [], "tags": []}
        result = {}
        folders = {
            "indexes": os.environ.get("CODEX_OBSIDIAN_INDEXES_FOLDER", "4 - Indexes").strip(),
            "tags": os.environ.get("CODEX_OBSIDIAN_TAGS_FOLDER", "3 - tags").strip(),
        }
        for key, folder in folders.items():
            try:
                root = self._vault_subdir(vault_path, folder)
                names = [path.stem for path in root.glob("*.md") if path.is_file()]
            except (OSError, ReadingNoteError):
                names = []
            result[key] = sorted(self._dedupe_names(names), key=str.casefold)[:80]
        return result

    def export_routine(self, session_id: str):
        bundle = self.store.session_bundle(session_id)
        session = bundle["session"]
        if session["routine_key"] == "kindle":
            return self.export(session_id)
        markdown = self.build_routine_markdown(bundle)
        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        output_path = ""
        if vault:
            vault_path = Path(vault).expanduser().resolve()
            if not vault_path.is_dir():
                raise ReadingNoteError("CODEX_OBSIDIAN_VAULT does not point to an existing folder.")
            daily_folder = os.environ.get(
                "CODEX_OBSIDIAN_DAILY_FOLDER", "6 - Full Notes/CodexDaily"
            ).strip()
            routine_name = self._safe_filename(bundle["routine"]["name"])
            output_dir = (self._vault_subdir(vault_path, daily_folder) / routine_name).resolve()
            self._confirm_inside_vault(vault_path, output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{session['local_date']} {routine_name} {session_id[-6:]}.md"
            output_file = output_dir / filename
            output_file.write_text(markdown, encoding="utf-8")
            output_path = str(output_file)
            self.store.set_obsidian_path(session_id, output_path)
        return {"markdown": markdown, "obsidian_path": output_path}

    @staticmethod
    def _spanish_folder():
        override = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER", "").strip()
        return override or DEFAULT_OBSIDIAN_SPANISH_FOLDER

    def _migrate_legacy_spanish_notes(self):
        """Move legacy Spanish Markdown into Source Material without replacing a note."""
        result = {"status": "not_configured", "count": 0}
        override = os.environ.get("CODEX_OBSIDIAN_SPANISH_FOLDER", "").strip()
        normalized_override = str(self._safe_folder(override)).casefold() if override else ""
        normalized_default = str(self._safe_folder(DEFAULT_OBSIDIAN_SPANISH_FOLDER)).casefold()
        if override and normalized_override != normalized_default:
            result["status"] = "custom_folder"
            return result

        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        if not vault:
            return result
        try:
            vault_path = Path(vault).expanduser().resolve()
        except OSError:
            result["status"] = "vault_unavailable"
            return result
        if not vault_path.is_dir():
            result["status"] = "vault_unavailable"
            return result

        try:
            legacy_path = vault_path / self._safe_folder(LEGACY_OBSIDIAN_SPANISH_FOLDER)
            destination_path = vault_path / self._safe_folder(DEFAULT_OBSIDIAN_SPANISH_ROOT)
            if self._path_has_reparse_point(legacy_path, vault_path):
                result["status"] = "unsafe_source"
                return result
            if self._path_has_reparse_point(destination_path, vault_path):
                result["status"] = "unsafe_destination"
                return result
            legacy_root = legacy_path.resolve()
            destination_root = destination_path.resolve()
            self._confirm_inside_vault(vault_path, legacy_root)
            self._confirm_inside_vault(vault_path, destination_root)
            if not legacy_root.is_dir():
                result["status"] = "not_needed"
                return result
            sources = sorted(
                (
                    path
                    for path in legacy_root.rglob("*")
                    if path.suffix.casefold() == ".md"
                    and (
                        self._path_has_reparse_point(path, legacy_root)
                        or path.is_file()
                    )
                ),
                key=lambda path: str(path.relative_to(legacy_root)).casefold(),
            )
            if not sources:
                result["status"] = "not_needed"
                return result

            had_failure = False
            for source in sources:
                try:
                    if self._path_has_reparse_point(source, legacy_root):
                        raise ReadingNoteError("Refusing to migrate a linked Spanish note.")
                    source = source.resolve()
                    self._confirm_inside_vault(vault_path, source)
                    content = source.read_bytes()
                    marked_session_id = self._spanish_session_id(content)
                    existing_migration = self._existing_verified_spanish_migration(
                        content,
                        destination_root,
                    )
                    if existing_migration:
                        if not self._source_matches_expected_content(source, content):
                            raise ReadingNoteError(
                                "The legacy Spanish note changed during migration."
                            )
                        source.unlink()
                        result["count"] += 1
                        continue
                    relative_path = source.relative_to(legacy_root)
                    unresolved_destination = destination_root / relative_path
                    if self._path_has_reparse_point(unresolved_destination, destination_root):
                        raise ReadingNoteError("Refusing to migrate through a linked destination.")
                    desired_path = unresolved_destination.resolve()
                    self._confirm_inside_vault(vault_path, desired_path)
                    moved_path, content = self._copy_markdown_without_overwrite(
                        source,
                        desired_path,
                        vault_path,
                        content=content,
                    )
                    path_updated, previous_obsidian_path = (
                        self._update_migrated_spanish_session_path(content, moved_path)
                    )
                    if not path_updated:
                        try:
                            moved_path.unlink()
                        except OSError:
                            pass
                        had_failure = True
                        continue
                    if not self._source_matches_expected_content(source, content):
                        self._rollback_migrated_spanish_copy(
                            moved_path,
                            marked_session_id,
                            previous_obsidian_path,
                        )
                        had_failure = True
                        continue
                    try:
                        source.unlink()
                    except OSError:
                        if not marked_session_id:
                            try:
                                moved_path.unlink()
                            except OSError:
                                pass
                        # Marked notes retain the verified copy because the database now links to it.
                        had_failure = True
                        continue
                    result["count"] += 1
                except (OSError, UnicodeError, ReadingNoteError, ValueError):
                    had_failure = True

            self._remove_empty_legacy_folders(legacy_root)
            result["status"] = "partial" if had_failure else "migrated"
            return result
        except (OSError, UnicodeError, ReadingNoteError, ValueError):
            result["status"] = "failed"
            return result

    @classmethod
    def _copy_markdown_without_overwrite(cls, source, desired_path, vault_path, content=None):
        content = source.read_bytes() if content is None else content
        desired_path.parent.mkdir(parents=True, exist_ok=True)
        cls._confirm_inside_vault(vault_path, desired_path.parent.resolve())

        for number in range(1000):
            if number == 0:
                candidate = desired_path
            else:
                suffix = " migrated" if number == 1 else f" migrated {number}"
                candidate = desired_path.with_name(
                    f"{desired_path.stem}{suffix}{desired_path.suffix}"
                )
            if cls._path_has_reparse_point(candidate, vault_path):
                raise ReadingNoteError("Refusing to migrate into a linked destination.")
            candidate = candidate.resolve()
            cls._confirm_inside_vault(vault_path, candidate)
            try:
                with candidate.open("xb") as target:
                    target.write(content)
            except FileExistsError:
                continue
            except OSError:
                try:
                    candidate.unlink()
                except OSError:
                    pass
                raise
            try:
                shutil.copystat(source, candidate)
                if candidate.read_bytes() != content:
                    raise OSError("The migrated Spanish note did not match its source.")
            except OSError:
                try:
                    candidate.unlink()
                except OSError:
                    pass
                raise
            return candidate, content
        raise ReadingNoteError("Could not choose a unique migrated Spanish note filename.")

    def _existing_verified_spanish_migration(self, content, destination_root):
        session_id = self._spanish_session_id(content)
        if not session_id:
            return None
        try:
            session = self.store.get_session(session_id)
            linked_value = str(session.get("obsidian_path", "")).strip()
            if not linked_value:
                return None
            linked_path = Path(linked_value)
            if self._path_has_reparse_point(linked_path, destination_root):
                return None
            linked_path = linked_path.resolve()
            if linked_path != destination_root and destination_root not in linked_path.parents:
                return None
            if linked_path.is_file() and linked_path.read_bytes() == content:
                return linked_path
        except (KeyError, OSError, UnicodeError, ValueError):
            return None
        return None

    @staticmethod
    def _spanish_session_id(content):
        text = content.decode("utf-8", errors="replace")
        match = re.search(
            r"<!--\s*codex-study-hub-spanish-session:([A-Za-z0-9_-]+)\s*-->",
            text,
        )
        return match.group(1) if match else ""

    @staticmethod
    def _path_has_reparse_point(path, stop_at):
        path = Path(path)
        stop_at = Path(stop_at)
        try:
            path.relative_to(stop_at)
        except ValueError:
            return True
        current = path
        while current != stop_at:
            try:
                path_stat = current.lstat()
            except FileNotFoundError:
                current = current.parent
                continue
            except OSError:
                return True
            attributes = getattr(path_stat, "st_file_attributes", 0)
            reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            if stat.S_ISLNK(path_stat.st_mode) or bool(attributes & reparse_flag):
                return True
            current = current.parent
        return False

    def _update_migrated_spanish_session_path(self, content, moved_path):
        session_id = self._spanish_session_id(content)
        if not session_id:
            return True, ""
        try:
            session = self.store.get_session(session_id)
            if session.get("routine_key") == "rosetta_stone":
                previous_path = str(session.get("obsidian_path", ""))
                self.store.set_obsidian_path(session_id, str(moved_path))
                return True, previous_path
            return False, ""
        except Exception:
            # Keep the source in place when session lookup or database bookkeeping cannot finish.
            return False, ""

    @staticmethod
    def _source_matches_expected_content(source, expected_content):
        try:
            return source.read_bytes() == expected_content
        except OSError:
            return False

    def _rollback_migrated_spanish_copy(
        self,
        moved_path,
        session_id,
        previous_obsidian_path,
    ):
        bookkeeping_restored = True
        if session_id:
            try:
                self.store.set_obsidian_path(session_id, previous_obsidian_path)
            except Exception:
                bookkeeping_restored = False
        if bookkeeping_restored:
            try:
                moved_path.unlink()
            except OSError:
                pass

    @classmethod
    def _remove_empty_legacy_folders(cls, legacy_root):
        folders = sorted(
            (
                path
                for path in legacy_root.rglob("*")
                if not cls._path_has_reparse_point(path, legacy_root) and path.is_dir()
            ),
            key=lambda path: len(path.parts),
            reverse=True,
        )
        folders.append(legacy_root)
        for folder in folders:
            try:
                folder.rmdir()
            except OSError:
                pass

    def export_spanish_conversation(self, session_id: str):
        try:
            bundle = self.store.session_bundle(session_id)
        except Exception as exc:
            raise ReadingNoteError(
                "The Hub could not load the saved Spanish conversation."
            ) from exc
        session = bundle["session"]
        if session["routine_key"] != "rosetta_stone":
            raise ReadingNoteError("Choose a Rosetta Stone session for the Spanish conversation note.")
        if not str(session.get("study_notes", "")).strip():
            raise ReadingNoteError("Paste the completed Spanish conversation transcript first.")

        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        if not vault:
            raise ReadingNoteError(
                "CODEX_OBSIDIAN_VAULT is not configured on the Hub computer."
            )
        markdown = self._stamp_spanish_conversation_markdown(
            self.build_spanish_conversation_markdown(bundle)
        )
        try:
            vault_path = Path(vault).expanduser().resolve()
            if not vault_path.is_dir():
                raise ReadingNoteError("CODEX_OBSIDIAN_VAULT does not point to an existing folder.")
            spanish_folder = self._spanish_folder()
            output_dir = self._vault_subdir(vault_path, spanish_folder).resolve()
            self._confirm_inside_vault(vault_path, output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            output_file = self._spanish_conversation_output_file(
                vault_path,
                output_dir,
                session,
            )
            previous_content = output_file.read_bytes() if output_file.is_file() else None
            self._replace_file_atomically(output_file, markdown.encode("utf-8"))
        except ReadingNoteError:
            raise
        except (OSError, UnicodeError, ValueError) as exc:
            raise ReadingNoteError(
                "The Hub could not write the Spanish conversation into Obsidian."
            ) from exc

        output_path = str(output_file)
        try:
            self.store.set_obsidian_path(session_id, output_path)
        except Exception as exc:
            rollback_error = None
            try:
                if previous_content is None:
                    output_file.unlink(missing_ok=True)
                else:
                    self._replace_file_atomically(output_file, previous_content)
            except OSError as cleanup_exc:
                rollback_error = cleanup_exc
            message = "The Hub could not save the Spanish conversation's Obsidian path."
            if rollback_error is not None:
                message += " Automatic file rollback also failed."
            raise ReadingNoteError(message) from exc
        return {"markdown": markdown, "obsidian_path": output_path}

    def _spanish_conversation_output_file(self, vault_path, output_dir, session):
        marker = f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->"
        previous_path = str(session.get("obsidian_path", "")).strip()
        if previous_path:
            try:
                previous_file = Path(previous_path).expanduser().resolve()
                self._confirm_inside_vault(vault_path, previous_file)
                if (
                    previous_file.parent == output_dir
                    and previous_file.is_file()
                    and marker in (previous_text := previous_file.read_text(encoding="utf-8"))
                    and self._spanish_export_is_unedited(previous_text)
                ):
                    return previous_file
            except (OSError, UnicodeError, ReadingNoteError):
                pass

        suffix = session["session_id"][-6:]
        stem = f"{session['local_date']} Spanish Conversation {suffix}"
        for number in range(1, 1000):
            filename = f"{stem}.md" if number == 1 else f"{stem} {number}.md"
            candidate = (output_dir / filename).resolve()
            self._confirm_inside_vault(vault_path, candidate)
            if candidate.exists():
                continue
            return candidate
        raise ReadingNoteError("Could not choose a unique Spanish conversation filename.")

    @staticmethod
    def _replace_file_atomically(output_file, content):
        """Publish complete bytes from a same-folder staging file."""
        descriptor = None
        temporary_path = None
        try:
            descriptor, temporary_name = tempfile.mkstemp(
                dir=str(output_file.parent),
                prefix=".codex-spanish-",
                suffix=".tmp",
            )
            temporary_path = Path(temporary_name)
            with os.fdopen(descriptor, "wb") as handle:
                descriptor = None
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, output_file)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if temporary_path is not None:
                try:
                    temporary_path.unlink()
                except FileNotFoundError:
                    pass

    @staticmethod
    def _stamp_spanish_conversation_markdown(markdown):
        digest = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
        stamp = f"<!-- codex-study-hub-generated-sha256:{digest} -->"
        first_break = markdown.find("\n")
        if first_break < 0:
            return f"{markdown}\n{stamp}\n"
        return f"{markdown[:first_break + 1]}{stamp}\n{markdown[first_break + 1:]}"

    @staticmethod
    def _spanish_export_is_unedited(markdown):
        match = re.search(
            r"(?m)^<!-- codex-study-hub-generated-sha256:([0-9a-f]{64}) -->\r?$",
            markdown,
        )
        if not match:
            return False
        unstamped = re.sub(
            r"(?m)^<!-- codex-study-hub-generated-sha256:[0-9a-f]{64} -->\r?\n?",
            "",
            markdown,
            count=1,
        )
        return hashlib.sha256(unstamped.encode("utf-8")).hexdigest() == match.group(1)

    def summarize_spanish_conversation(self, session_id: str):
        bundle = self.store.session_bundle(session_id)
        session = bundle["session"]
        if session["routine_key"] != "rosetta_stone":
            raise ReadingNoteError("Choose a Rosetta Stone session for the Spanish conversation note.")
        notes = str(session.get("study_notes", "")).strip()
        if not notes:
            raise ReadingNoteError("Paste the completed Spanish conversation transcript first.")
        summary = self._summarize_spanish_conversation(notes)
        if not summary:
            raise ReadingNoteError("LM Studio returned an empty Spanish conversation review.")
        session = self.store.set_study_summary(session_id, summary)
        return {"summary": summary, "session": session, "model": self.lm_model or "auto"}

    def summarize_routine(self, session_id: str):
        bundle = self.store.session_bundle(session_id)
        session = bundle["session"]
        notes = str(session.get("study_notes", "")).strip()
        if not notes:
            raise ReadingNoteError("Paste study notes or a ChatGPT conversation before summarizing.")
        details = session.get("details", {})
        summary = self._summarize_study_notes(
            bundle["routine"]["name"],
            details.get("current_position", ""),
            details.get("next_step", ""),
            notes,
        )
        if not summary:
            raise ReadingNoteError("LM Studio returned an empty study summary.")
        session = self.store.set_study_summary(session_id, summary)
        return {"summary": summary, "session": session, "model": self.lm_model or "auto"}

    def import_shared_chat(self, session_id: str, source_url: str):
        try:
            transcript = self.shared_chat_importer.fetch(source_url)
        except SharedChatImportError as exc:
            raise ReadingNoteError(str(exc)) from exc
        existing = self.store.get_session(session_id).get("study_notes", "").strip()
        if transcript in existing:
            return {"transcript": transcript, "session": self.store.get_session(session_id)}
        combined = transcript if not existing else f"{existing}\n\n--- Imported shared chat ---\n\n{transcript}"
        session = self.store.set_study_notes(session_id, combined)
        return {"transcript": transcript, "session": session}

    def book_choices(self):
        choices = set(self.store.known_book_titles())
        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        if vault:
            vault_path = Path(vault).expanduser().resolve()
            if vault_path.is_dir():
                books_folder = os.environ.get(
                    "CODEX_OBSIDIAN_BOOKS_FOLDER", "2 - Source Material/Books"
                ).strip()
                books_root = self._vault_subdir(vault_path, books_folder)
                if books_root.is_dir():
                    try:
                        choices.update(path.name for path in books_root.iterdir() if path.is_dir())
                    except OSError:
                        pass
        return sorted(choices, key=str.casefold)

    @classmethod
    def build_markdown(cls, bundle, template_text="", taxonomy=None) -> str:
        session = bundle["session"]
        details = session["details"]
        title = " ".join(str(details.get("book_title", "Reading Session")).split())
        duration_minutes = round(float(session["duration_seconds"] or 0) / 60)
        summary = cls._latest_summary(bundle)
        taxonomy = taxonomy or cls._summary_taxonomy(summary, details)
        summary_body = cls._strip_taxonomy_lines(summary)
        tag_links = "".join(f"[[{name}]]" for name in taxonomy["tags"])
        started_at = str(session.get("started_at") or session["local_date"])
        note_date = started_at[:10] or session["local_date"]
        note_time = started_at[11:16] if len(started_at) >= 16 else ""
        source_notes = [
            note for note in bundle["notes"] if note["note_type"] in {"text", "audio"}
        ]
        note_title = cls._reading_note_title(title, details)
        reference_lines = cls._reading_reference_lines(
            title,
            details,
            duration_minutes,
            source_notes,
        )
        front_matter = cls._render_reading_template(
            template_text or DEFAULT_READING_TEMPLATE,
            note_date,
            note_time,
            note_title,
            tag_links,
            reference_lines,
        )
        lines = [front_matter, ""]
        if summary_body:
            lines.extend([summary_body, ""])
        lines.extend(["## Source Notes", ""])
        if source_notes:
            for note in source_notes:
                label = "Voice note" if note["note_type"] == "audio" else "Typed note"
                text = note["text"].strip() or "Audio saved; transcription pending."
                lines.extend([f"### {label} {note['created_at'][11:16]}", "", text, ""])
        else:
            lines.extend(["No notes were recorded.", ""])
        return "\n".join(lines).strip() + "\n"

    @classmethod
    def _reading_note_title(cls, book_title, details):
        reading_range = cls._reading_range_label(details)
        if reading_range:
            return f"{book_title} - {reading_range}"
        section = " ".join(str(details.get("reading_section_title", "")).split())
        return f"{book_title} - {section}" if section else book_title

    @staticmethod
    def _reading_range_label(details):
        start = " ".join(str(details.get("start_position", "")).split())
        end = " ".join(
            str(details.get("end_position") or details.get("current_position", "")).split()
        )
        if start and end and start.casefold() != end.casefold():
            return f"{start} to {end}"
        return end or start

    @classmethod
    def _reading_reference_lines(cls, book_title, details, duration_minutes, source_notes):
        lines = [f"- Book: {book_title}"]
        author = " ".join(str(details.get("reading_author", "")).split())
        if author:
            lines.append(f"- Author: {author}")
        reading_range = cls._reading_range_label(details)
        if reading_range:
            lines.append(f"- Reading range: {reading_range}")
        section = " ".join(str(details.get("reading_section_title", "")).split())
        if section:
            lines.append(f"- Section: {section}")
        lines.append(f"- Tracked time: {duration_minutes} minutes")
        voice_times = [
            str(note.get("created_at", ""))[11:16]
            for note in source_notes
            if note.get("note_type") == "audio" and len(str(note.get("created_at", ""))) >= 16
        ]
        if voice_times:
            lines.append(f"- Voice notes: {', '.join(voice_times)}")
        return lines

    @staticmethod
    def _render_reading_template(
        template_text,
        note_date,
        note_time,
        note_title,
        tag_links,
        reference_lines,
    ):
        rendered = str(template_text or DEFAULT_READING_TEMPLATE).strip()
        rendered = rendered.replace("{{date}}", note_date)
        rendered = rendered.replace("{{time}}", note_time)
        rendered = rendered.replace("{{Title}}", note_title)
        rendered, tag_count = re.subn(
            r"(?im)^\s*Tags\s*:.*$",
            f"Tags:{tag_links}",
            rendered,
            count=1,
        )
        if not re.search(r"(?im)^\s*Status\s*:", rendered):
            rendered = f"{rendered}\n\nStatus:"
        if not tag_count:
            rendered = f"{rendered}\n\nTags:{tag_links}"
        references = "\n".join(reference_lines)
        rendered, reference_count = re.subn(
            r"(?im)^(?:#{1,6}\s*)?References\s*$",
            lambda match: f"{match.group(0).strip()}\n{references}",
            rendered,
            count=1,
        )
        if not reference_count:
            rendered = f"{rendered}\n\nReferences\n{references}"
        return rendered.strip()

    @staticmethod
    def build_routine_markdown(bundle) -> str:
        session = bundle["session"]
        routine = bundle["routine"]
        details = session.get("details", {})
        duration_minutes = round(float(session.get("duration_seconds", 0)) / 60)
        lines = [
            f"# {routine['name']} - {session['local_date']}",
            "",
            f"- Completed: {session.get('quantity', 0)} {routine['unit']}",
            f"- Tracked time: {duration_minutes} minutes",
            f"- Current position: {details.get('current_position', '')}",
            f"- Next step: {details.get('next_step', '')}",
            "",
        ]
        source_url = str(details.get("source_url", "")).strip()
        if source_url.startswith(("https://", "http://")):
            lines.extend([f"- Source chat: <{source_url}>", ""])
        if session.get("note"):
            lines.extend(["## Session Note", "", session["note"].strip(), ""])
        if session.get("study_summary"):
            lines.extend(["## Organized Review", "", session["study_summary"].strip(), ""])
        if session.get("study_notes"):
            lines.extend(["## Original Notes and Imported Transcript", "", session["study_notes"].strip(), ""])
        return "\n".join(lines).strip() + "\n"

    @staticmethod
    def build_spanish_conversation_markdown(bundle) -> str:
        session = bundle["session"]
        details = session.get("details", {})
        conversation = details.get("spanish_conversation", {})
        if not isinstance(conversation, dict):
            conversation = {}
        duration_minutes = round(float(session.get("duration_seconds", 0)) / 60)
        marker = f"<!-- codex-study-hub-spanish-session:{session['session_id']} -->"
        lines = [
            marker,
            f"# Spanish Conversation - {session['local_date']}",
            "",
            "- Language: Spanish (Latin America)",
            f"- Rosetta session status: {session.get('status', '')}",
            f"- Tracked Rosetta time: {duration_minutes} minutes",
            f"- Conversation transcripts: {int(conversation.get('count', 1) or 1)}",
            f"- Transcript handoff: {conversation.get('handoff_method', 'user_paste')}",
            f"- Session ID: {session['session_id']}",
            "",
        ]
        if session.get("note"):
            lines.extend(["## Rosetta Session Note", "", session["note"].strip(), ""])
        lines.extend(["## Conversation Review", ""])
        if session.get("study_summary"):
            lines.extend([session["study_summary"].strip(), ""])
        else:
            lines.extend(
                [
                    "Local Gemma organization is pending. The complete transcript is preserved below.",
                    "",
                ]
            )
        lines.extend(
            [
                "## Full Conversation Transcript",
                "",
                session["study_notes"].strip(),
                "",
            ]
        )
        return "\n".join(lines).strip() + "\n"

    def _get_whisper_model(self, force_cpu=False):
        if self._whisper_model is not None and not force_cpu:
            return self._whisper_model
        with self._whisper_lock:
            if self._whisper_model is not None and not force_cpu:
                return self._whisper_model
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise ReadingNoteError(
                    "Install the optional Hub-side voice package with: "
                    "python -m pip install -r requirements_voice.txt"
                ) from exc
            try:
                self._whisper_model = WhisperModel(
                    self.whisper_model_name,
                    device="cpu" if force_cpu else self.whisper_device,
                    compute_type="int8" if force_cpu else self.whisper_compute,
                )
            except Exception as exc:
                raise ReadingNoteError(f"Whisper could not load {self.whisper_model_name}: {exc}") from exc
        return self._whisper_model

    @staticmethod
    def _run_transcription(model, audio_path):
        segments, _info = model.transcribe(
            str(audio_path),
            beam_size=5,
            vad_filter=True,
            language="en",
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    def _prepare_transcription_audio(self, note_id, audio_path):
        if not self.trim_silence or not self.ffmpeg_path:
            return audio_path
        output_path = audio_path.with_name(f"{audio_path.stem}.trimmed.wav")
        command = [
            self.ffmpeg_path,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(audio_path),
            "-af",
            self.trim_filter,
            "-ac",
            "1",
            "-ar",
            "16000",
            str(output_path),
        ]
        try:
            original_size = audio_path.stat().st_size
        except OSError:
            original_size = 0
        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=min(self.timeout, 90),
            )
            trimmed_size = output_path.stat().st_size
            if trimmed_size <= 0:
                raise ReadingNoteError("FFmpeg produced an empty trimmed recording.")
        except (OSError, subprocess.SubprocessError, TimeoutError, ReadingNoteError) as exc:
            self.store.set_note_status(
                note_id,
                "audio_saved",
                {
                    "ffmpeg_trim": "failed",
                    "ffmpeg_error": self._short_error(exc),
                },
            )
            return audio_path
        self.store.set_note_status(
            note_id,
            "audio_prepared",
            {
                "ffmpeg_trim": "applied",
                "trimmed_audio_file": output_path.name,
                "original_audio_bytes": original_size,
                "trimmed_audio_bytes": trimmed_size,
            },
        )
        return output_path

    def _can_fallback_to_cpu(self, error):
        if self.whisper_device != "auto":
            return False
        message = str(error).lower()
        return any(token in message for token in ("cublas", "cudnn", "cuda"))

    def _discover_lm_model(self):
        parsed = urlparse(self.lm_endpoint)
        data = self._request_json(f"{parsed.scheme}://{parsed.netloc}/v1/models")
        models = [str(item.get("id", "")).strip() for item in data.get("data", [])]
        models = [model for model in models if model]
        if not models:
            raise ReadingNoteError("LM Studio is reachable, but no model is loaded.")
        return models[0]

    def _chat_completion(
        self,
        system_prompt,
        user_prompt,
        max_tokens=1400,
        response_format=None,
        temperature=0.2,
        reasoning_effort=None,
    ):
        model = self.lm_model or self._discover_lm_model()
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = response_format
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort
        return self._response_text(self._request_json(self.lm_endpoint, payload))

    def _spanish_stage_completion(
        self,
        stage_name,
        empty_response_message,
        system_prompt,
        user_prompt,
        max_tokens,
        bounded_generated_input_bytes=0,
        bounded_generated_input_tokens=0,
        response_format=None,
        temperature=SPANISH_TEMPERATURE,
        reasoning_effort=SPANISH_REASONING_EFFORT,
    ):
        self._ensure_spanish_request_fits_context(
            stage_name,
            system_prompt,
            user_prompt,
            max_tokens,
            bounded_generated_input_bytes,
            bounded_generated_input_tokens,
        )
        response = self._chat_completion(
            system_prompt,
            user_prompt,
            max_tokens=max_tokens,
            response_format=response_format,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
        )
        visible = str(response or "").strip()
        if visible:
            return _ChatCompletionText(
                visible,
                getattr(response, "response_diagnostics", {}),
            )

        retry_system_prompt = (
            f"{system_prompt}\n\n{SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION}"
        )
        self._ensure_spanish_request_fits_context(
            stage_name,
            retry_system_prompt,
            user_prompt,
            max_tokens,
            bounded_generated_input_bytes,
            bounded_generated_input_tokens,
        )
        response = self._chat_completion(
            retry_system_prompt,
            user_prompt,
            max_tokens=max_tokens,
            response_format=response_format,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
        )
        visible = str(response or "").strip()
        if visible:
            return _ChatCompletionText(
                visible,
                getattr(response, "response_diagnostics", {}),
            )

        diagnostics = self._spanish_blank_response_diagnostics(response)
        raise ReadingNoteError(
            f"{empty_response_message.rstrip('.')} after two attempts in {stage_name} "
            f"({diagnostics})."
        )

    def _ensure_spanish_request_fits_context(
        self,
        stage_name,
        system_prompt,
        user_prompt,
        max_tokens,
        bounded_generated_input_bytes=0,
        bounded_generated_input_tokens=0,
    ):
        prompt_bytes = len(f"{system_prompt}\n{user_prompt}".encode("utf-8"))
        bounded_generated_input_bytes = max(0, int(bounded_generated_input_bytes))
        bounded_generated_input_tokens = max(0, int(bounded_generated_input_tokens))
        if bounded_generated_input_bytes > prompt_bytes:
            raise ReadingNoteError(
                f"The {stage_name} request has invalid generated-input budget metadata."
            )
        request_upper_bound = (
            prompt_bytes
            - bounded_generated_input_bytes
            + bounded_generated_input_tokens
            + int(max_tokens)
            + SPANISH_LM_CONTEXT_RESERVE_TOKENS
        )
        if request_upper_bound > self.spanish_lm_context_tokens:
            raise ReadingNoteError(
                f"The {stage_name} request exceeds the configured Spanish model context budget."
            )

    @staticmethod
    def _spanish_blank_response_diagnostics(response):
        diagnostics = getattr(response, "response_diagnostics", {})
        if not isinstance(diagnostics, dict):
            diagnostics = {}
        finish_reason = str(diagnostics.get("finish_reason") or "not_provided")
        reasoning_fields = diagnostics.get("reasoning_fields") or []
        if reasoning_fields:
            reasoning_summary = ", ".join(
                f"{field_name}=present({field_length} chars)"
                for field_name, field_length in reasoning_fields
            )
        else:
            reasoning_summary = "separate_reasoning_fields=absent"
        return f"finish_reason={finish_reason}; {reasoning_summary}"

    def _summarize_study_notes(self, routine_name, current_position, next_step, notes):
        system_prompt = (
            "Organize the learner's pasted study conversation into concise Markdown. "
            "Do not invent facts. Preserve unresolved uncertainty. Use headings: "
            "Summary, What I Learned, Questions or Confusions, and Next Steps."
        )
        header = (
            f"Routine: {routine_name}\n"
            f"Current position: {current_position}\n"
            f"Next step: {next_step}\n\n"
        )
        if len(notes) <= MAX_LM_SOURCE_CHARS:
            return self._chat_completion(
                system_prompt,
                f"{header}Pasted study conversation or notes:\n{notes}",
            )

        chunks = self._chunk_text(notes, MAX_LM_SOURCE_CHARS)
        chunk_summaries = []
        for index, chunk in enumerate(chunks, start=1):
            chunk_summaries.append(
                self._chat_completion(
                    (
                        "Summarize this chunk of a longer study conversation. "
                        "Keep only substantive study content, learner confusions, corrections, "
                        "examples, and next-step signals. Ignore website navigation and boilerplate."
                    ),
                    (
                        f"{header}Chunk {index} of {len(chunks)}:\n{chunk}\n\n"
                        "Return a compact bullet summary for this chunk."
                    ),
                    max_tokens=700,
                )
            )
        combined = "\n\n".join(
            f"Chunk {index}:\n{summary}"
            for index, summary in enumerate(chunk_summaries, start=1)
        )
        return self._chat_completion(
            system_prompt,
            (
                f"{header}The original notes were too long for one local-model request. "
                "Synthesize these chunk summaries into one useful review:\n\n"
                f"{combined}"
            ),
        )

    @staticmethod
    def _spanish_inline(value):
        return " ".join(str(value or "").split()).strip()

    @classmethod
    def _spanish_normalized_evidence(cls, value):
        return cls._spanish_inline(value).strip("\"'“”‘’").casefold()

    @classmethod
    def _spanish_role_evidence(cls, transcript):
        source = str(transcript or "")
        labelled = {"learner": [], "coach": []}
        current_role = None
        current_lines = []

        def flush_labelled_turn():
            if current_role is None:
                return
            turn = "\n".join(current_lines).strip()
            if turn:
                labelled[current_role].append(turn)

        label_pattern = re.compile(
            r"^\s*(user|learner|you|harry|assistant|coach|chatgpt)\s*:\s*(.*)$",
            flags=re.IGNORECASE,
        )
        for line in source.splitlines():
            match = label_pattern.match(line)
            if match:
                flush_labelled_turn()
                label = match.group(1).casefold()
                current_role = (
                    "learner"
                    if label in {"user", "learner", "you", "harry"}
                    else "coach"
                )
                current_lines = [match.group(2)]
            elif current_role is not None:
                current_lines.append(line)
        flush_labelled_turn()

        if labelled["learner"] and labelled["coach"]:
            learner_segments = labelled["learner"]
            coach_segments = labelled["coach"]
            reliable_roles = True
        else:
            voice_turns = list(
                re.finditer(
                    r"(?m)^\s*“(?P<utterance>[^\r\n]*)”\s*$",
                    source,
                )
            )
            learner_segments = []
            coach_segments = []
            ambiguous_voice_roles = False
            for index, match in enumerate(voice_turns):
                utterance = match.group("utterance").strip()
                next_start = (
                    voice_turns[index + 1].start()
                    if index + 1 < len(voice_turns)
                    else len(source)
                )
                coach_gap = source[match.end() : next_start].strip()
                coach_lines = [
                    line
                    for line in coach_gap.splitlines()
                    if not re.fullmatch(
                        r"\s*(?:Voice chat ended|\d+\s*[hms](?:\s+\d+\s*[hms])*)\s*",
                        line,
                        flags=re.IGNORECASE,
                    )
                ]
                coach_turn = "\n".join(coach_lines).strip()
                if not utterance or not coach_turn:
                    ambiguous_voice_roles = True
                    break
                learner_segments.append(utterance)
                coach_segments.append(coach_turn)
            reliable_roles = bool(
                learner_segments
                and coach_segments
                and not ambiguous_voice_roles
            )
            if not reliable_roles:
                learner_segments = []
                coach_segments = []

        return {
            "learner": [segment for segment in learner_segments if segment.strip()],
            "coach": [segment for segment in coach_segments if segment.strip()],
            "all": [source],
            "reliable_roles": reliable_roles,
        }

    @classmethod
    def _spanish_phrase_in_text(cls, phrase, text):
        needle = cls._spanish_normalized_evidence(phrase)
        haystack = cls._spanish_normalized_evidence(text)
        if (
            not needle
            or not haystack
            or (len(needle) == 1 and not needle.isalnum())
        ):
            return False
        prefix = r"(?<!\w)" if needle[0].isalnum() or needle[0] == "_" else ""
        suffix = r"(?!\w)" if needle[-1].isalnum() or needle[-1] == "_" else ""
        return re.search(f"{prefix}{re.escape(needle)}{suffix}", haystack) is not None

    @classmethod
    def _spanish_quote_in_segments(cls, quote, segments):
        return any(cls._spanish_phrase_in_text(quote, segment) for segment in segments)

    @classmethod
    def _spanish_positive_understanding_evidence(cls, value):
        return any(
            cls._spanish_phrase_in_text(marker, value)
            for marker in SPANISH_POSITIVE_UNDERSTANDING_MARKERS
        )

    @classmethod
    def _spanish_positive_understanding_targets(cls, value):
        normalized = cls._spanish_normalized_evidence(value)
        patterns = (
            r"\bnow i understand\s+(.+?)(?:\bbut\b|\band\b|[,.!?;]|$)",
            r"\bi understand\s+(.+?)\s+now\b",
            r"\bi get\s+(.+?)\s+now\b",
            r"\bi got\s+(.+?)\s+now\b",
        )
        ignored = {
            "a",
            "an",
            "and",
            "it",
            "now",
            "that",
            "the",
            "this",
        }
        targets = set()
        for pattern in patterns:
            for match in re.finditer(pattern, normalized, flags=re.UNICODE):
                for token in re.findall(r"\b[\w'-]+\b", match.group(1), flags=re.UNICODE):
                    if token not in ignored:
                        targets.add(token)
        return targets

    @classmethod
    def _spanish_help_understand_candidates(cls, value):
        text = cls._spanish_inline(value)
        candidates = []
        seen = set()
        for match in re.finditer(
            r"\bhelp\s+me\s+understand\b",
            text,
            flags=re.IGNORECASE,
        ):
            remainder = re.split(r"[.!?;]", text[match.end() :], maxsplit=1)[0]
            remainder = remainder.strip(" \t\r\n,:-")
            if not remainder or re.match(
                r"^(?:what\s+)?(?:i|we|you|that|this|it)\b",
                remainder,
                flags=re.IGNORECASE,
            ):
                continue
            framed_target = None
            for pattern in (
                r"^when\s+to\s+use\s+(.+)$",
                r"^how\s+to\s+use\s+(.+)$",
                r"^why\s+(.+?)\s+(?:is|are|was|were)\b",
                r"^how\s+(.+?)\s+(?:works?|is|are|was|were)\b",
            ):
                framed_match = re.match(
                    pattern,
                    remainder,
                    flags=re.IGNORECASE | re.UNICODE,
                )
                if framed_match:
                    framed_target = framed_match.group(1)
                    break
            if framed_target:
                framed_target = re.split(
                    r"\s+(?:and|or|versus|vs|in|for|with|instead)\b",
                    framed_target,
                    maxsplit=1,
                    flags=re.IGNORECASE,
                )[0]
                framed_tokens = re.findall(
                    r"\b[\w'-]+\b",
                    framed_target,
                    flags=re.UNICODE,
                )[:3]
                framed_target = " ".join(framed_tokens)
                if not framed_target:
                    continue
                normalized = cls._spanish_normalized_evidence(framed_target)
                if normalized not in {"i", "it", "that", "this", "we", "you"}:
                    if normalized not in seen:
                        seen.add(normalized)
                        candidates.append(framed_target)
                continue
            if re.match(r"^(?:when|where|why)\b", remainder, flags=re.IGNORECASE):
                continue
            remainder = re.sub(
                r"^(?:what|how)\s+",
                "",
                remainder,
                flags=re.IGNORECASE,
            )
            remainder = re.split(
                r"\s+(?:works?|means?|is|are|was|were|does|do)\b|[,/]",
                remainder,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0]
            tokens = re.findall(r"\b[\w'-]+\b", remainder, flags=re.UNICODE)[:3]
            if not tokens:
                continue
            candidate = " ".join(tokens)
            normalized = cls._spanish_normalized_evidence(candidate)
            if normalized and normalized not in seen:
                seen.add(normalized)
                candidates.append(candidate)
        return candidates

    @classmethod
    def _spanish_has_uncertainty_marker(cls, value):
        normalized = cls._spanish_normalized_evidence(value)
        return any(marker in normalized for marker in SPANISH_UNCERTAINTY_MARKERS)

    @classmethod
    def _spanish_specific_uncertainty_quote(cls, value):
        normalized = cls._spanish_normalized_evidence(value)
        if not cls._spanish_has_uncertainty_marker(normalized):
            return False
        remainder = normalized
        for marker in sorted(SPANISH_UNCERTAINTY_MARKERS, key=len, reverse=True):
            remainder = remainder.replace(marker, " ")
        generic_words = {
            "a",
            "also",
            "an",
            "and",
            "either",
            "i",
            "is",
            "it",
            "like",
            "me",
            "means",
            "okay",
            "or",
            "that",
            "the",
            "this",
            "what",
        }
        distinctive_tokens = [
            token
            for token in re.findall(r"\b[\w'-]+\b", remainder, flags=re.UNICODE)
            if token not in generic_words
        ]
        return bool(distinctive_tokens)

    @classmethod
    def _spanish_uncertainty_segments(cls, transcript):
        role_evidence = cls._spanish_role_evidence(transcript)
        if not role_evidence["reliable_roles"]:
            return []
        return [
            segment
            for segment in role_evidence["learner"]
            if cls._spanish_has_uncertainty_marker(segment)
        ]

    @classmethod
    def _spanish_uncertainty_records(cls, transcript, max_chars=3200):
        segments = cls._spanish_uncertainty_segments(transcript)
        candidates = []
        for source_index, segment in enumerate(segments, start=1):
            normalized = cls._spanish_normalized_evidence(segment)
            priority = 0 if "difference between" in normalized else 1
            if "help me understand" in normalized:
                priority = min(priority, 0)
            candidates.append((priority, source_index, segment))

        selected = []
        used = 0
        remaining_stops = 12
        lexical_markers = (
            "don't know",
            "do not know",
            "don't understand",
            "do not understand",
            "i forget",
            "don't remember",
            "do not remember",
        )
        for _priority, source_index, segment in sorted(candidates):
            if len(selected) >= 12:
                break
            remaining_chars = max_chars - used
            if remaining_chars <= 120:
                break
            excerpt_limit = min(800, remaining_chars - 80)
            excerpt = cls._spanish_inline(segment)
            if len(excerpt) > excerpt_limit and excerpt_limit >= 180:
                tail_chars = min(180, excerpt_limit // 3)
                head_chars = excerpt_limit - tail_chars - 3
                excerpt = f"{excerpt[:head_chars].rstrip()} … {excerpt[-tail_chars:].lstrip()}"
            else:
                excerpt = excerpt[:excerpt_limit].rstrip()
            normalized_excerpt = cls._spanish_normalized_evidence(excerpt)
            marker_count = sum(
                normalized_excerpt.count(marker) for marker in lexical_markers
            )
            linked_alternative_count = len(
                re.findall(
                    r"(?:don't know|do not know|don't understand|do not understand|"
                    r"i forget|don't remember|do not remember)\s+"
                    r"(?:what\s+)?(?:[\w'-]+\s+){1,3}or\s+[\w'-]+",
                    normalized_excerpt,
                    flags=re.UNICODE,
                )
            )
            source_form_candidates = cls._spanish_source_form_candidates_for_segment(
                segment
            )
            help_target_count = len(
                cls._spanish_help_understand_candidates(segment)
            )
            comparison_minimum = (
                2
                if marker_count
                and "difference between" in normalized_excerpt
                and len(source_form_candidates) >= 2
                else 0
            )
            required_stops = min(
                max(
                    marker_count + linked_alternative_count + help_target_count,
                    comparison_minimum,
                ),
                3,
                remaining_stops,
                len(source_form_candidates),
            )
            selected.append(
                {
                    "source_index": source_index,
                    "segment": segment,
                    "excerpt": excerpt,
                    "required_stops": required_stops,
                    "source_form_candidates": source_form_candidates,
                }
            )
            remaining_stops -= required_stops
            used += len(excerpt) + 80

        selected.sort(key=lambda item: item["source_index"])
        return selected

    @classmethod
    def _spanish_uncertainty_excerpt_block(cls, transcript, max_chars=3200, records=None):
        records = records if records is not None else cls._spanish_uncertainty_records(
            transcript,
            max_chars=max_chars,
        )
        lines = []
        for index, record in enumerate(records, start=1):
            learner_link = (
                f", same learner turn {record['learner_id']}"
                if record.get("learner_id")
                else ""
            )
            line = (
                f"U{index} (learner uncertainty excerpt {index}{learner_link}): "
                f"{record['excerpt']}\n"
                f"Minimum stopped_items from excerpt {index}: {record['required_stops']}"
            )
            lines.append(line)
        if not lines:
            return "Learner uncertainty excerpts: none explicitly detected."
        omitted = len(cls._spanish_uncertainty_segments(transcript)) - len(records)
        scope_note = (
            f" {omitted} additional uncertainty turn(s) were omitted by the bounded-review limit."
            if omitted > 0
            else ""
        )
        return (
            "Learner uncertainty excerpts selected for evidence coverage."
            f"{scope_note}\nTotal stopped_items required: "
            f"{sum(record['required_stops'] for record in records)}\n"
            + "\n".join(lines)
        )

    @classmethod
    def _spanish_source_excerpt(cls, value, max_chars=220, focus=None):
        text = cls._spanish_inline(value)
        if len(text) <= max_chars:
            return text
        focus_text = cls._spanish_inline(focus)
        focus_index = text.casefold().find(focus_text.casefold()) if focus_text else -1
        if focus_index < 0:
            return f"{text[: max_chars - 2].rstrip()} …"
        start = max(0, focus_index - max_chars // 3)
        end = min(len(text), start + max_chars)
        start = max(0, end - max_chars)
        excerpt = text[start:end].strip()
        if start > 0:
            excerpt = f"… {excerpt}"
        if end < len(text):
            excerpt = f"{excerpt} …"
        return excerpt

    @classmethod
    def _spanish_evidence_catalog(cls, transcript, uncertainty_records):
        roles = cls._spanish_role_evidence(transcript)
        learner = {
            f"L{index}": segment
            for index, segment in enumerate(roles["learner"], start=1)
        }
        coach = {
            f"C{index}": segment
            for index, segment in enumerate(roles["coach"], start=1)
        }
        uncertainty_learner_ids = [
            evidence_id
            for evidence_id, segment in learner.items()
            if cls._spanish_has_uncertainty_marker(segment)
        ]
        uncertainty = {}
        for index, record in enumerate(uncertainty_records, start=1):
            source_index = int(record.get("source_index") or 0)
            learner_id = (
                uncertainty_learner_ids[source_index - 1]
                if 0 < source_index <= len(uncertainty_learner_ids)
                else ""
            )
            uncertainty[f"U{index}"] = {
                **record,
                "learner_id": learner_id,
            }
        return {
            "learner": learner,
            "coach": coach,
            "uncertainty": uncertainty,
            "turns": {**learner, **coach},
        }

    @classmethod
    def _spanish_evidence_catalog_block(cls, catalog, max_chars=3200):
        max_bytes = max(0, int(max_chars or 0))
        if max_bytes <= 0:
            return ""
        all_entries = [
            (evidence_id, "learner", segment)
            for evidence_id, segment in catalog["learner"].items()
        ] + [
            (evidence_id, "coach", segment)
            for evidence_id, segment in catalog["coach"].items()
        ]
        if not all_entries:
            return "Evidence catalog: no reliably attributed turns."
        entry_by_id = {entry[0]: entry for entry in all_entries}
        priority_ids = []
        for record in catalog["uncertainty"].values():
            evidence_id = record.get("learner_id")
            if evidence_id and evidence_id not in priority_ids:
                priority_ids.append(evidence_id)
            if evidence_id and evidence_id[1:].isdigit():
                learner_number = int(evidence_id[1:])
                for coach_id in (f"C{learner_number}", f"C{learner_number + 1}"):
                    if coach_id in entry_by_id and coach_id not in priority_ids:
                        priority_ids.append(coach_id)
        chronological_entries = sorted(
            all_entries,
            key=lambda entry: (
                int(entry[0][1:]) if entry[0][1:].isdigit() else 10**9,
                0 if entry[0].startswith("L") else 1,
            ),
        )
        ordered_entries = [entry_by_id[evidence_id] for evidence_id in priority_ids]
        ordered_entries.extend(
            entry for entry in chronological_entries if entry[0] not in priority_ids
        )

        header = "Evidence catalog (return IDs, never rewritten quotes):"
        header = cls._spanish_truncate_utf8(header, max_bytes)
        lines = [header]
        used = len(header.encode("utf-8"))
        for evidence_id, role, segment in ordered_entries:
            prefix = f"{evidence_id} ({role}): "
            remaining = max_bytes - used - 1
            if remaining <= len(prefix.encode("utf-8")) + 24:
                break
            excerpt = cls._spanish_source_excerpt(
                segment,
                min(220, remaining - len(prefix.encode("utf-8"))),
            )
            line = cls._spanish_truncate_utf8(f"{prefix}{excerpt}", remaining)
            lines.append(line)
            used += len(line.encode("utf-8")) + 1
        return cls._spanish_truncate_utf8("\n".join(lines), max_bytes).rstrip()

    @classmethod
    def _spanish_structured_response_format(
        cls,
        required_stops,
        catalog=None,
        allowed_turn_ids=None,
    ):
        response_format = json.loads(
            json.dumps(SPANISH_STUDY_AID_RESPONSE_FORMAT, ensure_ascii=False)
        )
        properties = response_format["json_schema"]["schema"]["properties"]
        required_stops = max(0, min(12, int(required_stops or 0)))
        if required_stops and not (catalog and catalog.get("uncertainty")):
            properties["stopped_items"]["minItems"] = required_stops
        if catalog:
            if allowed_turn_ids is None:
                allowed_turn_ids = {
                    *list(catalog["learner"])[:32],
                    *list(catalog["coach"])[:32],
                    *(
                        record.get("learner_id")
                        for record in catalog["uncertainty"].values()
                        if record.get("learner_id")
                    ),
                }
            else:
                allowed_turn_ids = set(allowed_turn_ids)
            learner_ids = [
                evidence_id
                for evidence_id in catalog["learner"]
                if evidence_id in allowed_turn_ids
            ]
            coach_ids = [
                evidence_id
                for evidence_id in catalog["coach"]
                if evidence_id in allowed_turn_ids
            ]
            uncertainty_ids = list(catalog["uncertainty"])
            turn_ids = [*learner_ids, *coach_ids]
            difference_ids = [
                evidence_id
                for evidence_id, record in catalog["uncertainty"].items()
                if "difference between"
                in cls._spanish_normalized_evidence(record["segment"])
            ]
            central_ids = difference_ids or [
                evidence_id
                for evidence_id, record in catalog["uncertainty"].items()
                if "help me understand"
                in cls._spanish_normalized_evidence(record["segment"])
            ]
            main_ids = central_ids or uncertainty_ids or learner_ids
            if main_ids:
                properties["main_evidence_id"]["enum"] = main_ids

            def set_item_enum(field, evidence_ids, id_field="evidence_id"):
                if evidence_ids:
                    properties[field]["items"]["properties"][id_field]["enum"] = (
                        evidence_ids
                    )

            set_item_enum("learner_produced", learner_ids)
            set_item_enum("coach_supplied", coach_ids)
            set_item_enum("corrections", learner_ids)
            if uncertainty_ids:
                grouped_properties = {}
                grouped_required = []
                base_item_schema = json.loads(
                    json.dumps(properties["stopped_items"]["items"], ensure_ascii=False)
                )
                base_item_schema["properties"].pop("uncertainty_id", None)
                base_item_schema["required"] = [
                    field
                    for field in base_item_schema["required"]
                    if field != "uncertainty_id"
                ]
                for uncertainty_id, record in catalog["uncertainty"].items():
                    minimum = max(0, min(3, int(record.get("required_stops") or 0)))
                    if not minimum:
                        continue
                    item_schema = json.loads(
                        json.dumps(base_item_schema, ensure_ascii=False)
                    )
                    candidates = record.get("source_form_candidates") or (
                        cls._spanish_source_form_candidates_for_segment(
                            record.get("segment", "")
                        )
                    )
                    if candidates:
                        item_schema["properties"]["source_form"]["enum"] = candidates
                    grouped_properties[uncertainty_id] = {
                        "type": "array",
                        "minItems": minimum,
                        "maxItems": minimum,
                        "uniqueItems": True,
                        "items": item_schema,
                    }
                    grouped_required.append(uncertainty_id)
                properties["stopped_items"] = {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": grouped_properties,
                    "required": grouped_required,
                }
            set_item_enum("glue_items", turn_ids)
            understood_ids = [
                evidence_id
                for evidence_id in learner_ids
                if cls._spanish_positive_understanding_evidence(
                    catalog["learner"][evidence_id]
                )
            ]
            if understood_ids:
                set_item_enum("understood", understood_ids)
            else:
                properties["understood"]["maxItems"] = 0
            set_item_enum("needs_practice", learner_ids)
        return response_format

    @classmethod
    def _spanish_source_form_candidates_for_segment(cls, segment, max_items=256):
        """Return exact forms located next to the learner's uncertainty markers.

        A whole-turn token list lets ordinary narration such as ``I`` or ``know``
        masquerade as the word the learner stopped on.  Keep the enum anchored to
        comparison targets and the small clauses immediately following (or, for a
        generic pronoun, immediately preceding) an uncertainty marker.
        """

        text = cls._spanish_inline(segment)
        limit = max(0, int(max_items or 0))
        if not text or not limit:
            return []

        ignored = {
            "also",
            "an",
            "and",
            "are",
            "actually",
            "be",
            "been",
            "between",
            "did",
            "difference",
            "do",
            "does",
            "don't",
            "dont",
            "either",
            "for",
            "forget",
            "forgot",
            "from",
            "guessing",
            "he",
            "help",
            "her",
            "him",
            "how",
            "i",
            "i'm",
            "im",
            "in",
            "is",
            "it",
            "its",
            "it's",
            "just",
            "know",
            "like",
            "me",
            "mean",
            "means",
            "my",
            "not",
            "of",
            "okay",
            "on",
            "or",
            "our",
            "remember",
            "she",
            "so",
            "that",
            "the",
            "their",
            "them",
            "then",
            "they",
            "this",
            "to",
            "understand",
            "us",
            "was",
            "we",
            "were",
            "what",
            "when",
            "whether",
            "which",
            "who",
            "why",
            "with",
            "you",
            "your",
        }
        candidates = []
        seen = set()

        def add_exact(value):
            value = re.sub(r"\s+", " ", str(value or "")).strip(
                " \t\r\n.,;:!?()[]{}\"'\u201c\u201d\u2018\u2019-"
            )
            if not value:
                return
            token_matches = list(
                re.finditer(r"\b[\w'-]+\b", value, flags=re.UNICODE)
            )
            if not token_matches:
                return
            while len(token_matches) > 1:
                first = cls._spanish_normalized_evidence(token_matches[0].group(0))
                if first not in ignored:
                    break
                value = value[token_matches[0].end() :].lstrip()
                token_matches = list(
                    re.finditer(r"\b[\w'-]+\b", value, flags=re.UNICODE)
                )
            while len(token_matches) > 1:
                last = cls._spanish_normalized_evidence(token_matches[-1].group(0))
                if last not in ignored:
                    break
                value = value[: token_matches[-1].start()].rstrip()
                token_matches = list(
                    re.finditer(r"\b[\w'-]+\b", value, flags=re.UNICODE)
                )
            normalized_tokens = [
                cls._spanish_normalized_evidence(match.group(0))
                for match in token_matches
            ]
            if not normalized_tokens or all(token in ignored for token in normalized_tokens):
                return
            normalized = cls._spanish_normalized_evidence(value)
            if (
                normalized
                and normalized not in seen
                and cls._spanish_phrase_in_text(value, text)
            ):
                seen.add(normalized)
                candidates.append(value)

        def add_focus(value):
            fragments = re.split(
                r"\s+(?:and\s+then|or\s+like|or)\s+|[,/]+",
                str(value or ""),
                flags=re.IGNORECASE,
            )
            for fragment in fragments:
                fragment = re.sub(
                    r"^\s*(?:and|also|like|on|then|what|whether)\s+",
                    "",
                    fragment,
                    flags=re.IGNORECASE,
                )
                fragment = re.split(
                    r"\s+(?:means?|does|is|are|was|were)\b",
                    fragment,
                    maxsplit=1,
                    flags=re.IGNORECASE,
                )[0]
                tokens = re.findall(r"\b[\w'-]+\b", fragment, flags=re.UNICODE)
                if not tokens:
                    continue
                if len(tokens) > 4:
                    tokens = tokens[-4:]
                add_exact(" ".join(tokens))

        for match in re.finditer(
            r"\bdifference\s+between\s+([^,.;?!]{1,60}?)\s+and\s+([^,.;?!]{1,40})",
            text,
            flags=re.IGNORECASE,
        ):
            add_focus(match.group(1))
            add_focus(match.group(2))
        if candidates:
            return candidates[:limit]

        for candidate in cls._spanish_help_understand_candidates(text):
            add_exact(candidate)

        marker_pattern = re.compile(
            r"\b(?:i\s+(?:don['\u2019]?t|do\s+not)\s+know|i\s+forget|"
            r"i\s+(?:still\s+)?(?:don['\u2019]?t|do\s+not)\s+understand|"
            r"help\s+me\s+understand|"
            r"i\s+(?:don['\u2019]?t|do\s+not)\s+remember|i\s+was\s+guessing|"
            r"i['\u2019]?m\s+guessing)\b",
            flags=re.IGNORECASE,
        )
        marker_matches = list(marker_pattern.finditer(text))
        for marker_index, match in enumerate(marker_matches):
            if "help me understand" in cls._spanish_normalized_evidence(
                match.group(0)
            ):
                continue
            before_count = len(candidates)
            right_end = (
                marker_matches[marker_index + 1].start()
                if marker_index + 1 < len(marker_matches)
                else min(len(text), match.end() + 160)
            )
            right = text[match.end() : right_end]
            right = re.split(r"[.!?;]", right, maxsplit=1)[0].strip()
            chunks = [chunk.strip() for chunk in right.split(",")]
            primary = chunks[0] if chunks else ""
            if re.match(r"^what\b", primary, flags=re.IGNORECASE):
                focus = re.sub(r"^what\s+", "", primary, flags=re.IGNORECASE)
                add_focus(focus)
                if len(candidates) == before_count:
                    for chunk in chunks[1:]:
                        add_focus(chunk)
            else:
                for chunk in chunks:
                    add_focus(chunk)

            if len(candidates) == before_count:
                left = text[max(0, match.start() - 100) : match.start()].rstrip(
                    " \t\r\n.,;:!?-"
                )
                left = re.split(r"[.!?;]", left)[-1]
                left = left.split(",")[-1]
                left_tokens = re.findall(r"\b[\w'-]+\b", left, flags=re.UNICODE)
                add_focus(" ".join(left_tokens[-4:]))

        return candidates[:limit]

    @classmethod
    def _materialize_spanish_study_aid(
        cls,
        data,
        catalog,
        evidence_chars=SPANISH_MATERIALIZED_EVIDENCE_CHARS,
    ):
        materialized = json.loads(json.dumps(data, ensure_ascii=False))
        evidence_chars = max(60, min(160, int(evidence_chars or 0)))

        main_id = cls._spanish_inline(materialized.pop("main_evidence_id"))
        main_record = catalog["uncertainty"].get(main_id)
        main_segment = (
            main_record["segment"]
            if main_record is not None
            else catalog["learner"][main_id]
        )
        main_focus = next(
            (
                marker
                for marker in ("difference between", "help me understand")
                if marker in cls._spanish_normalized_evidence(main_segment)
            ),
            None,
        )
        materialized["main_evidence_quote"] = cls._spanish_source_excerpt(
            main_segment,
            min(
                260,
                SPANISH_MAX_EVIDENCE_QUOTE_CHARS,
                max(120, int(evidence_chars * 1.5)),
            ),
            focus=main_focus,
        )

        for field in ("learner_produced", "coach_supplied"):
            for item in materialized[field]:
                evidence_id = cls._spanish_inline(item.pop("evidence_id"))
                item["exact_quote"] = cls._spanish_source_excerpt(
                    catalog["turns"][evidence_id],
                    evidence_chars,
                )
        for item in materialized["corrections"]:
            evidence_id = cls._spanish_inline(item.pop("evidence_id"))
            item["attempt_quote"] = cls._spanish_source_excerpt(
                catalog["learner"][evidence_id],
                evidence_chars,
            )
        for item in materialized["stopped_items"]:
            uncertainty_id = cls._spanish_inline(item.pop("uncertainty_id"))
            item["_evidence_group"] = uncertainty_id
            item["evidence_quote"] = cls._spanish_source_excerpt(
                catalog["uncertainty"][uncertainty_id]["segment"],
                evidence_chars,
                focus=item["source_form"],
            )
        for item in materialized["glue_items"]:
            evidence_id = cls._spanish_inline(item.pop("evidence_id"))
            item["evidence_quote"] = cls._spanish_source_excerpt(
                catalog["turns"][evidence_id],
                evidence_chars,
                focus=item["item"],
            )
        for field in ("understood", "needs_practice"):
            for item in materialized[field]:
                evidence_id = cls._spanish_inline(item.pop("evidence_id"))
                item["evidence_quote"] = cls._spanish_source_excerpt(
                    catalog["learner"][evidence_id],
                    evidence_chars,
                )
        return materialized

    @classmethod
    def _render_spanish_study_aid_with_evidence_budget(
        cls,
        data,
        catalog,
        roles_reliable=True,
    ):
        summary = ""
        validation_errors = []
        for evidence_chars in (160, 120, 90, 60):
            materialized = cls._materialize_spanish_study_aid(
                data,
                catalog,
                evidence_chars=evidence_chars,
            )
            summary = cls._render_spanish_study_aid(
                materialized,
                roles_reliable=roles_reliable,
            )
            validation_errors = cls._validate_spanish_study_aid(summary)
            if not validation_errors:
                break
            if any(
                not error.startswith("stay under ")
                for error in validation_errors
            ):
                break
        return summary, validation_errors

    @staticmethod
    def _spanish_truncate_utf8(value, max_bytes):
        encoded = str(value or "").encode("utf-8")
        if len(encoded) <= max_bytes:
            return encoded.decode("utf-8")
        return encoded[:max_bytes].decode("utf-8", errors="ignore")

    @classmethod
    def _parse_spanish_study_aid_data(cls, response):
        raw = str(response or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw, count=1, flags=re.IGNORECASE)
            raw = re.sub(r"\s*```$", "", raw, count=1)
        try:
            data = json.loads(raw)
        except (TypeError, ValueError) as exc:
            diagnostics = getattr(response, "response_diagnostics", {})
            finish_reason = (
                str(diagnostics.get("finish_reason") or "not_provided")
                if isinstance(diagnostics, dict)
                else "not_provided"
            )
            safe_diagnostics = cls._spanish_blank_response_diagnostics(response)
            if finish_reason == "length":
                return None, [
                    "structured JSON was truncated at the output limit "
                    f"(visible_chars={len(raw)}; {safe_diagnostics})"
                ]
            return None, [
                f"return valid structured JSON ({exc}; visible_chars={len(raw)}; "
                f"{safe_diagnostics})"
            ]
        if not isinstance(data, dict):
            return None, ["return one structured JSON object"]
        return data, []

    @classmethod
    def _normalize_spanish_study_aid_data(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("stopped_items"), dict):
            return data
        grouped_items = data["stopped_items"]
        if any(not isinstance(items, list) for items in grouped_items.values()):
            return data
        if any(
            isinstance(item, dict) and "uncertainty_id" in item
            for items in grouped_items.values()
            for item in items
        ):
            return data
        normalized = json.loads(json.dumps(data, ensure_ascii=False))
        flattened = []
        for uncertainty_id, items in normalized["stopped_items"].items():
            for item in items:
                if isinstance(item, dict):
                    item["uncertainty_id"] = cls._spanish_inline(uncertainty_id)
                flattened.append(item)
        normalized["stopped_items"] = flattened
        return normalized

    @classmethod
    def _sanitize_spanish_stopped_item_targets(cls, data, catalog):
        if not isinstance(data, dict) or not isinstance(data.get("stopped_items"), list):
            return data
        sanitized = json.loads(json.dumps(data, ensure_ascii=False))
        evidence_segments = list((catalog or {}).get("turns", {}).values())
        unresolved_items = []
        for item in sanitized["stopped_items"]:
            if not isinstance(item, dict):
                continue
            source_form = cls._spanish_inline(item.get("source_form", ""))
            target = cls._spanish_inline(item.get("item", ""))
            source_normalized = cls._spanish_normalized_evidence(source_form)
            target_normalized = cls._spanish_normalized_evidence(target)
            if not source_normalized or not target_normalized or source_normalized == target_normalized:
                continue
            close_form = SequenceMatcher(
                None,
                source_normalized.replace(" ", ""),
                target_normalized.replace(" ", ""),
            ).ratio() >= 0.5
            target_is_evidenced = cls._spanish_quote_in_segments(
                target,
                evidence_segments,
            )
            if close_form and target_is_evidenced:
                continue
            item["item"] = source_form
            item["meaning"] = (
                "Unresolved learner or speech-transcription form; verify it against "
                "the original audio or the coach's explanation."
            )
            unresolved_items.append(
                (
                    source_form,
                    cls._spanish_inline(item.get("uncertainty_id", "")),
                )
            )
        if unresolved_items and isinstance(sanitized.get("needs_practice"), list):
            required_status = []
            uncertainty_catalog = (catalog or {}).get("uncertainty", {})
            for source_form, uncertainty_id in unresolved_items:
                learner_id = cls._spanish_inline(
                    uncertainty_catalog.get(uncertainty_id, {}).get("learner_id", "")
                )
                if not learner_id:
                    continue
                required_status.append(
                    {
                        "claim": (
                            f"Verify the heard form {source_form} against the original audio "
                            "before treating it as learned."
                        ),
                        "evidence_id": learner_id,
                    }
                )
            if required_status:
                retained = sanitized["needs_practice"][: max(0, 6 - len(required_status))]
                sanitized["needs_practice"] = [*retained, *required_status[:6]]
        return sanitized

    @classmethod
    def _sanitize_spanish_main_distinction(cls, data, catalog):
        if not isinstance(data, dict) or not isinstance(data.get("main_distinction"), str):
            return data
        main_id = cls._spanish_inline(data.get("main_evidence_id", ""))
        record = (catalog or {}).get("uncertainty", {}).get(main_id)
        if not record or "difference between" not in cls._spanish_normalized_evidence(
            record.get("segment", "")
        ):
            return data
        compared_forms = (
            record.get("source_form_candidates")
            or cls._spanish_source_form_candidates_for_segment(
                record.get("segment", "")
            )
        )[:2]
        if len(compared_forms) < 2 or all(
            cls._spanish_phrase_in_text(form, data["main_distinction"])
            for form in compared_forms
        ):
            return data
        sanitized = json.loads(json.dumps(data, ensure_ascii=False))
        addition = (
            "Exact learner comparison: "
            f"{compared_forms[0]} versus {compared_forms[1]}; any unrecognized "
            "heard form remains unresolved pending audio review."
        )
        base = cls._spanish_inline(sanitized["main_distinction"])
        available = max(0, 420 - len(addition) - 1)
        if len(base) > available:
            base = base[:available].rsplit(" ", 1)[0].rstrip(" ,;:-")
        sanitized["main_distinction"] = f"{base} {addition}".strip()
        return sanitized

    @classmethod
    def _validate_spanish_study_aid_data(
        cls,
        data,
        transcript,
        uncertainty_records=None,
        evidence_catalog=None,
    ):
        if not isinstance(data, dict):
            return ["return one structured study-aid object"]

        errors = []
        required_text = (
            "intended_meaning",
            "natural_spanish",
            "english",
            "main_distinction",
            "main_evidence_id",
        )
        required_lists = (
            "learner_produced",
            "coach_supplied",
            "corrections",
            "stopped_items",
            "glue_items",
            "memory_connections",
            "understood",
            "needs_practice",
            "next_targets",
        )
        allowed_fields = set(required_text + required_lists)
        unexpected_fields = sorted(set(data) - allowed_fields)
        if unexpected_fields:
            errors.append(
                "remove unexpected top-level fields: " + ", ".join(unexpected_fields)
            )
        text_limits = {
            "intended_meaning": 320,
            "natural_spanish": 240,
            "english": 320,
            "main_distinction": 420,
            "main_evidence_id": 8,
        }
        for field in required_text:
            raw_value = data.get(field)
            if not isinstance(raw_value, str):
                errors.append(f"make {field} a string")
                continue
            value = cls._spanish_inline(raw_value)
            if not value:
                errors.append(f"put non-empty text in {field}")
            elif len(value) > text_limits[field]:
                errors.append(f"keep {field} under {text_limits[field]} characters")
        placeholder_errors = []
        placeholder_values = {
            "n/a",
            "na",
            "not applicable",
            "not provided",
            "none provided",
        }
        for field in ("natural_spanish", "english"):
            value = cls._spanish_normalized_evidence(data.get(field, ""))
            if value in placeholder_values or value.startswith("no natural spanish"):
                placeholder_errors.append(
                    f"supply a useful {field} from the learner's attempted meaning instead of a placeholder"
                )
        for field in required_lists:
            if not isinstance(data.get(field), list):
                errors.append(f"put an array in {field}")
        if errors:
            return errors
        errors.extend(placeholder_errors)

        list_limits = {
            "learner_produced": 4,
            "coach_supplied": 4,
            "corrections": 6,
            "stopped_items": 12,
            "glue_items": 6,
            "memory_connections": 3,
            "understood": 4,
            "needs_practice": 6,
        }
        for field, limit in list_limits.items():
            if len(data[field]) > limit:
                errors.append(f"put at most {limit} item(s) in {field}")

        role_evidence = cls._spanish_role_evidence(transcript)
        if not role_evidence["reliable_roles"]:
            return [
                "preserve the existing note because learner and coach turns could not be reliably distinguished"
            ]
        uncertainty_records = (
            uncertainty_records
            if uncertainty_records is not None
            else cls._spanish_uncertainty_records(transcript)
        )
        catalog = evidence_catalog or cls._spanish_evidence_catalog(
            transcript,
            uncertainty_records,
        )
        learner_ids = set(catalog["learner"])
        coach_ids = set(catalog["coach"])
        uncertainty_ids = set(catalog["uncertainty"])
        turn_ids = set(catalog["turns"])
        learner_reference_ids = set()
        covered_uncertainty_ids = set()

        def validate_items(field, required_fields, field_limits=None):
            valid_items = []
            for index, item in enumerate(data[field], start=1):
                if not isinstance(item, dict):
                    errors.append(f"make {field} item {index} an object")
                    continue
                unexpected = sorted(set(item) - set(required_fields))
                if unexpected:
                    errors.append(
                        f"remove unexpected {field} item {index} fields: "
                        + ", ".join(unexpected)
                    )
                missing = [
                    name
                    for name in required_fields
                    if not isinstance(item.get(name), str)
                    or not cls._spanish_inline(item.get(name))
                ]
                if missing:
                    errors.append(
                        f"fill {field} item {index} with non-empty strings: {', '.join(missing)}"
                    )
                    continue
                for name, limit in (field_limits or {}).items():
                    if len(cls._spanish_inline(item.get(name))) > limit:
                        errors.append(
                            f"keep {field} item {index} {name} under {limit} characters"
                        )
                valid_items.append(item)
            return valid_items

        def validate_evidence_id(item, field, index, allowed_ids, expected):
            evidence_id = cls._spanish_inline(item.get(field))
            if evidence_id not in allowed_ids:
                errors.append(
                    f"use a valid {expected} evidence ID in {field}: {evidence_id or '(blank)'}"
                )
                return ""
            return evidence_id

        learner_items = validate_items(
            "learner_produced",
            ("evidence_id", "note"),
            {"evidence_id": 8, "note": 240},
        )
        for index, item in enumerate(learner_items, start=1):
            evidence_id = validate_evidence_id(
                item,
                "evidence_id",
                index,
                learner_ids,
                "learner-turn",
            )
            if evidence_id:
                learner_reference_ids.add(evidence_id)

        coach_items = validate_items(
            "coach_supplied",
            ("evidence_id", "note"),
            {"evidence_id": 8, "note": 240},
        )
        for index, item in enumerate(coach_items, start=1):
            validate_evidence_id(
                item,
                "evidence_id",
                index,
                coach_ids,
                "coach-turn",
            )

        correction_items = validate_items(
            "corrections",
            ("evidence_id", "correction", "reason"),
            {
                "evidence_id": 8,
                "correction": 240,
                "reason": 240,
            },
        )
        for index, item in enumerate(correction_items, start=1):
            evidence_id = validate_evidence_id(
                item,
                "evidence_id",
                index,
                learner_ids,
                "learner-turn",
            )
            if evidence_id:
                learner_reference_ids.add(evidence_id)

        stopped_items = validate_items(
            "stopped_items",
            ("item", "source_form", "meaning", "uncertainty_id"),
            {
                "item": 100,
                "source_form": 100,
                "meaning": 240,
                "uncertainty_id": 8,
            },
        )
        for index, item in enumerate(stopped_items, start=1):
            uncertainty_id = validate_evidence_id(
                item,
                "uncertainty_id",
                index,
                uncertainty_ids,
                "learner-uncertainty",
            )
            if not uncertainty_id:
                continue
            covered_uncertainty_ids.add(uncertainty_id)
            uncertainty_record = catalog["uncertainty"][uncertainty_id]
            uncertainty_segment = uncertainty_record["segment"]
            questioned_forms = {
                cls._spanish_normalized_evidence(candidate)
                for candidate in (
                    uncertainty_record.get("source_form_candidates")
                    or cls._spanish_source_form_candidates_for_segment(
                        uncertainty_segment
                    )
                )
            }
            if (
                cls._spanish_normalized_evidence(item["source_form"])
                not in questioned_forms
            ):
                errors.append(
                    "put an explicitly questioned exact heard or typed form in "
                    f"source_form: {item['item']}"
                )
            source_normalized = cls._spanish_normalized_evidence(
                item["source_form"]
            )
            item_normalized = cls._spanish_normalized_evidence(item["item"])
            if (
                source_normalized != item_normalized
                and SequenceMatcher(
                    None,
                    source_normalized.replace(" ", ""),
                    item_normalized.replace(" ", ""),
                ).ratio()
                < 0.5
            ):
                errors.append(
                    "keep item equal to source_form when a corrected target is not "
                    f"a close, explicit form: {item['source_form']}"
                )
            if (
                source_normalized != item_normalized
                and not cls._spanish_quote_in_segments(
                    item["item"],
                    catalog["turns"].values(),
                )
            ):
                errors.append(
                    "use a corrected stopped-item target that appears in learner or "
                    f"coach evidence: {item['item']}"
                )

        glue_items = validate_items(
            "glue_items",
            ("item", "meaning", "evidence_id"),
            {
                "item": 120,
                "meaning": 240,
                "evidence_id": 8,
            },
        )
        for index, item in enumerate(glue_items, start=1):
            evidence_id = validate_evidence_id(
                item,
                "evidence_id",
                index,
                turn_ids,
                "learner-or-coach-turn",
            )
            if evidence_id and not cls._spanish_phrase_in_text(
                item["item"],
                catalog["turns"][evidence_id],
            ):
                errors.append(
                    f"anchor glue-word item in its selected transcript turn: {item['item']}"
                )

        status_items = []
        for field in ("understood", "needs_practice"):
            items = validate_items(
                field,
                ("claim", "evidence_id"),
                {"claim": 240, "evidence_id": 8},
            )
            for index, item in enumerate(items, start=1):
                evidence_id = validate_evidence_id(
                    item,
                    "evidence_id",
                    index,
                    learner_ids,
                    "learner-turn",
                )
                if evidence_id:
                    learner_reference_ids.add(evidence_id)
                    if field == "understood":
                        learner_segment = catalog["learner"][evidence_id]
                        positive_targets = cls._spanish_positive_understanding_targets(
                            learner_segment
                        )
                        claim = cls._spanish_normalized_evidence(item["claim"])
                        if not cls._spanish_positive_understanding_evidence(
                            learner_segment
                        ):
                            errors.append(
                                "require explicit positive learner evidence before marking understood: "
                                f"{evidence_id}"
                            )
                        elif not positive_targets or not any(
                            cls._spanish_phrase_in_text(target, claim)
                            for target in positive_targets
                        ):
                            errors.append(
                                "tie each understood claim to the exact concept named in its "
                                f"positive learner evidence: {evidence_id}"
                            )
                        unresolved_targets = {
                            cls._spanish_normalized_evidence(candidate)
                            for candidate in cls._spanish_source_form_candidates_for_segment(
                                learner_segment
                            )
                        }
                        if any(
                            target not in positive_targets
                            and cls._spanish_phrase_in_text(target, claim)
                            for target in unresolved_targets
                        ):
                            errors.append(
                                "do not mark an explicitly unresolved concept understood: "
                                f"{evidence_id}"
                            )
                status_items.append(item)

        main_id = cls._spanish_inline(data["main_evidence_id"])
        if uncertainty_ids:
            if main_id not in uncertainty_ids:
                errors.append("use a learner-uncertainty U ID for main_evidence_id")
            else:
                covered_uncertainty_ids.add(main_id)
        elif main_id not in learner_ids:
            errors.append("use a learner-turn L ID for main_evidence_id")
        else:
            learner_reference_ids.add(main_id)

        difference_question_ids = [
            evidence_id
            for evidence_id, record in catalog["uncertainty"].items()
            if "difference between" in cls._spanish_normalized_evidence(record["segment"])
        ]
        central_question_ids = difference_question_ids or [
            evidence_id
            for evidence_id, record in catalog["uncertainty"].items()
            if "help me understand" in cls._spanish_normalized_evidence(record["segment"])
        ]
        if central_question_ids and main_id not in central_question_ids:
            errors.append("base the main distinction on the learner's explicit comparison question")
        if main_id in difference_question_ids:
            comparison_forms = (
                catalog["uncertainty"][main_id].get("source_form_candidates")
                or cls._spanish_source_form_candidates_for_segment(
                    catalog["uncertainty"][main_id]["segment"]
                )
            )[:2]
            missing_comparison_forms = [
                form
                for form in comparison_forms
                if not cls._spanish_phrase_in_text(form, data["main_distinction"])
            ]
            if missing_comparison_forms:
                errors.append(
                    "name both exact compared forms in main_distinction, including "
                    + ", ".join(missing_comparison_forms)
                )

        for uncertainty_id, record in catalog["uncertainty"].items():
            if record.get("learner_id") in learner_reference_ids:
                covered_uncertainty_ids.add(uncertainty_id)

        required_coverage_ids = {
            evidence_id
            for evidence_id, record in catalog["uncertainty"].items()
            if int(record.get("required_stops") or 0) > 0
        }
        required_coverage_ids.update(central_question_ids)
        missing_uncertainty = [
            evidence_id
            for evidence_id in catalog["uncertainty"]
            if evidence_id in required_coverage_ids
            and evidence_id not in covered_uncertainty_ids
        ]
        if missing_uncertainty:
            errors.append(
                "cover learner uncertainty excerpts " + ", ".join(missing_uncertainty)
            )

        for uncertainty_id, record in catalog["uncertainty"].items():
            required_stops = int(record.get("required_stops") or 0)
            if not required_stops:
                continue
            anchored_source_forms = {
                cls._spanish_normalized_evidence(item["source_form"])
                for item in stopped_items
                if item.get("uncertainty_id") == uncertainty_id
                and cls._spanish_normalized_evidence(item["source_form"])
                in {
                    cls._spanish_normalized_evidence(candidate)
                    for candidate in (
                        record.get("source_form_candidates")
                        or cls._spanish_source_form_candidates_for_segment(
                            record["segment"]
                        )
                    )
                }
            }
            if len(anchored_source_forms) < required_stops:
                errors.append(
                    f"put at least {required_stops} explicitly questioned item(s) from learner "
                    f"uncertainty excerpt {uncertainty_id} in stopped_items"
                )

        banned_status_claims = (
            "master",
            "fluent",
            "confidence",
            "confident",
            "became easy",
            "can correctly",
            "successfully communicated",
            "dominated",
        )
        for item in status_items:
            claim = cls._spanish_normalized_evidence(item["claim"])
            if any(term in claim for term in banned_status_claims):
                errors.append(f"remove unsupported ability claim: {item['claim']}")

        memory_connections = data["memory_connections"]
        if any(
            not isinstance(item, str) or not cls._spanish_inline(item)
            for item in memory_connections
        ):
            errors.append("make every memory connection a non-empty string")
        if any(
            isinstance(item, str) and len(cls._spanish_inline(item)) > 260
            for item in memory_connections
        ):
            errors.append("keep each memory connection under 260 characters")
        target_values = data["next_targets"]
        if len(target_values) != 3 or any(
            not isinstance(item, str) or not cls._spanish_inline(item)
            for item in target_values
        ):
            errors.append("return exactly three non-empty next_targets")
        targets = [
            cls._spanish_inline(item)
            for item in target_values
            if isinstance(item, str)
        ]
        if any(len(target) > 200 for target in targets):
            errors.append("keep each next target under 200 characters")
        if any("master" in cls._spanish_normalized_evidence(target) for target in targets):
            errors.append("phrase next_targets as bounded practice, not mastery")

        def iter_strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, dict):
                for child in value.values():
                    yield from iter_strings(child)
            elif isinstance(value, list):
                for child in value:
                    yield from iter_strings(child)

        structured_word_count = sum(
            len(re.findall(r"\b[\w'-]+\b", value, flags=re.UNICODE))
            for value in iter_strings(data)
        )
        if structured_word_count > SPANISH_STRUCTURED_MAX_WORDS:
            errors.append(
                f"keep all structured field values under {SPANISH_STRUCTURED_MAX_WORDS} words"
            )
        return errors

    @classmethod
    def _render_spanish_study_aid(cls, data, roles_reliable=True):
        clean = cls._spanish_inline

        def quote(value):
            return f"“{clean(value)}”"

        lines = [
            "## What I Was Trying to Say",
            "",
            clean(data["intended_meaning"]),
            f"**Natural Spanish:** {clean(data['natural_spanish'])}",
            f"**English:** {clean(data['english'])}",
            "",
            "## Main Distinction",
            "",
            clean(data["main_distinction"]),
            f"**Learner evidence:** {quote(data['main_evidence_quote'])}",
            "",
            "## What I Produced vs. What the Coach Supplied",
            "",
            "**Learner-produced Spanish:**",
        ]
        learner_items = data["learner_produced"]
        if learner_items:
            lines.extend(
                f"- {quote(item['exact_quote'])} — {clean(item['note'])}"
                for item in learner_items
            )
        else:
            lines.append("No independently produced Spanish was strong enough to preserve as an example.")
        lines.extend(["", "**Coach-supplied language:**"])
        if not roles_reliable:
            lines.append(
                "Transcript speaker labels were not reliably preserved; treat these attributions as uncertain."
            )
        coach_items = data["coach_supplied"]
        if coach_items:
            lines.extend(
                f"- {quote(item['exact_quote'])} — {clean(item['note'])}"
                for item in coach_items
            )
        else:
            lines.append("No exact coach wording was retained as a study example.")

        lines.extend(["", "## Corrections Worth Remembering", ""])
        corrections = data["corrections"]
        if corrections:
            lines.extend(
                "- "
                + " -> ".join(
                    (
                        quote(item["attempt_quote"]),
                        clean(item["correction"]),
                        clean(item["reason"]),
                    )
                )
                for item in corrections
            )
        else:
            lines.append("No transcript-supported correction was identified.")

        lines.extend(["", "## Words I Stopped On", ""])
        stopped_items = data["stopped_items"]
        if stopped_items:
            rendered_evidence_groups = set()
            for item in stopped_items:
                label = f"**{clean(item['item'])}**"
                if cls._spanish_normalized_evidence(item["source_form"]) != cls._spanish_normalized_evidence(item["item"]):
                    label += f" (heard or transcribed as {quote(item['source_form'])})"
                evidence_group = clean(item.get("_evidence_group"))
                evidence_suffix = ""
                if not evidence_group or evidence_group not in rendered_evidence_groups:
                    evidence_suffix = f" (evidence: {quote(item['evidence_quote'])})"
                if evidence_group:
                    rendered_evidence_groups.add(evidence_group)
                lines.append(f"- {label} — {clean(item['meaning'])}{evidence_suffix}")
        else:
            lines.append("No explicit stopped word was identified in the learner turns.")

        lines.extend(["", "## Glue Words and Sentence Frames", ""])
        glue_items = data["glue_items"]
        if glue_items:
            lines.extend(
                f"- **{clean(item['item'])}** — {clean(item['meaning'])} "
                f"(evidence: {quote(item['evidence_quote'])})"
                for item in glue_items
            )
        else:
            lines.append("No useful glue word or sentence frame was isolated this time.")

        lines.extend(["", "## Memory Connections", ""])
        memory_connections = data["memory_connections"]
        if memory_connections:
            lines.extend(f"- {clean(item)}" for item in memory_connections)
        else:
            lines.append("No defensible memory connection was identified yet.")

        lines.extend(["", "## Current Learning Status", "", "**Understood during this conversation:**"])
        understood = data["understood"]
        if understood:
            lines.extend(
                f"- {clean(item['claim'])} — evidence: {quote(item['evidence_quote'])}"
                for item in understood
            )
        else:
            lines.append("No independently demonstrated understanding was strong enough to record yet.")
        lines.extend(["", "**Still needs practice:**"])
        needs_practice = data["needs_practice"]
        if needs_practice:
            lines.extend(
                f"- {clean(item['claim'])} — evidence: {quote(item['evidence_quote'])}"
                for item in needs_practice
            )
        else:
            lines.append("No unresolved item was explicitly preserved in the transcript.")

        lines.extend(["", "## Next Conversation", ""])
        lines.extend(
            f"{index}. {clean(target)}"
            for index, target in enumerate(data["next_targets"], start=1)
        )
        return "\n".join(lines).strip()

    def _summarize_spanish_conversation(self, transcript):
        header = "Language: Spanish (Latin America)\n\n"
        role_evidence = self._spanish_role_evidence(transcript)
        if not role_evidence["reliable_roles"]:
            raise ReadingNoteError(
                "The stored Spanish transcript does not preserve reliable learner and coach turns. "
                "The previous review was preserved instead of guessing who said what."
            )
        raw_chunks = self._chunk_text_with_byte_limit(
            transcript,
            self.spanish_lm_source_chars,
            self._spanish_raw_chunk_byte_limit(header),
        )
        audited_chunks = []
        for index, chunk in enumerate(raw_chunks, start=1):
            evidence = self._spanish_stage_completion(
                "Spanish stage-1 evidence",
                "Local Gemma returned no Spanish conversation evidence.",
                SPANISH_EVIDENCE_SYSTEM_PROMPT,
                (
                    f"{header}Transcript chunk {index} of {len(raw_chunks)}:\n{chunk}\n\n"
                    "Return compact evidence bullets that can be safely combined with other chunks."
                ),
                SPANISH_EVIDENCE_MAX_TOKENS,
            )
            audited = self._spanish_stage_completion(
                "Spanish stage-2 accuracy audit",
                "Local Gemma returned no Spanish accuracy audit.",
                SPANISH_ACCURACY_AUDIT_SYSTEM_PROMPT,
                (
                    f"{header}Original transcript chunk {index} of {len(raw_chunks)} for cross-check:\n"
                    f"{chunk}\n\nStage-1 evidence ledger for chunk {index}:\n{evidence}\n\n"
                    "Return a self-contained accuracy-audited ledger for the final writer."
                ),
                SPANISH_AUDIT_MAX_TOKENS,
                len(evidence.encode("utf-8")),
                SPANISH_EVIDENCE_MAX_TOKENS,
            )
            audited_chunks.append(f"Audited chunk {index} of {len(raw_chunks)}:\n{audited}")

        combined = "\n\n".join(audited_chunks)
        base_final_source_limit = self._spanish_final_source_byte_limit(header, "")
        evidence_block_budget = max(
            0,
            min(6400, base_final_source_limit - 512),
        )
        uncertainty_block_budget = min(
            3200,
            max(0, evidence_block_budget - 512),
        )
        uncertainty_source_budget = min(
            3200,
            max(160, uncertainty_block_budget - 180),
        )
        while True:
            if uncertainty_block_budget <= 0:
                uncertainty_records = []
                evidence_catalog = self._spanish_evidence_catalog(transcript, [])
                uncertainty_block = ""
                uncertainty_block_bytes = 0
                break
            uncertainty_records = self._spanish_uncertainty_records(
                transcript,
                max_chars=uncertainty_source_budget,
            )
            evidence_catalog = self._spanish_evidence_catalog(
                transcript,
                uncertainty_records,
            )
            uncertainty_block = self._spanish_uncertainty_excerpt_block(
                transcript,
                records=list(evidence_catalog["uncertainty"].values()),
            )
            uncertainty_block_bytes = len(uncertainty_block.encode("utf-8"))
            if uncertainty_block_bytes <= uncertainty_block_budget:
                break
            overflow = uncertainty_block_bytes - uncertainty_block_budget
            next_budget = max(120, uncertainty_source_budget - overflow - 64)
            if next_budget >= uncertainty_source_budget:
                next_budget = uncertainty_source_budget - 64
            if next_budget < 120:
                uncertainty_records = []
                evidence_catalog = self._spanish_evidence_catalog(transcript, [])
                uncertainty_block = self._spanish_uncertainty_excerpt_block(
                    transcript,
                    records=[],
                )
                uncertainty_block_bytes = len(uncertainty_block.encode("utf-8"))
                break
            uncertainty_source_budget = next_budget

        required_stops = sum(
            int(record.get("required_stops") or 0)
            for record in uncertainty_records
        )
        required_stop_distribution = ", ".join(
            f"{uncertainty_id}={int(record.get('required_stops') or 0)}"
            for uncertainty_id, record in evidence_catalog["uncertainty"].items()
        ) or "none"
        distribution_line = (
            "Required stopped_items distribution (distinct source_form values, non-negotiable): "
            f"{required_stop_distribution}."
            if evidence_block_budget > 0
            else ""
        )
        catalog_budget = max(
            0,
            evidence_block_budget
            - uncertainty_block_bytes
            - len(distribution_line.encode("utf-8"))
            - 4,
        )
        catalog_block = self._spanish_evidence_catalog_block(
            evidence_catalog,
            max_chars=catalog_budget,
        )
        final_evidence_block = "\n\n".join(
            block
            for block in (catalog_block, uncertainty_block, distribution_line)
            if block
        )
        if len(final_evidence_block.encode("utf-8")) > evidence_block_budget:
            raise ReadingNoteError(
                "The Spanish evidence catalog exceeds its bounded final-review budget."
            )
        allowed_prompt_turn_ids = set(
            re.findall(r"(?m)^([LC]\d+)\s+\(", catalog_block)
        )
        allowed_prompt_turn_ids.update(
            record.get("learner_id")
            for record in evidence_catalog["uncertainty"].values()
            if record.get("learner_id")
        )
        structured_response_format = self._spanish_structured_response_format(
            required_stops,
            catalog=evidence_catalog,
            allowed_turn_ids=allowed_prompt_turn_ids,
        )
        final_source_limit = self._spanish_final_source_byte_limit(
            header,
            final_evidence_block,
        )
        reduction_round = 0
        reduction_prompt = (
            "Compress these accuracy-audited Spanish ledgers without adding facts. Preserve chunk labels, short "
            "exact quotes, learner intent, independently produced Spanish, coach-supplied language, corrected "
            "coach claims, glue/function words, and ASR uncertainty. Keep enough evidence for the final study aid."
        )
        while len(combined.encode("utf-8")) > final_source_limit:
            reduction_round += 1
            reduction_chunks = self._chunk_text_with_byte_limit(
                combined,
                self.spanish_lm_source_chars,
                self._spanish_reduction_source_byte_limit(),
            )
            reduced = []
            for index, chunk in enumerate(reduction_chunks, start=1):
                reduced_summary = self._spanish_stage_completion(
                    "Spanish evidence reduction",
                    "Local Gemma returned an empty Spanish evidence reduction.",
                    reduction_prompt,
                    (
                        f"Accuracy-audit reduction round {reduction_round}, part {index} of "
                        f"{len(reduction_chunks)}:\n{chunk}"
                    ),
                    SPANISH_REDUCTION_MAX_TOKENS,
                )
                reduced.append(reduced_summary)
            reduced_combined = "\n\n".join(
                f"Reduced part {index}:\n{summary}"
                for index, summary in enumerate(reduced, start=1)
            )
            if (
                len(reduced_combined.encode("utf-8")) >= len(combined.encode("utf-8"))
                or reduction_round >= 4
            ):
                raise ReadingNoteError(
                    "Local Gemma could not reduce the long Spanish transcript enough for a final review."
                )
            combined = reduced_combined

        final_prompt = (
            f"{header}Stage-2 accuracy-audited ledger:\n{combined}\n\n"
            f"{final_evidence_block}\n\n"
            "Return only the requested structured study-aid data."
        )
        response = self._spanish_stage_completion(
            "Spanish final study aid",
            "Local Gemma returned no visible Spanish final study aid.",
            SPANISH_CONVERSATION_SYSTEM_PROMPT,
            final_prompt,
            SPANISH_FINAL_MAX_TOKENS,
            response_format=structured_response_format,
        )
        study_aid, validation_errors = self._parse_spanish_study_aid_data(response)
        if not validation_errors:
            study_aid = self._normalize_spanish_study_aid_data(study_aid)
            study_aid = self._sanitize_spanish_stopped_item_targets(
                study_aid,
                evidence_catalog,
            )
            study_aid = self._sanitize_spanish_main_distinction(
                study_aid,
                evidence_catalog,
            )
            validation_errors = self._validate_spanish_study_aid_data(
                study_aid,
                transcript,
                uncertainty_records=uncertainty_records,
                evidence_catalog=evidence_catalog,
            )
        if not validation_errors:
            role_evidence = self._spanish_role_evidence(transcript)
            summary, validation_errors = self._render_spanish_study_aid_with_evidence_budget(
                study_aid,
                evidence_catalog,
                roles_reliable=role_evidence["reliable_roles"],
            )
        if validation_errors:
            repair_note = self._spanish_truncate_utf8(
                " A previous structured draft failed evidence or output validation. Start over and obey every "
                "requirement in the system prompt. Problems: "
                + "; ".join(validation_errors),
                SPANISH_FINAL_REPAIR_RESERVE_BYTES,
            )
            response = self._spanish_stage_completion(
                "Spanish final study-aid repair",
                "Local Gemma returned no visible Spanish final study-aid repair.",
                SPANISH_CONVERSATION_SYSTEM_PROMPT,
                f"{final_prompt}{repair_note}",
                SPANISH_FINAL_MAX_TOKENS,
                response_format=structured_response_format,
            )
            study_aid, validation_errors = self._parse_spanish_study_aid_data(response)
            if not validation_errors:
                study_aid = self._normalize_spanish_study_aid_data(study_aid)
                study_aid = self._sanitize_spanish_stopped_item_targets(
                    study_aid,
                    evidence_catalog,
                )
                study_aid = self._sanitize_spanish_main_distinction(
                    study_aid,
                    evidence_catalog,
                )
                validation_errors = self._validate_spanish_study_aid_data(
                    study_aid,
                    transcript,
                    uncertainty_records=uncertainty_records,
                    evidence_catalog=evidence_catalog,
                )
            if not validation_errors:
                role_evidence = self._spanish_role_evidence(transcript)
                summary, validation_errors = self._render_spanish_study_aid_with_evidence_budget(
                    study_aid,
                    evidence_catalog,
                    roles_reliable=role_evidence["reliable_roles"],
                )
        if validation_errors:
            raise ReadingNoteError(
                "Local Gemma could not produce a valid Spanish study aid: "
                + "; ".join(validation_errors)
            )
        return summary

    @staticmethod
    def _validate_spanish_study_aid(summary):
        text = str(summary or "").strip()
        if not text:
            return ["the final review was empty"]

        errors = []
        if re.search(r"(?m)^\s*```", text):
            errors.append("do not wrap the review in a code fence")
        markdown_headings = re.findall(r"(?m)^(#{1,6})\s+([^\r\n]+?)\s*$", text)
        expected_headings = [("##", heading) for heading in SPANISH_REVIEW_HEADINGS]
        if markdown_headings != expected_headings:
            errors.append("use the nine required headings exactly once and in order")

        word_count = len(re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE))
        if word_count > SPANISH_RENDERED_MAX_WORDS:
            errors.append(f"stay under {SPANISH_RENDERED_MAX_WORDS} words")

        sections = {}
        for index, heading in enumerate(SPANISH_REVIEW_HEADINGS):
            marker = f"## {heading}"
            start = text.find(marker)
            if start < 0:
                continue
            content_start = start + len(marker)
            next_start = len(text)
            if index + 1 < len(SPANISH_REVIEW_HEADINGS):
                candidate = text.find(f"## {SPANISH_REVIEW_HEADINGS[index + 1]}", content_start)
                if candidate >= 0:
                    next_start = candidate
            sections[heading] = text[content_start:next_start].strip()

        if any(not sections.get(heading, "") for heading in SPANISH_REVIEW_HEADINGS):
            errors.append("put content under every required heading")

        correction_lines = ReadingNoteProcessor._markdown_list_items(
            sections.get("Corrections Worth Remembering", "")
        )
        invalid_corrections = []
        for item in correction_lines:
            parts = [part.strip() for part in item.split("->")]
            if len(parts) != 3 or any(not part for part in parts):
                invalid_corrections.append(item)
        if invalid_corrections:
            errors.append("format every correction list item as attempt -> correction -> reason")

        targets = ReadingNoteProcessor._markdown_list_items(
            sections.get("Next Conversation", "")
        )
        if len(targets) != 3:
            errors.append("put exactly three list items under Next Conversation")
        return errors

    @staticmethod
    def _markdown_list_items(section):
        return [
            match.group(1).strip()
            for line in str(section or "").splitlines()
            if (
                match := re.match(
                    r"^\s*(?:[-*+]\s+|\d+[.)]\s+)(\S.*)$",
                    line,
                )
            )
        ]

    def _lm_source_byte_budget(self, system_prompt, framing, output_tokens, extra_input_tokens=0):
        retry_system_prompt = (
            f"{system_prompt}\n\n{SPANISH_VISIBLE_OUTPUT_RETRY_INSTRUCTION}"
        )
        fixed_upper_bound = len(f"{retry_system_prompt}\n{framing}".encode("utf-8"))
        budget = (
            self.spanish_lm_context_tokens
            - SPANISH_LM_CONTEXT_RESERVE_TOKENS
            - int(output_tokens)
            - int(extra_input_tokens)
            - fixed_upper_bound
        )
        if budget < 512:
            raise ReadingNoteError("The Spanish review prompt leaves too little model context for source text.")
        return budget

    def _spanish_raw_chunk_byte_limit(self, header):
        evidence_framing = (
            f"{header}Transcript chunk 999999 of 999999:\n\n"
            "Return compact evidence bullets that can be safely combined with other chunks."
        )
        audit_framing = (
            f"{header}Original transcript chunk 999999 of 999999 for cross-check:\n\n"
            "Stage-1 evidence ledger for chunk 999999:\n\n"
            "Return a self-contained accuracy-audited ledger for the final writer."
        )
        evidence_budget = self._lm_source_byte_budget(
            SPANISH_EVIDENCE_SYSTEM_PROMPT,
            evidence_framing,
            SPANISH_EVIDENCE_MAX_TOKENS,
        )
        audit_budget = self._lm_source_byte_budget(
            SPANISH_ACCURACY_AUDIT_SYSTEM_PROMPT,
            audit_framing,
            SPANISH_AUDIT_MAX_TOKENS,
            extra_input_tokens=SPANISH_EVIDENCE_MAX_TOKENS,
        )
        return min(evidence_budget, audit_budget)

    def _spanish_reduction_source_byte_limit(self):
        framing = "Accuracy-audit reduction round 999999, part 999999 of 999999:\n"
        system_prompt = (
            "Compress these accuracy-audited Spanish ledgers without adding facts. Preserve chunk labels, short "
            "exact quotes, learner intent, independently produced Spanish, coach-supplied language, corrected "
            "coach claims, glue/function words, and ASR uncertainty. Keep enough evidence for the final study aid."
        )
        return self._lm_source_byte_budget(
            system_prompt,
            framing,
            SPANISH_REDUCTION_MAX_TOKENS,
        )

    def _spanish_final_source_byte_limit(self, header, uncertainty_block=""):
        framing = (
            f"{header}Stage-2 accuracy-audited ledger:\n\n"
            f"{uncertainty_block}\n\n"
            "Return only the requested structured study-aid data."
            + ("x" * SPANISH_FINAL_REPAIR_RESERVE_BYTES)
        )
        return self._lm_source_byte_budget(
            SPANISH_CONVERSATION_SYSTEM_PROMPT,
            framing,
            SPANISH_FINAL_MAX_TOKENS,
        )

    def _summarize_reading_notes(self, details, source_notes):
        section_title = str(details.get("reading_section_title", "")).strip()
        taxonomy_catalog = self._obsidian_taxonomy_catalog()
        available_indexes = ", ".join(taxonomy_catalog["indexes"]) or "none supplied"
        existing_tags = ", ".join(taxonomy_catalog["tags"]) or "none supplied"
        header = (
            f"Book: {details.get('book_title', 'Untitled')}\n"
            f"Author: {details.get('reading_author', '')}\n"
            f"Section: {section_title}\n"
            f"Reading range: {details.get('start_position', '')} to "
            f"{details.get('end_position') or details.get('current_position', '')}\n"
            f"Available broad Obsidian indexes: {available_indexes}\n"
            f"Existing specific Obsidian tags: {existing_tags}\n"
            f"Personal project context, only when genuinely relevant: "
            f"{self.reading_personal_context or 'none supplied'}\n\n"
        )
        source_excerpt = str(details.get("reading_source_excerpt", "")).strip()
        source_excerpt = source_excerpt[:MAX_READING_EXCERPT_CHARS]
        source_pages = details.get("reading_source_pages", [])
        if isinstance(source_pages, (list, tuple)):
            source_page_label = ", ".join(str(page) for page in source_pages)
        else:
            source_page_label = str(source_pages or "").strip()
        if source_excerpt:
            grounding = (
                f"SOURCE-PAGE CONTEXT (pages {source_page_label or 'read'}, capped, verification only):\n"
                f"{source_excerpt}\n\n"
            )
        else:
            grounding = (
                "SOURCE-PAGE CONTEXT:\nUnavailable. Do not guess transcription corrections or invent "
                "claims about the book. Standard background explanations must be labeled as such.\n\n"
            )
        notes = "\n\n".join(source_notes)
        synthesis_notes_limit = max(
            2400,
            MAX_READING_SYNTHESIS_SOURCE_CHARS - len(source_excerpt),
        )
        direct_notes_limit = min(MAX_LM_SOURCE_CHARS, synthesis_notes_limit)
        if len(notes) <= direct_notes_limit:
            return self._chat_completion(
                READING_SUMMARY_SYSTEM_PROMPT,
                f"{header}{grounding}READER TRANSCRIPT:\n{notes}",
                max_tokens=2100,
            )

        chunks = self._chunk_text(notes, MAX_LM_SOURCE_CHARS)
        chunk_summaries = []
        for index, chunk in enumerate(chunks, start=1):
            chunk_summaries.append(
                self._chat_completion(
                    (
                        "Extract the meaningful reading-note signals from this transcript chunk. "
                        "Preserve the reader's candidate backbone, current explanations, reactions, "
                        "uncertainty, self-corrections, every explicit or implied question, examples, "
                        "relationships, project connections, and recall-worthy ideas. Note likely "
                        "speech-to-text errors without guessing their correction. Do not answer from "
                        "outside the chunk. Return compact Markdown bullets."
                    ),
                    f"{header}READER TRANSCRIPT CHUNK {index} OF {len(chunks)}:\n{chunk}",
                    max_tokens=320,
                )
            )

        combined = "\n\n".join(
            f"Chunk {index}:\n{summary}"
            for index, summary in enumerate(chunk_summaries, start=1)
        )
        reduction_round = 0
        while len(combined) > synthesis_notes_limit and reduction_round < 4:
            reduction_round += 1
            groups = self._chunk_text(combined, synthesis_notes_limit)
            reduced = []
            for index, group in enumerate(groups, start=1):
                reduced.append(
                    self._chat_completion(
                        (
                            "Compress these reading-note extracts without dropping corrections, "
                            "backbone signals, current understanding, reactions, uncertainty, questions, "
                            "examples, relationships, project connections, or distinct ideas. Do not add "
                            "facts. Return no more than 140 words of compact bullets."
                        ),
                        f"{header}Extract group {index} of {len(groups)}:\n{group}",
                        max_tokens=220,
                    )
                )
            combined = "\n\n".join(
                f"Group {index}:\n{summary}"
                for index, summary in enumerate(reduced, start=1)
            )

        if len(combined) > synthesis_notes_limit:
            raise ReadingNoteError(
                "The reading transcript is too long for the loaded local model after chunking."
            )
        return self._chat_completion(
            READING_SUMMARY_SYSTEM_PROMPT,
            (
                f"{header}{grounding}The original READER TRANSCRIPT was processed in chunks. The raw "
                "transcript will still be preserved in the exported note. Synthesize every distinct "
                "signal below without treating chunk wording as new evidence.\n\n"
                f"UNTANGLED TRANSCRIPT SIGNALS:\n{combined}"
            ),
            max_tokens=2100,
        )

    @staticmethod
    def _chunk_text(text, limit):
        paragraphs = re.split(r"\n{2,}", str(text or "").strip())
        chunks = []
        current = ""
        for paragraph in paragraphs:
            if not paragraph:
                continue
            if len(paragraph) > limit:
                if current:
                    chunks.append(current.strip())
                    current = ""
                for start in range(0, len(paragraph), limit):
                    chunks.append(paragraph[start : start + limit].strip())
                continue
            candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
            if len(candidate) <= limit:
                current = candidate
            else:
                chunks.append(current.strip())
                current = paragraph
        if current:
            chunks.append(current.strip())
        return chunks or [""]

    @classmethod
    def _chunk_text_with_byte_limit(cls, text, character_limit, byte_limit):
        chunks = []
        for character_chunk in cls._chunk_text(text, character_limit):
            remaining = character_chunk
            while len(remaining.encode("utf-8")) > byte_limit:
                low = 1
                high = len(remaining)
                while low < high:
                    midpoint = (low + high + 1) // 2
                    if len(remaining[:midpoint].encode("utf-8")) <= byte_limit:
                        low = midpoint
                    else:
                        high = midpoint - 1
                split_at = low
                preferred_break = remaining.rfind("\n", 0, split_at)
                if preferred_break >= split_at // 2:
                    split_at = preferred_break
                chunk = remaining[:split_at].strip()
                if not chunk:
                    chunk = remaining[:low]
                    split_at = low
                chunks.append(chunk)
                remaining = remaining[split_at:].strip()
            if remaining:
                chunks.append(remaining)
        return chunks or [""]

    def _request_json(self, url, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(url, data=body, method="GET" if body is None else "POST")
        request.add_header("Accept", "application/json")
        if body is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            raise ReadingNoteError(f"LM Studio rejected the notes request ({exc.code}). {detail}") from exc
        except URLError as exc:
            raise ReadingNoteError(
                "LM Studio is not reachable on the Hub computer. Start its local server on port 1234."
            ) from exc
        except (json.JSONDecodeError, TimeoutError) as exc:
            raise ReadingNoteError("LM Studio returned an unreadable or timed-out response.") from exc

    @staticmethod
    def _response_text(data):
        choices = data.get("choices") or []
        if not choices:
            raise ReadingNoteError("LM Studio returned no summary.")
        choice = choices[0]
        if not isinstance(choice, dict):
            raise ReadingNoteError("LM Studio returned an unsupported summary format.")
        message = choice.get("message")
        message = message if isinstance(message, dict) else {}
        diagnostics = ReadingNoteProcessor._response_diagnostics(choice, message)
        content = message.get("content", "")
        visible = ""
        content_is_supported = isinstance(content, (str, list)) or content is None
        if isinstance(content, str):
            visible = content.strip()
        elif isinstance(content, list):
            visible = "\n".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict) and part.get("text")
            ).strip()
        fallback = choice.get("text")
        if not visible and isinstance(fallback, str):
            visible = fallback.strip()
        if visible or content_is_supported or isinstance(fallback, str):
            return _ChatCompletionText(visible, diagnostics)
        raise ReadingNoteError("LM Studio returned an unsupported summary format.")

    @staticmethod
    def _response_diagnostics(choice, message):
        raw_finish_reason = str(choice.get("finish_reason") or "").strip()
        finish_reason = re.sub(r"[^A-Za-z0-9_.:-]+", "_", raw_finish_reason)[:64]
        reasoning_fields = []
        for location, container in (("choice", choice), ("message", message)):
            for field_name in ("reasoning_content", "reasoning", "analysis"):
                if field_name not in container:
                    continue
                value = container.get(field_name)
                if isinstance(value, str):
                    value_length = len(value)
                elif value is None:
                    value_length = 0
                else:
                    try:
                        value_length = len(json.dumps(value, ensure_ascii=False))
                    except (TypeError, ValueError):
                        value_length = len(str(value))
                reasoning_fields.append((f"{location}.{field_name}", value_length))
        return {
            "finish_reason": finish_reason or "not_provided",
            "reasoning_fields": reasoning_fields,
        }

    @staticmethod
    def _decode_audio(data_url):
        if not isinstance(data_url, str):
            raise ReadingNoteError("Record or choose an audio note first.")
        match = re.fullmatch(r"data:([^;,]+)(?:;[^,]*)?;base64,(.+)", data_url, flags=re.DOTALL)
        if not match:
            raise ReadingNoteError("The audio upload could not be read.")
        mime_type = match.group(1).lower()
        if mime_type not in ALLOWED_AUDIO_TYPES:
            raise ReadingNoteError("Use WebM, OGG, WAV, MP3, or M4A audio.")
        try:
            audio_bytes = base64.b64decode(match.group(2), validate=True)
        except (ValueError, TypeError) as exc:
            raise ReadingNoteError("The audio upload could not be decoded.") from exc
        if not audio_bytes:
            raise ReadingNoteError("The recording is empty.")
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise ReadingNoteError(
                f"That voice note is over {MAX_AUDIO_MB} MB. Split long recordings into smaller notes."
            )
        return mime_type, audio_bytes

    @staticmethod
    def _short_error(error):
        detail = getattr(error, "stderr", "") or str(error)
        return re.sub(r"\s+", " ", detail).strip()[:300] or error.__class__.__name__

    @staticmethod
    def _validate_local_endpoint(endpoint):
        parsed = urlparse(endpoint)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("CODEX_NOTES_ENDPOINT must use a local HTTP loopback address.")

    @staticmethod
    def _safe_token(value):
        return re.sub(r"[^A-Za-z0-9_-]", "", str(value))[:100] or "session"

    @staticmethod
    def _safe_filename(value):
        cleaned = re.sub(r"[<>:\"/\\|?*]", "", str(value or "")).strip(" .")
        return cleaned[:100] or "Reading Session"

    @staticmethod
    def _safe_folder(value):
        parts = [ReadingNoteProcessor._safe_filename(part) for part in re.split(r"[/\\]+", value)]
        return Path(*[part for part in parts if part])

    @staticmethod
    def _bounded_environment_integer(name, default, minimum, maximum):
        try:
            value = int(os.environ.get(name, str(default)).strip())
        except (TypeError, ValueError):
            value = default
        return max(minimum, min(maximum, value))

    @classmethod
    def _vault_subdir(cls, vault_path, folder_name):
        output_dir = (vault_path / cls._safe_folder(folder_name)).resolve()
        cls._confirm_inside_vault(vault_path, output_dir)
        return output_dir

    @staticmethod
    def _confirm_inside_vault(vault_path, output_dir):
        if vault_path not in output_dir.parents and output_dir != vault_path:
            raise ReadingNoteError("The configured Obsidian folder is outside the vault.")
