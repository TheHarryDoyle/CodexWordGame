import html
import ipaddress
import json
import mimetypes
import os
import re
import socket
import sqlite3
import ssl
import threading
import time
import uuid
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from afoqt_practice import AfoqtVerbalAnalogiesBank
from afoqt_reading import AfoqtReadingComprehensionBank
from afoqt_word_knowledge import AfoqtWordKnowledgeBank
from avalon_dashboard import AvalonDashboardStore
from daily_operations import DailyOperationsStore
from health_integrations import HealthIntegrationStore
from question import QuestionFactory
from handwriting_ocr import HandwritingOcr, HandwritingOcrError
from hub_stats import ActivityStore
from imported_practice import ImportedPracticeBank, SECTION_CONFIG
from log_practice import LogPracticeBank
from reading_library import ReadingLibraryStore
from reading_notes import MAX_AUDIO_BYTES, ReadingNoteError, ReadingNoteProcessor
from reading_pdf_renderer import ReadingPdfRenderer
from settings import (
    CERTIFICATION_PDF_QUESTIONS_FILE,
    GRE_PDF_QUESTIONS_FILE,
    HUB_ACTIVITY_FILE,
    ROUND_LENGTH,
)
from stats import ProgressManager
from vocab import VocabBank
from vocab_builder_roots import VocabularyBuilderRootBank
from function_transformations import (
    FunctionTransformationsBank,
    FunctionTransformationTutor,
    TransformationTutorError,
)

try:
    from factorization_practice import FactorizationPracticeBank
except ImportError as exc:
    FactorizationPracticeBank = None
    FACTORIZATION_IMPORT_ERROR = str(exc)
else:
    FACTORIZATION_IMPORT_ERROR = ""


class UnavailableSourceLockedPracticeBank:
    """Compatibility object for material intentionally omitted from the public snapshot."""

    @staticmethod
    def public_sections():
        return []

    @staticmethod
    def public_questions(_section=None):
        return []

    @staticmethod
    def summary():
        return {
            "available": False,
            "question_count": 0,
            "section_count": 0,
            "reason": "Source-locked practice material is not included in the public review snapshot.",
        }

    @staticmethod
    def get(_question_id):
        raise KeyError("Source-locked practice material is unavailable.")

    @staticmethod
    def check(_question_id, _choice):
        return False

    @staticmethod
    def feedback(_question, _choice):
        return {
            "correct_choice": "",
            "correct_answer": "",
            "explanation": "Source-locked practice material is unavailable.",
        }


def load_local_env(path=None):
    env_path = path or os.environ.get(
        "CODEX_ENV_FILE",
        os.path.join(os.path.dirname(__file__), ".env"),
    )
    try:
        with open(env_path, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except FileNotFoundError:
        return False

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and not os.environ.get(key):
            os.environ[key] = value
    return True


load_local_env()


BASE_DIR = os.path.dirname(__file__)
HOST = "0.0.0.0"
PORT = int(os.environ.get("CODEX_PORT", "8000"))
WEB_DIR = os.path.join(BASE_DIR, "web")
HTTPS_CERT_FILE = os.environ.get("CODEX_HTTPS_CERT_FILE", "").strip()
HTTPS_KEY_FILE = os.environ.get("CODEX_HTTPS_KEY_FILE", "").strip()
PUBLIC_BASE_URL = os.environ.get("CODEX_PUBLIC_BASE_URL", "").strip().rstrip("/")
HEALTH_AUTO_SYNC_SECONDS = int(os.environ.get("CODEX_HEALTH_AUTO_SYNC_SECONDS", "21600") or 0)
HEALTH_AUTO_SYNC_PROVIDERS = [
    item.strip()
    for item in os.environ.get("CODEX_HEALTH_AUTO_SYNC_PROVIDERS", "withings,google_health").split(",")
    if item.strip()
]
HEALTH_AUTO_SYNC_ON_START = os.environ.get("CODEX_HEALTH_AUTO_SYNC_ON_START", "1").lower() not in {
    "0",
    "false",
    "no",
    "off",
}
KHAN_IMPORT_STATUS_FILE = os.environ.get(
    "CODEX_KHAN_IMPORT_STATUS_FILE",
    os.path.join(os.path.dirname(__file__), "data", "khan_import_status.json"),
)
EXTERNAL_IMPORT_STATUS_FILES = {
    "codechef": os.environ.get(
        "CODEX_CODECHEF_IMPORT_STATUS_FILE",
        os.path.join(os.path.dirname(__file__), "data", "codechef_import_status.json"),
    ),
    "duolingo": os.environ.get(
        "CODEX_DUOLINGO_IMPORT_STATUS_FILE",
        os.path.join(os.path.dirname(__file__), "data", "duolingo_import_status.json"),
    ),
}
APP_ROUTES = {
    "/",
    "/vocab",
    "/gre",
    "/gre/text-completion",
    "/gre/quant",
    "/gre/writing",
    "/certifications",
    "/certifications/aws-devops",
    "/certifications/terraform",
    "/certifications/pmp",
    "/afoqt",
    "/afoqt/verbal-analogies",
    "/afoqt/word-knowledge",
    "/afoqt/reading-comprehension",
    "/afoqt/official-samples",
    "/daily",
    "/health",
    "/reading",
    "/miner",
    "/roots",
    "/math",
    "/logs",
    "/factorization",
    "/transformations",
    "/stats",
}

CORRECT_SCORE = 100
STREAK_BONUS = 12
WRONG_SCORE_PENALTY = 35
MAX_JSON_REQUEST_BYTES = 12 * 1024 * 1024
MAX_READING_AUDIO_REQUEST_BYTES = ((MAX_AUDIO_BYTES + 2) // 3) * 4 + 1024 * 1024

MODE_LABELS = {
    "daily": "Daily Plan",
    "unseen": "Unseen Word Sort",
    "backlog": "Due + Weak Drill",
    "precision": "Precision Drill",
    "mixed": "Mixed Run",
    "definition": "Dictionary Run",
    "reverse": "Reverse Run",
    "synonym": "Synonym Run",
    "antonym": "Antonym Run",
    "sentence": "Sentence Run",
}


class StudySession:
    def __init__(self, activity_store=None):
        self.lock = threading.RLock()
        self.progress_manager = ProgressManager(os.environ.get("CODEX_PROGRESS_FILE", "data/progress.json"))
        self.progress = self.progress_manager.load()
        self.vocab = VocabBank()
        self.vocab.load(self.progress.get("custom_vocab", []))
        self.question_factory = QuestionFactory(self.vocab)
        self.mode = "definition"
        self.current_question = None
        self.current_question_token = ""
        self.question_started_at = time.monotonic()
        self.score = 0
        self.streak = 0
        self.round_number = 1
        self.round_answered = 0
        self.round_correct = 0
        self.total_answered_this_run = 0
        self.total_correct_this_run = 0
        self.round_missed_words = []
        self.round_correct_words = []
        self.feedback = ""
        self.last_answer_word = ""
        self.activity_store = activity_store
        self.activity_session_id = f"web-{uuid.uuid4().hex[:12]}"

    def add_custom_vocab(self, entry):
        global AFOQT_WORD_KNOWLEDGE_BANK

        word = str(entry.get("word", "")).strip().lower()
        if not word:
            return {"ok": False, "message": "That vocabulary term is invalid."}
        existing = self.vocab.get(word)
        added = False if existing else self.progress_manager.add_custom_vocab(entry)
        if added:
            self.vocab.add_entry(entry)
            AFOQT_WORD_KNOWLEDGE_BANK = AfoqtWordKnowledgeBank(self.vocab)
        self.progress_manager.flag_unknown_word(word, "afoqt:verbal_analogies:unknown_flag")
        self.progress = self.progress_manager.progress
        return {
            "ok": True,
            "added": added,
            "flagged": True,
            "message": (
                f"{word} was added to Word Game and marked for review."
                if added
                else f"{word} was marked for Word Game review."
            ),
        }

    def record_vocab_credit_from_analogy(self, question, selected_choice, correct):
        pair_terms = question.get("pair_terms", {})
        if correct:
            candidate_terms = list(pair_terms.get("prompt", []))
            candidate_terms.extend(pair_terms.get("choices", {}).get(question["correct_choice"], []))
            credit_type = "partial_vocab_rep"
        else:
            candidate_terms = list(pair_terms.get("prompt", []))
            candidate_terms.extend(pair_terms.get("choices", {}).get(selected_choice, []))
            credit_type = "exposure_only"
        credits = []
        seen = set()
        for term in candidate_terms:
            entry = self.vocab.get(term)
            if not entry or entry.word.lower() in seen:
                continue
            seen.add(entry.word.lower())
            credits.append({"word": entry.word, "credit_type": credit_type})
            if credit_type == "partial_vocab_rep" and len(credits) >= 4:
                break
        applied = self.progress_manager.apply_exam_vocab_credits(
            credits,
            source_module="afoqt",
            source_section="verbal_analogies",
            question_id=question["id"],
        )
        self.progress = self.progress_manager.progress
        if self.activity_store:
            self.activity_store.record_vocab_credit_events(
                applied,
                source_module="afoqt",
                source_section="verbal_analogies",
                question_id=question["id"],
                correctness=correct,
                relation_type=question["relation_type"],
            )
        return applied

    def record_relation_exposure(self, question, section):
        credits = []
        for term in question.get("pair_terms", {}).get("prompt", []):
            entry = self.vocab.get(term)
            if entry and entry.word not in {item["word"] for item in credits}:
                credits.append({"word": entry.word, "credit_type": "exposure_only"})
        applied = self.progress_manager.apply_exam_vocab_credits(
            credits,
            source_module="afoqt",
            source_section=section,
            question_id=question["id"],
        )
        self.progress = self.progress_manager.progress
        if self.activity_store:
            self.activity_store.record_vocab_credit_events(
                applied,
                source_module="afoqt",
                source_section=section,
                question_id=question["id"],
                correctness=None,
                relation_type=question["relation_type"],
            )
        return applied

    def record_word_knowledge_rep(self, question, correct):
        applied = self.progress_manager.apply_exam_vocab_credits(
            [
                {
                    "word": question["word"],
                    "credit_type": "full_vocab_rep",
                    "correct": bool(correct),
                }
            ],
            source_module="afoqt",
            source_section="word_knowledge",
            question_id=question["id"],
        )
        self.progress = self.progress_manager.progress
        if self.activity_store:
            self.activity_store.record_vocab_credit_events(
                applied,
                source_module="afoqt",
                source_section="word_knowledge",
                question_id=question["id"],
                correctness=correct,
                relation_type="direct_definition",
            )
        return applied

    def record_reading_vocab_credit(self, question, correct):
        word = str(question.get("vocab_word", "")).strip().lower()
        entry = self.vocab.get(word) if word else None
        if not entry:
            return []
        credit_type = "partial_vocab_rep" if correct else "exposure_only"
        applied = self.progress_manager.apply_exam_vocab_credits(
            [{"word": entry.word, "credit_type": credit_type}],
            source_module="afoqt",
            source_section="reading_comprehension",
            question_id=question["id"],
        )
        self.progress = self.progress_manager.progress
        if self.activity_store:
            self.activity_store.record_vocab_credit_events(
                applied,
                source_module="afoqt",
                source_section="reading_comprehension",
                question_id=question["id"],
                correctness=correct,
                relation_type="vocabulary_in_context",
            )
        return applied

    def record_gre_text_completion_credit(self, question, correct):
        answers = set(question.get("correct_answers", []))
        answer_text = next(
            (
                str(choice.get("text", "")).strip().lower()
                for choice in question.get("choices", [])
                if choice.get("label") in answers
            ),
            "",
        )
        entry = self.vocab.get(answer_text) if answer_text else None
        if not entry:
            return []
        credit_type = "partial_vocab_rep" if correct else "exposure_only"
        applied = self.progress_manager.apply_exam_vocab_credits(
            [{"word": entry.word, "credit_type": credit_type}],
            source_module="gre",
            source_section="text_completion",
            question_id=question["id"],
        )
        self.progress = self.progress_manager.progress
        if self.activity_store:
            self.activity_store.record_vocab_credit_events(
                applied,
                source_module="gre",
                source_section="text_completion",
                question_id=question["id"],
                correctness=correct,
                relation_type="context_completion",
            )
        return applied

    def word_knowledge_status(self):
        per_word = self.progress.get("per_word", {})
        counts = {"unseen": 0, "learning": 0, "due": 0, "weak": 0, "mastered": 0}
        for entry in self.vocab.entries:
            stats = per_word.get(entry.word, {})
            if stats.get("seen_count", 0) == 0:
                counts["unseen"] += 1
                continue
            status = self.progress_manager.word_status(stats)
            if status in {"weak", "leech"}:
                counts["weak"] += 1
            elif status == "review":
                counts["due"] += 1
            elif status == "mastered":
                counts["mastered"] += 1
            else:
                counts["learning"] += 1
        return counts

    def analogy_deck_coverage(self, questions):
        represented = set()
        by_relation = {"synonym": set(), "antonym": set()}
        for question in questions:
            pair_terms = question.get("pair_terms", {})
            tested_terms = list(pair_terms.get("prompt", []))
            tested_terms.extend(pair_terms.get("choices", {}).get(question["correct_choice"], []))
            for term in tested_terms:
                entry = self.vocab.get(term)
                if entry:
                    represented.add(entry.word.lower())
                    if question["relation_type"] in by_relation:
                        by_relation[question["relation_type"]].add(entry.word.lower())
        total = len(self.vocab.entries)
        weak_due = {
            word
            for word, stats in self.progress.get("per_word", {}).items()
            if stats.get("status") in {"review", "weak", "leech"}
        }
        return {
            "represented_words": len(represented),
            "total_words": total,
            "percent": 0 if total == 0 else round(len(represented) / total * 100, 1),
            "synonym_covered_words": len(by_relation["synonym"]),
            "antonym_covered_words": len(by_relation["antonym"]),
            "uncovered_words": max(0, total - len(represented)),
            "weak_due_uncovered_words": len(weak_due - represented),
        }

    def start(self, mode):
        with self.lock:
            self.mode = mode if mode in MODE_LABELS else "definition"
            self.score = 0
            self.streak = 0
            self.round_number = 1
            self.round_answered = 0
            self.round_correct = 0
            self.total_answered_this_run = 0
            self.total_correct_this_run = 0
            self.round_missed_words = []
            self.round_correct_words = []
            self.feedback = ""
            self.last_answer_word = ""
            return self.next_question()

    def next_question(self):
        daily_section = self.current_daily_section_key()
        self.current_question = self.question_factory.make_question(
            self.mode,
            self.progress,
            boss=False,
            current_round=self.round_number,
            daily_section=daily_section,
        )
        self.current_question_token = uuid.uuid4().hex
        self.question_started_at = time.monotonic()
        return self.state_payload("question")

    def answer(self, answer, question_token=""):
        with self.lock:
            if not self.current_question:
                if question_token:
                    return self.stale_answer_payload("summary" if self.round_answered >= ROUND_LENGTH else "menu")
                return self.next_question()

            if question_token and question_token != self.current_question_token:
                return self.stale_answer_payload("question")

            question = self.current_question
            correct = self.normalize_answer(answer) == self.normalize_answer(question.correct_answer)
            response_seconds = max(0, time.monotonic() - self.question_started_at)
            self.last_answer_word = question.source_word
            self.round_answered += 1
            self.total_answered_this_run += 1

            if correct:
                self.round_correct += 1
                self.total_correct_this_run += 1
                self.streak += 1
                self.score += CORRECT_SCORE + self.streak * STREAK_BONUS
                if question.source_word not in self.round_correct_words:
                    self.round_correct_words.append(question.source_word)
                self.feedback = f"Correct: {self.correction_text(question)}"
            else:
                self.streak = 0
                self.score = max(0, self.score - WRONG_SCORE_PENALTY)
                if question.source_word not in self.round_missed_words:
                    self.round_missed_words.append(question.source_word)
                self.feedback = f"Wrong. Correct answer: {self.correction_text(question)}"

            self.progress_manager.record_answer(
                question.source_word,
                correct,
                self.score,
                self.streak,
                round_number=self.round_number,
                response_seconds=response_seconds,
                daily_mode=self.mode == "daily",
                daily_section=self.current_daily_section_key(),
                selected_answer=answer,
                correct_answer=question.correct_answer,
                typed=bool(question.typing_answer),
                mode=self.mode,
            )
            self.progress = self.progress_manager.progress
            if self.activity_store:
                self.activity_store.record_event(
                    module="vocab",
                    section="vocabulary",
                    mode=self.mode,
                    question_type=question.question_type,
                    item_key=question.source_word,
                    correct=correct,
                    response_seconds=response_seconds,
                    source="web",
                    session_id=self.activity_session_id,
                )

            if self.round_answered >= ROUND_LENGTH:
                self.current_question = None
                self.current_question_token = ""
                return self.summary_payload()
            return self.next_question()

    def stale_answer_payload(self, state):
        payload = self.summary_payload() if state == "summary" else self.state_payload(state)
        payload["stale_answer"] = True
        return payload

    def next_round(self):
        with self.lock:
            self.round_number += 1
            self.round_answered = 0
            self.round_correct = 0
            self.round_missed_words = []
            self.round_correct_words = []
            self.feedback = ""
            self.last_answer_word = ""
            return self.next_question()

    def normalize_answer(self, value):
        return " ".join(str(value).strip().lower().split())

    def correction_text(self, question):
        entry = self.vocab.get(question.source_word)
        if entry:
            if question.question_type in ("synonym", "antonym"):
                return f"{question.correct_answer} | {entry.word} - {entry.definition}"
            return f"{entry.word} - {entry.definition}"
        return question.correct_answer

    def question_payload(self):
        if not self.current_question:
            return None
        question = self.current_question
        return {
            "token": self.current_question_token,
            "prompt": question.prompt,
            "type": question.question_type,
            "choices": question.choices,
            "source_word": question.source_word,
            "typing_answer": question.typing_answer or "",
        }

    def state_payload(self, state):
        with self.lock:
            total = max(1, self.total_answered_this_run)
            accuracy = 0 if self.total_answered_this_run == 0 else self.total_correct_this_run / total * 100
            daily = self.progress_manager.daily_status(len(self.vocab.entries))
            if self.activity_store:
                daily["all_study_today"] = self.activity_store.summary()["today"]["answered"]
            return {
                "state": state,
                "mode": self.mode,
                "mode_label": MODE_LABELS.get(self.mode, self.mode),
                "question": self.question_payload(),
                "feedback": self.feedback,
                "last_answer_word": self.last_answer_word,
                "score": self.score,
                "streak": self.streak,
                "round_number": self.round_number,
                "round_answered": self.round_answered,
                "round_length": ROUND_LENGTH,
                "accuracy": round(accuracy),
                "daily": daily,
            }

    def current_daily_section_key(self):
        if self.mode == "unseen":
            return "new"
        if self.mode == "backlog":
            return "backlog"
        if self.mode != "daily":
            return ""
        return self.progress_manager.daily_status(len(self.vocab.entries))["current_section"]["key"]

    def summary_payload(self):
        accuracy = 0 if self.round_answered == 0 else self.round_correct / self.round_answered * 100
        return {
            **self.state_payload("summary"),
            "round_accuracy": round(accuracy),
            "missed_words": self.word_notes(self.round_missed_words),
            "correct_words": self.word_notes(self.round_correct_words),
        }

    def word_notes(self, words):
        notes = []
        for word in words:
            entry = self.vocab.get(word)
            if entry:
                notes.append(
                    {
                        "word": entry.word,
                        "part_of_speech": entry.part_of_speech,
                        "definition": entry.definition,
                        "synonyms": entry.synonyms,
                        "antonyms": entry.antonyms,
                        "example_sentence": entry.example_sentence,
                        "memory_hook": entry.memory_hook,
                        "source_tags": entry.source_tags,
                    }
                )
        return notes

    def review_payload(self):
        return {"words": self.word_notes(self.review_words())}

    def review_words(self):
        per_word = self.progress.get("per_word", {})
        words = set(self.progress.get("missed_words", []))
        for word, stats in per_word.items():
            if stats.get("missed_count", 0) > stats.get("correct_count", 0):
                words.add(word)
        return sorted(
            words,
            key=lambda word: (
                per_word.get(word, {}).get("missed_count", 0) <= per_word.get(word, {}).get("correct_count", 0),
                per_word.get(word, {}).get("mastery_score", 0),
                -per_word.get(word, {}).get("missed_count", 0),
                word.lower(),
            ),
        )

    def stats_payload(self):
        progress = self.progress
        total = progress.get("total_questions_answered", 0)
        correct = progress.get("total_correct", 0)
        accuracy = 0 if total == 0 else correct / total * 100
        return {
            "total": total,
            "correct": correct,
            "wrong": progress.get("total_wrong", 0),
            "accuracy": round(accuracy, 1),
            "best_score": progress.get("best_score", 0),
            "best_streak": progress.get("best_streak", 0),
            "review_count": len(progress.get("missed_words", [])),
            "daily": self.progress_manager.daily_status(len(self.vocab.entries)),
            "rows": self.word_stat_rows(),
        }

    def word_stat_rows(self):
        rows = []
        per_word = self.progress.get("per_word", {})
        for entry in self.vocab.entries:
            stats = per_word.get(entry.word, {})
            seen = stats.get("seen_count", 0)
            correct = stats.get("correct_count", 0)
            missed = stats.get("missed_count", 0)
            accuracy = 0 if seen == 0 else correct / seen * 100
            next_due = stats.get("next_due", "")
            status = self.progress_manager.word_status(stats) if stats else "new"
            days_until_due = self.days_until(next_due)
            rows.append(
                {
                    "word": entry.word,
                    "part_of_speech": entry.part_of_speech,
                    "definition": entry.definition,
                    "difficulty": entry.difficulty,
                    "source_tags": entry.source_tags,
                    "seen": seen,
                    "correct": correct,
                    "missed": missed,
                    "accuracy": round(accuracy),
                    "mastery": stats.get("mastery_score", 0),
                    "status": status,
                    "next_due": next_due,
                    "days_until_due": days_until_due,
                    "due_now": bool(seen and days_until_due is not None and days_until_due <= 0),
                    "interval_days": stats.get("interval_days", 0),
                    "ease_factor": stats.get("ease_factor", 2.3),
                    "consecutive_correct": stats.get("consecutive_correct", 0),
                    "consecutive_wrong": stats.get("consecutive_wrong", 0),
                    "lapse_count": stats.get("lapse_count", 0),
                    "last_seen": stats.get("last_seen", ""),
                    "last_correct": stats.get("last_correct", ""),
                    "last_wrong": stats.get("last_wrong", ""),
                    "last_response": stats.get("last_response_seconds", 0),
                    "avg_response": stats.get("average_response_seconds", 0),
                    "exam_exposures": stats.get("exam_exposure_count", 0),
                    "exam_partial": stats.get("exam_partial_correct_count", 0),
                    "exam_full_correct": stats.get("exam_full_correct_count", 0),
                    "exam_full_wrong": stats.get("exam_full_wrong_count", 0),
                    "exam_unknown": stats.get("exam_unknown_count", 0),
                }
            )
        priority = {"leech": 0, "weak": 1, "review": 2, "learning": 3, "new": 4, "mastered": 5}
        return sorted(
            rows,
            key=lambda row: (
                priority.get(row["status"], 6),
                row["days_until_due"] if row["days_until_due"] is not None else 99999,
                -row["missed"],
                row["mastery"],
                row["word"].lower(),
            ),
        )

    def days_until(self, next_due):
        if not next_due:
            return None
        try:
            due_date = date.fromisoformat(str(next_due))
        except ValueError:
            return None
        return (due_date - date.today()).days

    def clear_review(self):
        self.progress_manager.clear_missed_words()
        self.progress = self.progress_manager.progress
        return self.review_payload()


ACTIVITY_STORE = ActivityStore(os.environ.get("CODEX_ACTIVITY_DB", HUB_ACTIVITY_FILE))
DAILY_OPERATIONS = DailyOperationsStore(ACTIVITY_STORE)
HEALTH_INTEGRATIONS = HealthIntegrationStore(ACTIVITY_STORE)
READING_LIBRARY = ReadingLibraryStore(ACTIVITY_STORE)
AVALON_DASHBOARD = AvalonDashboardStore()
SESSION = StudySession(ACTIVITY_STORE)
ACTIVITY_STORE.seed_vocab_baselines(SESSION.progress)
LOG_BANK = LogPracticeBank()
AFOQT_ANALOGIES_BANK = AfoqtVerbalAnalogiesBank()
AFOQT_OFFICIAL_BANK = UnavailableSourceLockedPracticeBank()
AFOQT_WORD_KNOWLEDGE_BANK = AfoqtWordKnowledgeBank(SESSION.vocab)
AFOQT_READING_BANK = AfoqtReadingComprehensionBank()
VOCAB_BUILDER_ROOT_BANK = VocabularyBuilderRootBank(vocab_bank=SESSION.vocab)
IMPORTED_PRACTICE_BANK = ImportedPracticeBank(
    GRE_PDF_QUESTIONS_FILE,
    CERTIFICATION_PDF_QUESTIONS_FILE,
    SESSION.vocab,
)
HANDWRITING_OCR = HandwritingOcr()
READING_NOTES = ReadingNoteProcessor(
    DAILY_OPERATIONS,
    audio_dir=os.environ.get("CODEX_READING_AUDIO_DIR", "data/reading_audio"),
)
READING_PDF_RENDERER = ReadingPdfRenderer()
TRANSFORMATION_BANK = FunctionTransformationsBank()
TRANSFORMATION_TUTOR = FunctionTransformationTutor()
FACTORIZATION_BANK = None
FACTORIZATION_ERROR = FACTORIZATION_IMPORT_ERROR

SPANISH_CONVERSATION_OPERATION_LOCK = threading.RLock()


def serialized_spanish_conversation_operation(method):
    """Keep Spanish transcript/review/file updates atomic across browser requests."""

    def serialized(self, body):
        with SPANISH_CONVERSATION_OPERATION_LOCK:
            return method(self, body)

    return serialized


if FactorizationPracticeBank:
    try:
        FACTORIZATION_BANK = FactorizationPracticeBank()
    except (FileNotFoundError, ValueError) as exc:
        FACTORIZATION_ERROR = str(exc)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_url = urlparse(self.path)
        request_path = unquote(parsed_url.path)
        query = parse_qs(parsed_url.query)
        if request_path == "/api/health/withings/connect":
            self.start_withings_authorization()
        elif request_path == "/api/health/withings/callback":
            self.finish_withings_authorization(query)
        elif request_path in {"/api/health/google/connect", "/api/health/fitbit/connect"}:
            self.start_google_health_authorization()
        elif request_path in {"/api/health/google/callback", "/api/health/fitbit/callback"}:
            self.finish_google_health_authorization(query)
        elif self.path == "/api/state":
            self.send_json(SESSION.state_payload("question" if SESSION.current_question else "menu"))
        elif self.path == "/api/stats":
            self.send_json(SESSION.stats_payload())
        elif self.path == "/api/review":
            self.send_json(SESSION.review_payload())
        elif self.path == "/api/hub/stats":
            payload = ACTIVITY_STORE.summary()
            payload["daily_operations"] = self.daily_payload()
            self.send_json(payload)
        elif self.path == "/api/math/review":
            self.send_json(self.math_review_payload())
        elif self.path == "/api/daily":
            self.send_json(self.daily_payload())
        elif self.path == "/api/health":
            self.send_json(HEALTH_INTEGRATIONS.dashboard())
        elif self.path == "/api/reading/library":
            self.send_json(READING_LIBRARY.library_payload())
        elif request_path.startswith("/api/reading/pdf-info/"):
            item_id = request_path.rsplit("/", 1)[-1]
            self.send_reading_pdf_info(item_id)
        elif request_path.startswith("/api/reading/pdf-thumb/"):
            item_id = request_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            self.send_reading_pdf_thumbnail(item_id)
        elif request_path.startswith("/api/reading/pdf-page/"):
            self.send_reading_pdf_page(request_path)
        elif request_path.startswith("/api/reading/file/"):
            item_id = request_path.rsplit("/", 1)[-1]
            self.send_reading_pdf(item_id)
        elif self.path == "/api/avalon/dashboard":
            self.send_json(AVALON_DASHBOARD.dashboard_payload())
        elif self.path == "/api/roots/questions":
            self.send_json(self.root_practice_payload())
        elif self.path == "/api/gre/overview":
            self.send_json(self.imported_practice_overview("gre"))
        elif self.path == "/api/certifications/overview":
            self.send_json(self.imported_practice_overview("certifications"))
        elif self.path == "/api/gre/text-completion/questions":
            self.send_json(self.imported_practice_payload("gre_verbal"))
        elif self.path == "/api/gre/quant/questions":
            self.send_json(self.imported_practice_payload("gre_quant"))
        elif self.path == "/api/gre/writing/prompts":
            self.send_json({"ok": True, **IMPORTED_PRACTICE_BANK.writing_payload()})
        elif self.path == "/api/certifications/aws-devops/questions":
            self.send_json(self.imported_practice_payload("aws_devops_professional"))
        elif self.path == "/api/certifications/terraform/questions":
            self.send_json(self.imported_practice_payload("terraform_associate"))
        elif self.path == "/api/certifications/pmp/questions":
            self.send_json(self.imported_practice_payload("pmp_legacy"))
        elif unquote(self.path.split("?", 1)[0]).startswith("/api/imported-practice/questions/"):
            section_key = unquote(self.path.split("?", 1)[0]).rsplit("/", 1)[-1]
            self.send_json(self.imported_practice_payload(section_key))
        elif self.path == "/api/afoqt/verbal-analogies/questions":
            progress = ACTIVITY_STORE.item_progress("afoqt", "verbal_analogies")
            diagnostics = ACTIVITY_STORE.afoqt_analogy_diagnostics()
            relationship_diagnostics = ACTIVITY_STORE.afoqt_relationship_diagnostics()
            self.send_json(
                {
                    "questions": AFOQT_ANALOGIES_BANK.public_questions(),
                    "official_question_ids": AFOQT_ANALOGIES_BANK.official_question_ids(),
                    "progress": progress,
                    "diagnostics": diagnostics,
                    "relationship_diagnostics": relationship_diagnostics,
                    "relationship_choices": AFOQT_ANALOGIES_BANK.relationship_choices(),
                    "relationship_progress": ACTIVITY_STORE.item_progress(
                        "afoqt", "relationship_recognition"
                    ),
                    "synonym_antonym_progress": ACTIVITY_STORE.item_progress(
                        "afoqt", "synonym_antonym"
                    ),
                    "targeted_question_ids": AFOQT_ANALOGIES_BANK.targeted_question_ids(
                        diagnostics,
                        SESSION.progress.get("custom_vocab", []),
                        progress,
                        relationship_diagnostics,
                        SESSION.progress,
                    ),
                    "deck_coverage": SESSION.analogy_deck_coverage(AFOQT_ANALOGIES_BANK.questions),
                    "candidate_summary": AFOQT_ANALOGIES_BANK.candidate_summary(),
                    "section_format": AFOQT_ANALOGIES_BANK.section_format(),
                }
            )
        elif self.path == "/api/afoqt/word-knowledge/questions":
            progress = ACTIVITY_STORE.item_progress("afoqt", "word_knowledge")
            self.send_json(
                {
                    "questions": AFOQT_WORD_KNOWLEDGE_BANK.public_questions(),
                    "official_questions": [
                        {
                            **question,
                            "difficulty": SESSION.vocab.get(question["word"]).difficulty,
                            "source_type": "official_legacy",
                        }
                        for question in AFOQT_OFFICIAL_BANK.public_questions(
                            "word_knowledge"
                        )
                    ],
                    "progress": progress,
                    "diagnostics": ACTIVITY_STORE.afoqt_word_knowledge_diagnostics(),
                    "status": SESSION.word_knowledge_status(),
                    "study_question_ids": AFOQT_WORD_KNOWLEDGE_BANK.select_question_ids(
                        "study", SESSION.progress, progress, 20
                    ),
                    "targeted_question_ids": AFOQT_WORD_KNOWLEDGE_BANK.select_question_ids(
                        "targeted", SESSION.progress, progress, 20
                    ),
                    "unseen_question_ids": AFOQT_WORD_KNOWLEDGE_BANK.select_question_ids(
                        "unseen", SESSION.progress, progress, 20
                    ),
                    "timed_question_ids": AFOQT_WORD_KNOWLEDGE_BANK.select_question_ids(
                        "timed", SESSION.progress, progress, 25
                    ),
                    "section_format": AFOQT_WORD_KNOWLEDGE_BANK.section_format(),
                }
            )
        elif self.path == "/api/afoqt/reading-comprehension/questions":
            progress = ACTIVITY_STORE.item_progress("afoqt", "reading_comprehension")
            diagnostics = ACTIVITY_STORE.afoqt_reading_diagnostics()
            self.send_json(
                {
                    "questions": AFOQT_READING_BANK.public_questions(),
                    "progress": progress,
                    "diagnostics": diagnostics,
                    "study_question_ids": AFOQT_READING_BANK.select_question_ids(
                        "study", progress, diagnostics, 10
                    ),
                    "targeted_question_ids": AFOQT_READING_BANK.select_question_ids(
                        "targeted", progress, diagnostics, 10
                    ),
                    "timed_question_ids": AFOQT_READING_BANK.select_question_ids(
                        "timed", progress, diagnostics, 25
                    ),
                    "section_format": AFOQT_READING_BANK.section_format(),
                }
            )
        elif self.path == "/api/afoqt/official-samples/questions":
            self.send_json(self.afoqt_official_samples_payload())
        elif self.path == "/api/logs/problems":
            self.send_json(
                {
                    "problems": LOG_BANK.public_problems(),
                    "progress": ACTIVITY_STORE.item_progress("logs"),
                }
            )
        elif self.path == "/api/factorization/problems":
            if not FACTORIZATION_BANK:
                self.send_json(
                    {
                        "ok": False,
                        "message": self.factorization_setup_message(),
                        "problems": [],
                        "progress": {},
                    }
                )
            else:
                self.send_json(
                    {
                        "ok": True,
                        "problems": FACTORIZATION_BANK.public_problems(),
                        "progress": ACTIVITY_STORE.item_progress("factorization"),
                    }
                )
        elif self.path == "/api/transformations/problems":
            self.send_json(
                {
                    "ok": True,
                    "problems": TRANSFORMATION_BANK.public_problems(),
                    "progress": self.transformation_progress(),
                }
            )
        else:
            self.send_static()

    def do_POST(self):
        body = self.read_json()
        if body is None:
            return
        if self.path == "/api/start":
            self.send_json(SESSION.start(body.get("mode", "definition")))
        elif self.path == "/api/answer":
            self.send_json(SESSION.answer(body.get("answer", ""), body.get("question_token", "")))
        elif self.path == "/api/next-round":
            self.send_json(SESSION.next_round())
        elif self.path == "/api/clear-review":
            self.send_json(SESSION.clear_review())
        elif self.path == "/api/afoqt/verbal-analogies/answer":
            self.send_json(self.answer_afoqt_analogy(body))
        elif self.path == "/api/afoqt/verbal-analogies/relationship-answer":
            self.send_json(self.answer_afoqt_relationship(body))
        elif self.path == "/api/afoqt/verbal-analogies/add-vocab":
            self.send_json(self.add_afoqt_vocab(body))
        elif self.path == "/api/afoqt/word-knowledge/answer":
            self.send_json(self.answer_afoqt_word_knowledge(body))
        elif self.path == "/api/afoqt/reading-comprehension/answer":
            self.send_json(self.answer_afoqt_reading(body))
        elif self.path == "/api/afoqt/official-samples/answer":
            self.send_json(self.answer_afoqt_official_sample(body))
        elif self.path == "/api/logs/answer":
            self.send_json(self.answer_log_problem(body, reveal=False))
        elif self.path == "/api/logs/reveal":
            self.send_json(self.answer_log_problem(body, reveal=True))
        elif self.path == "/api/logs/ocr":
            self.send_json(self.recognize_log_work(body))
        elif self.path == "/api/factorization/answer":
            self.send_json(self.answer_factorization_problem(body, reveal=False))
        elif self.path == "/api/factorization/reveal":
            self.send_json(self.answer_factorization_problem(body, reveal=True))
        elif self.path == "/api/factorization/ocr":
            self.send_json(self.recognize_factorization_work(body))
        elif self.path == "/api/transformations/answer":
            self.send_json(self.answer_transformation_problem(body, reveal=False))
        elif self.path == "/api/transformations/reveal":
            self.send_json(self.answer_transformation_problem(body, reveal=True))
        elif self.path == "/api/transformations/follow-up":
            self.send_json(self.transformation_follow_up(body))
        elif self.path == "/api/transformations/adaptive-start":
            self.send_json(self.start_adaptive_transformations(body))
        elif self.path == "/api/transformations/reinforcement":
            self.send_json(self.transformation_reinforcement(body))
        elif self.path == "/api/imported-practice/answer":
            self.send_json(self.answer_imported_practice(body))
        elif self.path == "/api/roots/answer":
            self.send_json(self.answer_root_question(body))
        elif self.path == "/api/daily/start":
            self.send_json(self.start_daily_session(body))
        elif self.path == "/api/daily/complete":
            self.send_json(self.complete_daily_session(body))
        elif self.path == "/api/daily/cancel":
            self.send_json(self.cancel_daily_session(body))
        elif self.path == "/api/daily/profile":
            self.send_json(self.update_daily_profile(body))
        elif self.path == "/api/daily/rosetta-focus":
            if not self.is_rosetta_focus_request_allowed():
                self.send_json(
                    {
                        "ok": False,
                        "message": "Rosetta focus heartbeats are accepted only from the local Chrome helper.",
                    },
                    status=403,
                )
            else:
                self.send_json(self.record_rosetta_focus(body))
        elif self.path == "/api/daily/spanish-conversation":
            if not self.is_same_origin_request_allowed():
                self.send_json(
                    {
                        "ok": False,
                        "message": "Spanish transcript saves are accepted only from this Study Hub page.",
                    },
                    status=403,
                )
            else:
                self.send_json(self.save_spanish_conversation(body))
        elif self.path == "/api/daily/spanish-conversation/rebuild":
            if not self.is_same_origin_request_allowed():
                self.send_json(
                    {
                        "ok": False,
                        "message": "Spanish note rebuilds are accepted only from this Study Hub page.",
                    },
                    status=403,
                )
            else:
                self.send_json(self.rebuild_spanish_conversation(body))
        elif self.path == "/api/daily/spanish-voice/complete":
            if not self.is_same_origin_request_allowed():
                self.send_json(
                    {
                        "ok": False,
                        "message": "Spanish Voice completion is accepted only from this Study Hub page.",
                    },
                    status=403,
                )
            else:
                self.send_json(self.complete_spanish_voice(body))
        elif self.path == "/api/daily/khan/import":
            self.send_json(self.import_khan_daily_activity(body))
        elif self.path == "/api/daily/reading/note":
            self.send_json(self.add_reading_note(body))
        elif self.path == "/api/daily/reading/audio":
            self.send_json(self.add_reading_audio(body))
        elif self.path == "/api/daily/reading/transcribe":
            self.send_json(self.transcribe_reading_audio(body))
        elif self.path == "/api/daily/reading/transcribe-note":
            self.send_json(self.transcribe_reading_note(body))
        elif self.path == "/api/daily/reading/summarize":
            self.send_json(self.summarize_reading_session(body))
        elif self.path == "/api/daily/reading/export":
            self.send_json(self.export_reading_session(body))
        elif self.path == "/api/daily/routine/export":
            self.send_json(self.export_daily_routine(body))
        elif self.path == "/api/reading/start":
            self.send_json(self.start_reading_library_item(body))
        elif self.path == "/api/reading/position":
            self.send_json(self.save_reading_library_position(body))
        elif self.path == "/api/health/sample-import":
            self.send_json(
                {
                    "ok": False,
                    "message": (
                        "Demo health imports are disabled. Connect a provider or "
                        "use the connector ingestion API from an automated script."
                    ),
                    "dashboard": HEALTH_INTEGRATIONS.dashboard(),
                },
                status=410,
            )
        elif self.path == "/api/health/sync":
            result = HEALTH_INTEGRATIONS.sync_provider(str(body.get("provider", "")))
            self.send_json(result)
        elif self.path == "/api/health/observations":
            observations = body.get("observations", [])
            if not isinstance(observations, list):
                self.send_json(
                    {"ok": False, "message": "observations must be a list."},
                    status=400,
                )
            else:
                try:
                    self.send_json(
                        HEALTH_INTEGRATIONS.record_observations(
                            observations,
                            provider_hint=str(body.get("provider", "")),
                        )
                    )
                except ValueError as exc:
                    self.send_json({"ok": False, "message": str(exc)}, status=400)
        elif self.path == "/api/reading/scan":
            self.send_json(READING_LIBRARY.scan())
        else:
            self.send_error(404)

    def imported_practice_overview(self, module):
        sections = []
        for section_key, config in SECTION_CONFIG.items():
            if config["module"] != module:
                continue
            progress = ACTIVITY_STORE.item_progress(module, config["section"])
            payload = IMPORTED_PRACTICE_BANK.section_payload(section_key, progress)
            sections.append(
                {
                    "key": section_key,
                    "label": payload["label"],
                    "warning": payload["warning"],
                    "available": payload["available"],
                    "unavailable_reason": payload["unavailable_reason"],
                    "route": payload.get("route", ""),
                    "endpoint": payload.get("endpoint", ""),
                    "question_count": payload["question_count"],
                    "foundation_count": payload["foundation_count"],
                    "diagnostics": payload["diagnostics"],
                    "section_format": payload.get("section_format", {}),
                }
            )
        return {"ok": True, "module": module, "sections": sections}

    def imported_practice_payload(self, section_key):
        config = SECTION_CONFIG.get(section_key)
        if not config:
            return {"ok": False, "message": "Unknown practice section."}
        progress = ACTIVITY_STORE.item_progress(config["module"], config["section"])
        latest_details = {}
        if int(config.get("review_card_count", 0)):
            latest_events = ACTIVITY_STORE.latest_item_events(
                config["module"],
                config["section"],
                limit=1000,
            )
            latest_details = {
                event["item_key"]: {
                    **event["details"],
                    "last_correct": event["correct"],
                    "mode": event["mode"],
                    "occurred_at": event["occurred_at"],
                    "response_seconds": event["response_seconds"],
                }
                for event in latest_events
            }
        return {
            "ok": True,
            **IMPORTED_PRACTICE_BANK.section_payload(
                section_key,
                progress,
                latest_details,
            ),
        }

    def root_practice_payload(self):
        progress = ACTIVITY_STORE.item_progress("roots", "vocabulary_builder")
        return {
            "ok": True,
            "summary": VOCAB_BUILDER_ROOT_BANK.summary(),
            "questions": VOCAB_BUILDER_ROOT_BANK.public_questions(),
            "progress": progress,
            "diagnostics": VOCAB_BUILDER_ROOT_BANK.diagnostics(progress),
            "study_question_ids": VOCAB_BUILDER_ROOT_BANK.select_question_ids(
                "study", progress, 12
            ),
            "targeted_question_ids": VOCAB_BUILDER_ROOT_BANK.select_question_ids(
                "weak", progress, 12
            ),
            "meaning_question_ids": VOCAB_BUILDER_ROOT_BANK.select_question_ids(
                "meanings", progress, 12
            ),
            "family_question_ids": VOCAB_BUILDER_ROOT_BANK.select_question_ids(
                "families", progress, 12
            ),
        }

    def answer_root_question(self, body):
        try:
            question = VOCAB_BUILDER_ROOT_BANK.get(str(body.get("question_id", "")))
        except KeyError as exc:
            return {"ok": False, "message": str(exc)}
        selected = str(body.get("answer", "")).strip().upper()
        valid_labels = {choice["label"] for choice in question["choices"]}
        if selected not in valid_labels:
            return {"ok": False, "message": "Choose a valid answer."}
        correct = VOCAB_BUILDER_ROOT_BANK.check(question["id"], selected)
        feedback = VOCAB_BUILDER_ROOT_BANK.feedback(question, selected)
        ACTIVITY_STORE.record_event(
            module="roots",
            section="vocabulary_builder",
            mode=str(body.get("mode", "study")),
            question_type=question["question_type"],
            item_key=question["id"],
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "selected_choice": selected,
                "correct_choice": question["correct_choice"],
                "root_id": question["root_id"],
                "root": question["root"],
                "unit": question["unit"],
                "curation_status": feedback["curation_status"],
                "progress_json_impact": "none",
            },
        )
        progress = ACTIVITY_STORE.item_progress("roots", "vocabulary_builder")
        return {
            "ok": True,
            "correct": correct,
            **feedback,
            "item_progress": progress.get(question["id"], {}),
            "diagnostics": VOCAB_BUILDER_ROOT_BANK.diagnostics(progress),
        }

    def answer_imported_practice(self, body):
        section_key = str(body.get("section_key", ""))
        config = SECTION_CONFIG.get(section_key)
        if not config:
            return {"ok": False, "message": "Unknown practice section."}
        if section_key == "gre_writing":
            return {"ok": False, "message": "Writing prompts do not have an automatic answer key."}
        if not IMPORTED_PRACTICE_BANK.section_questions(section_key):
            return {
                "ok": False,
                "available": False,
                "message": "This optional local practice bank is not included in the public review snapshot.",
            }
        try:
            question = IMPORTED_PRACTICE_BANK.get(str(body.get("question_id", "")))
        except KeyError as exc:
            return {"ok": False, "message": str(exc)}
        if (
            question["source_bank"] != config["source_bank"]
            or question["question_type"] != config["question_type"]
        ):
            return {"ok": False, "message": "That question does not belong to this section."}
        selected = body.get("answers", [])
        if isinstance(selected, str):
            selected = [selected]
        selected = [str(value).strip().upper() for value in selected if str(value).strip()]
        valid_labels = {choice["label"] for choice in question["choices"]}
        if not selected or any(value not in valid_labels for value in selected):
            return {"ok": False, "message": "Choose at least one valid answer."}
        correct = IMPORTED_PRACTICE_BANK.check(question, selected)
        ACTIVITY_STORE.record_event(
            module=config["module"],
            section=config["section"],
            mode=str(body.get("mode", "study")),
            question_type=question["question_type"],
            item_key=question["id"],
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "selected_answers": selected,
                "correct_answers": question["correct_answers"],
                "source_bank": question["source_bank"],
            },
        )
        vocab_credit = []
        if section_key == "gre_verbal":
            vocab_credit = SESSION.record_gre_text_completion_credit(question, correct)
        progress = ACTIVITY_STORE.item_progress(config["module"], config["section"])
        return {
            "ok": True,
            "correct": correct,
            "selected_answers": selected,
            **IMPORTED_PRACTICE_BANK.feedback(question),
            "vocab_credit": vocab_credit,
            "item_progress": progress.get(question["id"], {}),
            "diagnostics": IMPORTED_PRACTICE_BANK.diagnostics(
                IMPORTED_PRACTICE_BANK.section_questions(section_key),
                progress,
            ),
        }

    def daily_payload(self):
        payload = DAILY_OPERATIONS.dashboard()
        payload["khan_import_status"] = self.khan_import_status()
        payload["external_import_statuses"] = self.external_import_statuses()
        word_game = SESSION.progress_manager.daily_status(len(SESSION.vocab.entries))
        activity = ACTIVITY_STORE.summary()
        word_game["all_study_today"] = activity["today"]["answered"]
        word_game["word_game_today_active_seconds"] = activity.get("today_by_module", {}).get("vocab", {}).get("active_seconds", 0)
        word_game["daily_mode_today_active_seconds"] = activity.get("vocab_today_by_mode", {}).get("daily", {}).get("active_seconds", 0)
        payload["word_game"] = word_game
        payload["today"]["completed"] += int(word_game.get("completed_today", False))
        payload["today"]["total"] += 1
        health = HEALTH_INTEGRATIONS.dashboard()
        payload["health"] = health
        payload["today"]["completed"] += int(
            health.get("required_total", 0) > 0
            and health.get("required_complete", 0) >= health.get("required_total", 0)
        )
        payload["today"]["total"] += 1
        reading = next(
            (routine for routine in payload["routines"] if routine["key"] == "kindle"),
            None,
        )
        active = reading.get("active_session") if reading else None
        reading_session = active or DAILY_OPERATIONS.latest_session("kindle", payload["date"])
        payload["reading_session"] = (
            DAILY_OPERATIONS.session_bundle(reading_session["session_id"])
            if reading_session
            else None
        )
        rosetta = next(
            (routine for routine in payload["routines"] if routine["key"] == "rosetta_stone"),
            None,
        )
        spanish_session = DAILY_OPERATIONS.latest_session(
            "rosetta_stone",
            payload["date"],
        )
        if spanish_session and spanish_session.get("status") != "completed":
            spanish_session = None
        if not spanish_session:
            recent_rosetta = DAILY_OPERATIONS.latest_session("rosetta_stone")
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            if (
                recent_rosetta
                and recent_rosetta["local_date"] == yesterday
                and recent_rosetta.get("status") == "completed"
            ):
                spanish_session = recent_rosetta
        payload["spanish_session"] = (
            {"session": self.spanish_session_status(spanish_session)}
            if spanish_session
            else None
        )
        payload["processor"] = READING_NOTES.status()
        return payload

    @staticmethod
    def spanish_session_status(session):
        conversation = session.get("details", {}).get("spanish_conversation", {})
        if not isinstance(conversation, dict):
            conversation = {}
        voice = session.get("details", {}).get("spanish_voice", {})
        if not isinstance(voice, dict):
            voice = {}
        if conversation.get("completed") and not voice.get("completed"):
            voice = {
                "completed": True,
                "completed_at": str(conversation.get("last_received_at", "")),
                "completion_method": "conversation_saved_legacy",
            }
        review_pending = bool(conversation.get("review_pending"))
        if "review_pending" not in conversation and conversation.get("completed"):
            review_pending = bool(
                READING_NOTES._validate_spanish_study_aid(
                    session.get("study_summary", "")
                )
            )
        return {
            "session_id": session["session_id"],
            "local_date": session["local_date"],
            "status": session["status"],
            "obsidian_ready": bool(session.get("obsidian_path")),
            "details": {
                "spanish_conversation": {
                    "completed": bool(conversation.get("completed")),
                    "count": int(conversation.get("count", 0) or 0),
                    "last_received_at": str(conversation.get("last_received_at", "")),
                    "review_pending": review_pending,
                },
                "spanish_voice": {
                    "completed": bool(voice.get("completed")),
                    "completed_at": str(voice.get("completed_at", "")),
                    "completion_method": str(voice.get("completion_method", "")),
                },
            },
        }

    def khan_import_status(self):
        if not os.path.exists(KHAN_IMPORT_STATUS_FILE):
            return {}
        try:
            with open(KHAN_IMPORT_STATUS_FILE, "r", encoding="utf-8") as handle:
                status = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            return {"ok": False, "message": f"Khan import status could not be read: {exc}"}
        allowed = {
            "ok",
            "target_date",
            "ran_at",
            "dry_run",
            "pages_scanned",
            "imported_count",
            "skipped_count",
            "total_minutes",
            "message",
            "error_type",
            "progress_unchanged",
        }
        return {key: status.get(key) for key in allowed if key in status}

    def external_import_statuses(self):
        statuses = {}
        for routine_key, status_file in EXTERNAL_IMPORT_STATUS_FILES.items():
            if not os.path.exists(status_file):
                continue
            try:
                with open(status_file, "r", encoding="utf-8") as handle:
                    status = json.load(handle)
            except (OSError, json.JSONDecodeError) as exc:
                statuses[routine_key] = {
                    "ok": False,
                    "message": f"Import status could not be read: {exc}",
                }
                continue
            allowed = {
                "ok",
                "provider",
                "target_date",
                "ran_at",
                "dry_run",
                "imported_count",
                "skipped_count",
                "message",
                "error_type",
                "progress_unchanged",
                "source_url",
                "source_urls",
                "evidence_count",
                "duolingo_streak",
                "streak_needs_lesson",
            }
            statuses[routine_key] = {
                key: status.get(key) for key in allowed if key in status
            }
        return statuses

    def start_daily_session(self, body):
        try:
            session = DAILY_OPERATIONS.start_session(
                str(body.get("routine_key", "")),
                body.get("details", {}),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "session": session, "dashboard": self.daily_payload()}

    def complete_daily_session(self, body):
        try:
            session = DAILY_OPERATIONS.complete_session(
                str(body.get("routine_key", "")),
                str(body.get("session_id", "")),
                body.get("quantity", 1),
                str(body.get("note", "")),
                body.get("details", {}),
                str(body.get("study_notes", "")),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        reading_item = {}
        reading_position_message = ""
        if session["routine_key"] == "kindle":
            try:
                reading_item = self.update_reading_library_position_from_session(session)
            except (KeyError, ValueError) as exc:
                reading_position_message = f" Reading position was not updated: {exc}"
        export = {}
        import_message = ""
        summary_message = ""
        source_url = str(session.get("details", {}).get("source_url", "")).strip()
        if session["routine_key"] != "kindle" and source_url:
            try:
                READING_NOTES.import_shared_chat(session["session_id"], source_url)
                session = DAILY_OPERATIONS.get_session(session["session_id"])
                import_message = " Imported the public ChatGPT conversation."
            except (KeyError, ValueError, ReadingNoteError) as exc:
                import_message = f" The ChatGPT source link was saved, but its conversation could not be imported: {exc}"
        if session["routine_key"] != "kindle" and session.get("study_notes"):
            try:
                READING_NOTES.summarize_routine(session["session_id"])
                session = DAILY_OPERATIONS.get_session(session["session_id"])
                summary_message = " Local Gemma organized the pasted notes."
            except (KeyError, ValueError, ReadingNoteError) as exc:
                summary_message = f" Notes were kept verbatim because local summarization was unavailable: {exc}"
        has_source_url = bool(source_url)
        if session["routine_key"] != "kindle" and (session.get("study_notes") or has_source_url):
            try:
                export = READING_NOTES.export_routine(session["session_id"])
                session = DAILY_OPERATIONS.get_session(session["session_id"])
            except (KeyError, ValueError, ReadingNoteError) as exc:
                export = {"export_message": str(exc)}
        message = "Session logged."
        if export.get("obsidian_path"):
            message = (
                f"Session logged and notes saved to Obsidian: {export['obsidian_path']}."
                f"{import_message}{summary_message}"
            )
        elif export.get("export_message"):
            message = f"Session logged. Obsidian export needs attention: {export['export_message']}"
        elif import_message or summary_message:
            message += import_message + summary_message
        return {
            "ok": True,
            "session": session,
            "reading_item": reading_item,
            **export,
            "message": message + reading_position_message,
            "dashboard": self.daily_payload(),
        }

    def cancel_daily_session(self, body):
        try:
            session = DAILY_OPERATIONS.cancel_session(str(body.get("session_id", "")))
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "session": session, "dashboard": self.daily_payload()}

    def update_daily_profile(self, body):
        try:
            profile = DAILY_OPERATIONS.update_profile(
                str(body.get("routine_key", "")),
                str(body.get("current_position", "")),
                str(body.get("next_step", "")),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "profile": profile, "dashboard": self.daily_payload()}

    def record_rosetta_focus(self, body):
        local_date_text = str(body.get("local_date", "")).strip()
        today = date.today()
        try:
            local_day = date.fromisoformat(local_date_text) if local_date_text else today
        except ValueError:
            return {
                "ok": False,
                "message": "Rosetta focus date must use YYYY-MM-DD.",
                "server_date": today.isoformat(),
            }
        if local_day not in {today, today - timedelta(days=1)}:
            return {
                "ok": False,
                "message": "Rosetta focus can sync only today or yesterday from this computer.",
                "server_date": today.isoformat(),
            }
        try:
            focus = DAILY_OPERATIONS.record_rosetta_focus(
                body.get("focused_seconds", 0),
                target_date=local_day,
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        return {
            "ok": True,
            "message": (
                "Rosetta Stone Spanish daily focus is complete."
                if focus.get("daily_complete")
                else "Rosetta Stone focused time updated."
            ),
            "target_date": local_day.isoformat(),
            "focus": focus,
        }

    @staticmethod
    def _obsidian_note_snapshot(obsidian_path):
        """Capture a prior note only when it resolves inside the configured vault."""
        vault = os.environ.get("CODEX_OBSIDIAN_VAULT", "").strip()
        if not vault or not str(obsidian_path or "").strip():
            return None
        try:
            vault_path = Path(vault).expanduser().resolve()
            note_path = Path(obsidian_path).expanduser().resolve()
            if note_path != vault_path and vault_path not in note_path.parents:
                return None
            if not note_path.is_file():
                return None
            return note_path, note_path.read_bytes()
        except (OSError, ValueError):
            return None

    @staticmethod
    def _restore_obsidian_note_snapshot(snapshot):
        if not snapshot:
            return
        note_path, previous_content = snapshot
        try:
            current_content = note_path.read_bytes()
        except FileNotFoundError:
            current_content = None
        if current_content != previous_content:
            note_path.write_bytes(previous_content)

    @serialized_spanish_conversation_operation
    def save_spanish_conversation(self, body):
        session_id = str(body.get("session_id", "")).strip()
        if not session_id:
            latest = DAILY_OPERATIONS.latest_session("rosetta_stone", date.today().isoformat())
            if latest and latest.get("status") != "completed":
                latest = None
            if not latest:
                recent = DAILY_OPERATIONS.latest_session("rosetta_stone")
                yesterday = (date.today() - timedelta(days=1)).isoformat()
                latest = (
                    recent
                    if (
                        recent
                        and recent["local_date"] == yesterday
                        and recent.get("status") == "completed"
                    )
                    else None
                )
            if not latest:
                return {
                    "ok": False,
                    "message": "Finish or log a Rosetta Stone session before saving its conversation.",
                    "dashboard": self.daily_payload(),
                }
            session_id = latest["session_id"]
        try:
            session = DAILY_OPERATIONS.get_session(session_id)
            if session["routine_key"] != "rosetta_stone":
                raise ValueError("Choose a Rosetta Stone session from today.")
            if session.get("status") != "completed":
                raise ValueError("Finish Rosetta before saving its Spanish conversation.")
            allowed_dates = {
                date.today().isoformat(),
                (date.today() - timedelta(days=1)).isoformat(),
            }
            if session["local_date"] not in allowed_dates:
                raise ValueError(
                    "Spanish conversations can be attached only to today's or yesterday's Rosetta session."
                )
            previous_summary = str(session.get("study_summary", ""))
            previous_obsidian_path = str(session.get("obsidian_path", ""))
            attached = DAILY_OPERATIONS.attach_spanish_conversation(
                session_id,
                str(body.get("transcript", "")),
            )
            if not attached.get("added"):
                saved_session = DAILY_OPERATIONS.get_session(session_id)
                public_session = self.spanish_session_status(saved_session)
                review_pending = bool(
                    public_session["details"]["spanish_conversation"]["review_pending"]
                )
                summary_committed = bool(
                    saved_session.get("study_summary") and not review_pending
                )
                export_ok = bool(
                    saved_session.get("obsidian_path") and not review_pending
                )
                return {
                    "ok": True,
                    "session": public_session,
                    "transcript_added": False,
                    "processing_skipped": True,
                    "summary_ok": summary_committed,
                    "summary_error": "",
                    "export_ok": export_ok,
                    "export_error": "",
                    "summary_committed": summary_committed,
                    "review_pending": review_pending,
                    "prior_review_preserved": bool(
                        saved_session.get("study_summary")
                        or saved_session.get("obsidian_path")
                    ),
                    "obsidian_path": str(saved_session.get("obsidian_path", "")),
                    "message": (
                        "That transcript was already stored. No new Gemma review or Obsidian "
                        "write was run; use Rebuild review from stored transcript when you want "
                        "to regenerate it."
                    ),
                    "dashboard": self.daily_payload(),
                }
            DAILY_OPERATIONS.set_spanish_review_pending(session_id, True)
        except (KeyError, ValueError, OSError, sqlite3.Error) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}

        summary_error = ""
        try:
            READING_NOTES.summarize_spanish_conversation(session_id)
        except (KeyError, ValueError, ReadingNoteError, OSError, sqlite3.Error) as exc:
            summary_error = str(exc)

        export = {}
        export_error = ""
        summary_committed = False
        prior_review_preserved = False
        if summary_error:
            export_error = (
                "Obsidian export was not attempted because the replacement Gemma review failed."
            )
            prior_review_preserved = bool(previous_summary or previous_obsidian_path)
            if prior_review_preserved:
                message = (
                    "The full Spanish transcript was stored on the Hub, but Gemma could not build the "
                    "replacement review. The previous review and Obsidian note were preserved; the "
                    "replacement remains pending."
                )
            else:
                message = (
                    "The full Spanish transcript was stored on the Hub, but Gemma could not build its "
                    "review. No Obsidian export was attempted; the review remains pending."
                )
        else:
            previous_note_snapshot = self._obsidian_note_snapshot(previous_obsidian_path)
            rollback_errors = []
            try:
                export = READING_NOTES.export_spanish_conversation(session_id)
                if not str(export.get("obsidian_path", "")).strip():
                    raise ReadingNoteError(
                        "The Spanish review was not written because Obsidian is not configured "
                        "on the Hub."
                    )
                summary_committed = True
            except (KeyError, ValueError, ReadingNoteError, OSError, sqlite3.Error) as exc:
                export_error = str(exc)
                try:
                    DAILY_OPERATIONS.set_study_summary(session_id, previous_summary)
                except Exception as rollback_exc:
                    rollback_errors.append(f"summary rollback failed: {rollback_exc}")
                try:
                    DAILY_OPERATIONS.set_obsidian_path(session_id, previous_obsidian_path)
                except Exception as rollback_exc:
                    rollback_errors.append(f"note-link rollback failed: {rollback_exc}")
                try:
                    self._restore_obsidian_note_snapshot(previous_note_snapshot)
                except OSError as rollback_exc:
                    rollback_errors.append(f"note-file rollback failed: {rollback_exc}")
                prior_review_preserved = (
                    bool(previous_summary or previous_obsidian_path) and not rollback_errors
                )
                if rollback_errors:
                    export_error = f"{export_error} {'; '.join(rollback_errors)}"

            if export_error:
                if prior_review_preserved:
                    message = (
                        "The full Spanish transcript was stored on the Hub and Gemma generated a new "
                        "review, but Obsidian export failed. The previous stored review and note link "
                        "were restored; the replacement remains pending."
                    )
                elif not rollback_errors:
                    message = (
                        "The full Spanish transcript was stored on the Hub and Gemma generated a new "
                        "review, but Obsidian export failed. The prior empty review state was restored; "
                        "the replacement remains pending."
                    )
                else:
                    message = (
                        "The full Spanish transcript was stored on the Hub and Gemma generated a new "
                        "review, but Obsidian export and safe rollback need attention."
                    )
            elif export.get("obsidian_path"):
                message = f"Spanish conversation saved to Obsidian: {export['obsidian_path']}."
            else:
                message = (
                    "The full Spanish transcript was saved. Configure Obsidian on the Hub computer "
                    "to export it."
                )
        if summary_error:
            message += f" Gemma review error: {summary_error}"
        if summary_committed:
            DAILY_OPERATIONS.set_spanish_review_pending(session_id, False)
        saved_session = DAILY_OPERATIONS.get_session(session_id)
        review_pending = bool(
            saved_session.get("details", {})
            .get("spanish_conversation", {})
            .get("review_pending")
        )
        return {
            "ok": True,
            "session": self.spanish_session_status(saved_session),
            "transcript_added": bool(attached.get("added")),
            "summary_ok": not bool(summary_error),
            "summary_error": summary_error,
            "export_ok": not bool(export_error),
            "export_error": export_error,
            "summary_committed": summary_committed,
            "review_pending": review_pending,
            "prior_review_preserved": prior_review_preserved,
            "obsidian_path": str(export.get("obsidian_path", "") or previous_obsidian_path),
            "message": message,
            "dashboard": self.daily_payload(),
        }

    @serialized_spanish_conversation_operation
    def rebuild_spanish_conversation(self, body):
        """Rebuild a Spanish review from the transcript already stored on the Hub."""
        session_id = str(body.get("session_id", "")).strip()
        explicit_session_id = bool(session_id)
        if not session_id:
            latest = DAILY_OPERATIONS.latest_session("rosetta_stone", date.today().isoformat())
            if latest and latest.get("status") != "completed":
                latest = None
            if not latest:
                recent = DAILY_OPERATIONS.latest_session("rosetta_stone")
                yesterday = (date.today() - timedelta(days=1)).isoformat()
                latest = (
                    recent
                    if (
                        recent
                        and recent["local_date"] == yesterday
                        and recent.get("status") == "completed"
                    )
                    else None
                )
            if not latest:
                return {
                    "ok": False,
                    "message": "Finish or log a Rosetta Stone session before rebuilding its Spanish note.",
                    "dashboard": self.daily_payload(),
                }
            session_id = latest["session_id"]

        try:
            session = DAILY_OPERATIONS.get_session(session_id)
            if session["routine_key"] != "rosetta_stone":
                raise ValueError("Choose a saved Rosetta Stone session.")
            if session.get("status") != "completed":
                raise ValueError("Finish Rosetta before rebuilding its Spanish note.")
            allowed_dates = {
                date.today().isoformat(),
                (date.today() - timedelta(days=1)).isoformat(),
            }
            if not explicit_session_id and session["local_date"] not in allowed_dates:
                raise ValueError(
                    "Spanish notes can be rebuilt only for today's or yesterday's Rosetta session."
                )
            if not str(session.get("study_notes", "")).strip():
                raise ValueError(
                    "No saved Spanish transcript was found for this Rosetta session. "
                    "Paste or load it once before rebuilding the note."
                )
            previous_summary = str(session.get("study_summary", ""))
            previous_obsidian_path = str(session.get("obsidian_path", ""))
            DAILY_OPERATIONS.set_spanish_review_pending(session_id, True)
        except (KeyError, ValueError, OSError, sqlite3.Error) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}

        try:
            READING_NOTES.summarize_spanish_conversation(session_id)
        except (KeyError, ValueError, ReadingNoteError, OSError, sqlite3.Error) as exc:
            summary_error = str(exc)
            prior_review_preserved = bool(previous_summary or previous_obsidian_path)
            if prior_review_preserved:
                message = (
                    "Gemma could not rebuild the saved Spanish review. The stored transcript and "
                    "previous review were preserved; the replacement remains pending: "
                    f"{summary_error}"
                )
            else:
                message = (
                    "Gemma could not build the saved Spanish review. The stored transcript was "
                    f"preserved and no Obsidian export was attempted: {summary_error}"
                )
            return {
                "ok": False,
                "session": self.spanish_session_status(
                    DAILY_OPERATIONS.get_session(session_id)
                ),
                "summary_ok": False,
                "summary_error": summary_error,
                "export_ok": False,
                "export_error": "Obsidian export was not attempted because the new Gemma review failed.",
                "summary_committed": False,
                "review_pending": True,
                "prior_review_preserved": prior_review_preserved,
                "obsidian_path": previous_obsidian_path,
                "message": message,
                "dashboard": self.daily_payload(),
            }

        export = {}
        export_error = ""
        prior_review_preserved = False
        previous_note_snapshot = self._obsidian_note_snapshot(previous_obsidian_path)
        rollback_errors = []
        try:
            export = READING_NOTES.export_spanish_conversation(session_id)
            if not str(export.get("obsidian_path", "")).strip():
                raise ReadingNoteError(
                    "The Spanish review was not written because Obsidian is not configured on "
                    "the Hub."
                )
        except (KeyError, ValueError, ReadingNoteError, OSError, sqlite3.Error) as exc:
            export_error = str(exc)
            try:
                DAILY_OPERATIONS.set_study_summary(session_id, previous_summary)
            except Exception as rollback_exc:
                rollback_errors.append(f"summary rollback failed: {rollback_exc}")
            try:
                DAILY_OPERATIONS.set_obsidian_path(session_id, previous_obsidian_path)
            except Exception as rollback_exc:
                rollback_errors.append(f"note-link rollback failed: {rollback_exc}")
            try:
                self._restore_obsidian_note_snapshot(previous_note_snapshot)
            except OSError as rollback_exc:
                rollback_errors.append(f"note-file rollback failed: {rollback_exc}")
            prior_review_preserved = (
                bool(previous_summary or previous_obsidian_path) and not rollback_errors
            )
            if rollback_errors:
                export_error = f"{export_error} {'; '.join(rollback_errors)}"

        if export_error:
            if prior_review_preserved:
                message = (
                    "Gemma generated a replacement review from the saved transcript, but Obsidian "
                    "export failed. The previous stored review and note link were restored; the "
                    f"replacement remains pending: {export_error}"
                )
            elif not rollback_errors:
                message = (
                    "Gemma generated a replacement review from the saved transcript, but Obsidian "
                    "export failed. The prior empty review state was restored; the replacement "
                    f"remains pending: {export_error}"
                )
            else:
                message = (
                    "Gemma generated a replacement review from the saved transcript, but Obsidian "
                    f"export and safe rollback need attention: {export_error}"
                )
        elif export.get("obsidian_path"):
            message = f"Spanish note rebuilt in Obsidian: {export['obsidian_path']}."
        else:
            message = (
                "Gemma rebuilt the review from the saved transcript. Configure Obsidian on the "
                "Hub computer to write the note into the vault."
            )
        if not export_error:
            DAILY_OPERATIONS.set_spanish_review_pending(session_id, False)
        saved_session = DAILY_OPERATIONS.get_session(session_id)
        review_pending = bool(
            saved_session.get("details", {})
            .get("spanish_conversation", {})
            .get("review_pending")
        )
        return {
            "ok": not bool(export_error),
            "session": self.spanish_session_status(saved_session),
            "summary_ok": True,
            "summary_error": "",
            "export_ok": not bool(export_error),
            "export_error": export_error,
            "summary_committed": not bool(export_error),
            "review_pending": review_pending,
            "prior_review_preserved": prior_review_preserved,
            "obsidian_path": str(export.get("obsidian_path", "") or previous_obsidian_path),
            "message": message,
            "dashboard": self.daily_payload(),
        }

    def complete_spanish_voice(self, body):
        session_id = str(body.get("session_id", "")).strip()
        if not session_id:
            latest = DAILY_OPERATIONS.latest_session("rosetta_stone", date.today().isoformat())
            if latest and latest.get("status") != "completed":
                latest = None
            if not latest:
                recent = DAILY_OPERATIONS.latest_session("rosetta_stone")
                yesterday = (date.today() - timedelta(days=1)).isoformat()
                latest = (
                    recent
                    if (
                        recent
                        and recent["local_date"] == yesterday
                        and recent.get("status") == "completed"
                    )
                    else None
                )
            if not latest:
                return {
                    "ok": False,
                    "message": "Finish or log a Rosetta Stone session before completing Spanish Voice.",
                    "dashboard": self.daily_payload(),
                }
            session_id = latest["session_id"]

        try:
            session = DAILY_OPERATIONS.get_session(session_id)
            if session["routine_key"] != "rosetta_stone":
                raise ValueError("Choose a Rosetta Stone session from today or yesterday.")
            if session.get("status") != "completed":
                raise ValueError("Finish Rosetta before marking Spanish Voice complete.")
            allowed_dates = {
                date.today().isoformat(),
                (date.today() - timedelta(days=1)).isoformat(),
            }
            if session["local_date"] not in allowed_dates:
                raise ValueError(
                    "Spanish Voice can be completed only for today's or yesterday's Rosetta session."
                )
            completed = DAILY_OPERATIONS.mark_spanish_voice_complete(session_id)
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}

        return {
            "ok": True,
            "session": self.spanish_session_status(completed),
            "message": "Spanish Voice marked complete.",
            "dashboard": self.daily_payload(),
        }

    def import_khan_daily_activity(self, body):
        try:
            result = DAILY_OPERATIONS.import_khan_activity_text(
                str(body.get("stats_text", "")),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}
        imported = int(result.get("imported_count", 0))
        skipped = int(result.get("skipped_count", 0))
        parts = []
        if imported:
            parts.append(f"Imported {imported} Khan day{'s' if imported != 1 else ''}.")
        if skipped:
            parts.append(f"Skipped {skipped} already logged day{'s' if skipped != 1 else ''}.")
        message = " ".join(parts) or "No new Khan days were imported."
        return {"ok": True, **result, "message": message, "dashboard": self.daily_payload()}

    def add_reading_note(self, body):
        try:
            note = DAILY_OPERATIONS.add_text_note(
                str(body.get("session_id", "")),
                str(body.get("text", "")),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, "note": note, "dashboard": self.daily_payload()}

    def add_reading_audio(self, body):
        try:
            result = READING_NOTES.save_audio(
                str(body.get("session_id", "")),
                body.get("audio", ""),
                body.get("duration_seconds", 0),
            )
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result, "dashboard": self.daily_payload()}

    def transcribe_reading_audio(self, body):
        try:
            result = READING_NOTES.transcribe_session(str(body.get("session_id", "")))
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result, "dashboard": self.daily_payload()}

    def transcribe_reading_note(self, body):
        try:
            note = READING_NOTES.transcribe(str(body.get("note_id", "")))
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}
        return {
            "ok": True,
            "note": note,
            "message": "Voice note transcribed locally.",
            "dashboard": self.daily_payload(),
        }

    def summarize_reading_session(self, body):
        session_id = str(body.get("session_id", ""))
        try:
            result = READING_NOTES.summarize(
                session_id,
                self.reading_note_context(session_id),
            )
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result, "dashboard": self.daily_payload()}

    def export_reading_session(self, body):
        session_id = str(body.get("session_id", ""))
        try:
            result = READING_NOTES.export(
                session_id,
                self.reading_note_context(session_id),
            )
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result}

    def reading_note_context(self, session_id):
        session = DAILY_OPERATIONS.get_session(session_id)
        details = session.get("details", {})
        page = self.reading_page_from_details(details)
        start_page = self.reading_page_from_details(details, ("start_position",))
        context = {}
        if start_page:
            context["reading_start_page"] = start_page
        if page:
            context["reading_end_page"] = page
        item_id = str(details.get("reading_item_id", "")).strip()
        if not item_id or not page:
            return context
        item = READING_LIBRARY.get_item(item_id)
        if not item or item.get("type_bucket") != "pdf" or item.get("scan_status") != "ready":
            return context
        try:
            info = READING_PDF_RENDERER.info(item.get("path", ""))
        except Exception:
            return context
        section = READING_PDF_RENDERER.section_at_page(info.get("outline", []), page)
        if section:
            context.update(
                {
                    "reading_section_title": section.get("title", ""),
                    "reading_section_order": section.get("order", 0),
                    "reading_section_level": section.get("level", 1),
                    "reading_section_page": section.get("page", 0),
                }
            )
        extract_text_range = getattr(READING_PDF_RENDERER, "extract_text_range", None)
        if callable(extract_text_range):
            try:
                excerpt = extract_text_range(
                    item.get("path", ""),
                    start_page or page,
                    page,
                )
            except Exception:
                excerpt = {}
            excerpt_text = str(excerpt.get("text", "")).strip()
            if excerpt_text:
                context["reading_source_excerpt"] = excerpt_text
                context["reading_source_pages"] = excerpt.get("included_pages", [])
                context["reading_source_truncated"] = bool(excerpt.get("truncated"))
        return context

    @staticmethod
    def reading_page_from_details(details, keys=("end_position", "current_position")):
        for key in keys:
            match = re.search(r"\bpage\s*(\d+)\b", str(details.get(key, "")), flags=re.IGNORECASE)
            if match:
                return max(1, int(match.group(1)))
        return 0

    def export_daily_routine(self, body):
        try:
            result = READING_NOTES.export_routine(str(body.get("session_id", "")))
        except (KeyError, ValueError, ReadingNoteError) as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result, "dashboard": self.daily_payload()}

    def start_reading_library_item(self, body):
        item_id = str(body.get("item_id", "")).strip()
        item = READING_LIBRARY.get_item(item_id)
        if not item:
            return {"ok": False, "message": "Unknown reading library item."}
        if item.get("scan_status") == "missing":
            return {"ok": False, "message": "That library item is currently missing from disk."}
        active = DAILY_OPERATIONS.latest_session("kindle", date.today().isoformat())
        switched_from_title = ""
        if active and active.get("status") == "active":
            active_item_id = str(active.get("details", {}).get("reading_item_id", "")).strip()
            if active_item_id != item_id:
                switched_from_title = str(
                    active.get("details", {}).get("book_title") or "previous Reading session"
                ).strip()
                DAILY_OPERATIONS.cancel_session(active["session_id"])
            else:
                return {
                    "ok": True,
                    "message": "Reading session is already active.",
                    "item": item,
                    "session": active,
                    "notes_attached": True,
                    "dashboard": self.daily_payload(),
                }

        position = item.get("position") or {}
        start_position = str(
            body.get("start_position")
            or position.get("locator_value")
            or position.get("section_label")
            or ""
        ).strip()
        item = READING_LIBRARY.mark_opened(item_id)
        details = {
            "book_title": item.get("display_title") or item.get("file_name") or "Current book",
            "current_position": start_position,
            "start_position": start_position,
            "reading_item_id": item["item_id"],
            "reading_file_name": item.get("file_name", ""),
            "reading_type": item.get("type_bucket", ""),
            "reading_author": item.get("author", ""),
            "reading_path": item.get("path", ""),
        }
        try:
            session = DAILY_OPERATIONS.start_session("kindle", details)
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc), "dashboard": self.daily_payload()}
        return {
            "ok": True,
            "message": (
                f"Reading session switched from {switched_from_title}."
                if switched_from_title else "Reading session started."
            ),
            "item": item,
            "session": session,
            "notes_attached": True,
            "dashboard": self.daily_payload(),
        }

    def save_reading_library_position(self, body):
        try:
            item = READING_LIBRARY.save_position(
                str(body.get("item_id", "")),
                locator_type=str(body.get("locator_type", "manual")),
                locator_value=str(body.get("locator_value", "")),
                percent=body.get("percent", 0),
                section_label=str(body.get("section_label", "")),
                note=str(body.get("note", "")),
            )
        except (KeyError, ValueError) as exc:
            return {"ok": False, "message": str(exc)}
        active_session = self.update_active_reading_session_position(item)
        return {
            "ok": True,
            "message": "Reading position saved.",
            "item": item,
            "library": READING_LIBRARY.library_payload(),
            "session": active_session,
            "dashboard": self.daily_payload(),
        }

    def update_active_reading_session_position(self, item):
        position = item.get("position") or {}
        locator = str(position.get("locator_value", "")).strip()
        if not locator:
            return None
        active = DAILY_OPERATIONS.latest_session("kindle", date.today().isoformat())
        if not active or active.get("status") != "active":
            return None
        details = active.get("details") or {}
        if str(details.get("reading_item_id", "")).strip() != str(item.get("item_id", "")).strip():
            return None
        update = {"current_position": locator}
        next_step = str(position.get("section_label", "")).strip()
        if next_step:
            update["next_step"] = next_step
        try:
            return DAILY_OPERATIONS.update_session_details(
                "kindle",
                active["session_id"],
                update,
            )
        except (KeyError, ValueError):
            return None

    def update_reading_library_position_from_session(self, session):
        details = session.get("details", {})
        item_id = str(details.get("reading_item_id", "")).strip()
        if not item_id:
            return {}
        start_position = str(details.get("start_position", "")).strip()
        end_position = str(details.get("current_position", "")).strip()
        next_step = str(details.get("next_step", "")).strip()
        completed_range = end_position
        if start_position and end_position and start_position != end_position:
            completed_range = f"{start_position} to {end_position}"
        locator_type = "page" if re.fullmatch(r"(?i)page\s+\d+", end_position) else "manual"
        return READING_LIBRARY.save_position(
            item_id,
            locator_type=locator_type,
            locator_value=end_position or next_step or start_position,
            section_label=next_step,
            note=session.get("note", ""),
            last_completed_range=completed_range,
            last_session_id=session.get("session_id", ""),
        )

    def afoqt_official_samples_payload(self):
        """Return an explicit unavailable payload for omitted source-locked samples."""
        active_sections = {
            section["slug"]: section
            for section in AFOQT_OFFICIAL_BANK.public_sections()
            if section["slug"] not in {"verbal_analogies", "word_knowledge"}
        }
        questions = [
            question
            for question in AFOQT_OFFICIAL_BANK.public_questions()
            if question["section"] in active_sections
        ]
        progress = ACTIVITY_STORE.item_progress("afoqt", "official_legacy")
        diagnostics = self.afoqt_official_samples_diagnostics()
        sections = []
        for section in active_sections.values():
            section_stats = diagnostics["by_section"].get(
                section["slug"],
                {"answered": 0, "correct": 0, "wrong": 0, "accuracy": 0},
            )
            sections.append({**section, **section_stats})
        sections.sort(key=lambda item: (item["legacy_only"], item["group"], item["label"]))
        return {
            "ok": True,
            "sections": sections,
            "questions": questions,
            "progress": progress,
            "diagnostics": diagnostics,
            "summary": AFOQT_OFFICIAL_BANK.summary(),
            "available": False,
            "unavailable_reason": (
                "Source-locked sample material is not included in the public review snapshot."
            ),
            "practice_notice": (
                "Source-locked sample material is not included in the public review snapshot."
            ),
        }

    def afoqt_official_samples_diagnostics(self):
        with ACTIVITY_STORE.connect() as connection:
            rows = connection.execute(
                """
                SELECT question_type, correct, response_seconds, details_json
                FROM activity_events
                WHERE module = 'afoqt' AND section = 'official_legacy'
                ORDER BY id
                """
            ).fetchall()
        sections = {}
        total_seconds = 0.0
        for row in rows:
            section = str(row["question_type"] or "unknown")
            stats = sections.setdefault(
                section,
                {"answered": 0, "correct": 0, "wrong": 0, "response_seconds": 0.0},
            )
            stats["answered"] += 1
            if row["correct"]:
                stats["correct"] += 1
            else:
                stats["wrong"] += 1
            seconds = max(0.0, float(row["response_seconds"] or 0))
            stats["response_seconds"] += seconds
            total_seconds += seconds
        by_section = {}
        for section, stats in sections.items():
            answered = stats["answered"]
            by_section[section] = {
                "answered": answered,
                "correct": stats["correct"],
                "wrong": stats["wrong"],
                "accuracy": round(stats["correct"] / answered * 100) if answered else 0,
                "average_response_seconds": round(stats["response_seconds"] / answered, 1) if answered else 0,
            }
        answered = len(rows)
        correct = sum(stats["correct"] for stats in sections.values())
        return {
            "answered": answered,
            "correct": correct,
            "wrong": answered - correct,
            "accuracy": round(correct / answered * 100) if answered else 0,
            "average_response_seconds": round(total_seconds / answered, 1) if answered else 0,
            "by_section": by_section,
        }

    def answer_afoqt_analogy(self, body):
        question_id = str(body.get("question_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        if selected_choice not in "ABCDE":
            return {"ok": False, "message": "Choose one answer from A through E."}
        try:
            question = AFOQT_ANALOGIES_BANK.get(question_id)
        except KeyError:
            return {"ok": False, "message": "Unknown Verbal Analogies question."}
        mode = str(body.get("mode", "study")).strip().lower()
        if mode not in {"study", "targeted", "timed", "official"}:
            mode = "study"
        correct = AFOQT_ANALOGIES_BANK.check(question_id, selected_choice)
        feedback = AFOQT_ANALOGIES_BANK.feedback(question, selected_choice)
        ACTIVITY_STORE.record_event(
            module="afoqt",
            section="verbal_analogies",
            mode=mode,
            question_type=question["relationship"],
            item_key=question_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "prompt_pair": question["prompt"],
                "selected_choice": selected_choice,
                "selected_answer": question["choices"][selected_choice],
                "correct_choice": feedback["correct_choice"],
                "correct_answer": feedback["correct_answer"],
                "relation_type": feedback["relation_type"],
                "relation_template": feedback["relation_template"],
                "selected_relation_type": feedback["selected_relation_type"],
                "selected_relation_template": feedback["selected_relation_template"],
                "confusion_type": feedback["confusion_type"],
                "diagnosis": feedback["diagnosis"],
                "source_type": question.get("source_type", "original_curated"),
                "source_page": question.get("source_page", 0),
            },
        )
        vocab_credit = SESSION.record_vocab_credit_from_analogy(
            question,
            selected_choice,
            correct,
        )
        return {
            "ok": True,
            "correct": correct,
            "selected_choice": selected_choice,
            **feedback,
            "progress": ACTIVITY_STORE.item_progress("afoqt", "verbal_analogies"),
            "diagnostics": ACTIVITY_STORE.afoqt_analogy_diagnostics(),
            "vocab_credit": vocab_credit,
        }

    def answer_afoqt_relationship(self, body):
        question_id = str(body.get("question_id", ""))
        selected_relationship = str(body.get("relationship", "")).strip().lower()
        drill_mode = str(body.get("drill_mode", "relationship_recognition")).strip().lower()
        if drill_mode not in {"relationship_recognition", "synonym_antonym"}:
            return {"ok": False, "message": "Unknown relationship drill mode."}
        try:
            question = AFOQT_ANALOGIES_BANK.get(question_id)
            feedback = AFOQT_ANALOGIES_BANK.relationship_feedback(question, selected_relationship)
        except KeyError:
            return {"ok": False, "message": "Unknown Verbal Analogies question."}
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        if drill_mode == "synonym_antonym":
            if question["relation_type"] not in {"synonym", "antonym"}:
                return {"ok": False, "message": "That item is not a synonym/antonym contrast."}
            if selected_relationship not in {"synonym", "antonym"}:
                return {"ok": False, "message": "Choose same meaning or opposite meaning."}
        correct = feedback["correct"]
        ACTIVITY_STORE.record_event(
            module="afoqt",
            section=drill_mode,
            mode="focused",
            question_type=question["relation_type"],
            item_key=question_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "source_words": feedback["source_words"],
                "selected_relation_type": feedback["selected_relation_type"],
                "correct_relation_type": feedback["relation_type"],
                "recognition_category": feedback["recognition_category"],
                "confusion_type": feedback["confusion_type"],
                "diagnosis": feedback["diagnosis"],
                "parent_question_id": question_id,
                "drill_mode": drill_mode,
            },
        )
        vocab_credit = SESSION.record_relation_exposure(question, drill_mode)
        return {
            "ok": True,
            **feedback,
            "relationship_diagnostics": ACTIVITY_STORE.afoqt_relationship_diagnostics(),
            "vocab_credit": vocab_credit,
        }

    def add_afoqt_vocab(self, body):
        question_id = str(body.get("question_id", ""))
        word = str(body.get("word", "")).strip().lower()
        try:
            entry = AFOQT_ANALOGIES_BANK.vocab_term(question_id, word)
        except KeyError:
            return {"ok": False, "message": "That term is not available from this analogy."}
        return SESSION.add_custom_vocab(entry)

    def answer_afoqt_word_knowledge(self, body):
        question_id = str(body.get("question_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        if selected_choice not in "ABCDE":
            return {"ok": False, "message": "Choose one answer from A through E."}
        official = False
        try:
            question = AFOQT_WORD_KNOWLEDGE_BANK.get(question_id)
        except KeyError:
            try:
                source_question = AFOQT_OFFICIAL_BANK.get(question_id)
            except KeyError:
                return {"ok": False, "message": "Unknown Word Knowledge question."}
            if source_question["section"] != "word_knowledge":
                return {"ok": False, "message": "Unknown Word Knowledge question."}
            entry = SESSION.vocab.get(source_question.get("word", ""))
            if not entry:
                return {"ok": False, "message": "That official word is missing from Word Game."}
            question = {
                **source_question,
                "definition": entry.definition,
                "part_of_speech": entry.part_of_speech,
                "synonyms": list(entry.synonyms),
                "antonyms": list(entry.antonyms),
                "example_sentence": entry.example_sentence,
                "difficulty": entry.difficulty,
                "source_type": "official_legacy",
            }
            official = True
        mode = str(body.get("mode", "study")).strip().lower()
        if mode not in {"study", "targeted", "unseen", "timed", "official"}:
            mode = "study"
        correct = (
            AFOQT_OFFICIAL_BANK.check(question_id, selected_choice)
            if official
            else AFOQT_WORD_KNOWLEDGE_BANK.check(question_id, selected_choice)
        )
        feedback = AFOQT_WORD_KNOWLEDGE_BANK.feedback(question, selected_choice)
        ACTIVITY_STORE.record_event(
            module="afoqt",
            section="word_knowledge",
            mode=mode,
            question_type="definition",
            item_key=question["word"],
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "word": question["word"],
                "difficulty": question["difficulty"],
                "selected_choice": selected_choice,
                "selected_answer": question["choices"][selected_choice],
                "correct_choice": question["correct_choice"],
                "correct_answer": question["definition"],
                "source_type": question.get("source_type", "word_game_deck"),
                "source_page": question.get("source_page", 0),
            },
        )
        vocab_credit = SESSION.record_word_knowledge_rep(question, correct)
        return {
            "ok": True,
            "correct": correct,
            **feedback,
            "progress": ACTIVITY_STORE.item_progress("afoqt", "word_knowledge"),
            "diagnostics": ACTIVITY_STORE.afoqt_word_knowledge_diagnostics(),
            "status": SESSION.word_knowledge_status(),
            "vocab_credit": vocab_credit,
        }

    def answer_afoqt_reading(self, body):
        question_id = str(body.get("question_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        if selected_choice not in "ABCDE":
            return {"ok": False, "message": "Choose one answer from A through E."}
        try:
            question = AFOQT_READING_BANK.get(question_id)
        except KeyError:
            return {"ok": False, "message": "Unknown Reading Comprehension question."}
        mode = str(body.get("mode", "study")).strip().lower()
        if mode not in {"study", "targeted", "timed"}:
            mode = "study"
        correct = AFOQT_READING_BANK.check(question_id, selected_choice)
        feedback = AFOQT_READING_BANK.feedback(question, selected_choice)
        ACTIVITY_STORE.record_event(
            module="afoqt",
            section="reading_comprehension",
            mode=mode,
            question_type=question["question_type"],
            item_key=question_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "question_type": question["question_type"],
                "passage_id": question["passage_id"],
                "passage_title": question["passage_title"],
                "difficulty": question["difficulty"],
                "selected_choice": selected_choice,
                "selected_answer": question["choices"][selected_choice],
                "correct_choice": question["correct_choice"],
                "correct_answer": question["choices"][question["correct_choice"]],
                "vocab_word": question.get("vocab_word", ""),
            },
        )
        vocab_credit = SESSION.record_reading_vocab_credit(question, correct)
        return {
            "ok": True,
            **feedback,
            "progress": ACTIVITY_STORE.item_progress("afoqt", "reading_comprehension"),
            "diagnostics": ACTIVITY_STORE.afoqt_reading_diagnostics(),
            "vocab_credit": vocab_credit,
        }

    def answer_afoqt_official_sample(self, body):
        question_id = str(body.get("question_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        if selected_choice not in "ABCDE":
            return {"ok": False, "message": "Choose one answer from A through E."}
        try:
            question = AFOQT_OFFICIAL_BANK.get(question_id)
        except KeyError:
            return {
                "ok": False,
                "available": False,
                "message": "Source-locked sample material is unavailable in this public snapshot.",
            }
        if question["section"] in {"verbal_analogies", "word_knowledge"}:
            return {
                "ok": False,
                "message": "That official verbal sample belongs in its dedicated AFOQT module.",
            }
        if selected_choice not in question["choices"]:
            return {"ok": False, "message": "That answer choice is not available for this question."}
        correct = AFOQT_OFFICIAL_BANK.check(question_id, selected_choice)
        feedback = AFOQT_OFFICIAL_BANK.feedback(question, selected_choice)
        mode = str(body.get("mode", "section")).strip().lower() or "section"
        ACTIVITY_STORE.record_event(
            module="afoqt",
            section="official_legacy",
            mode=mode,
            question_type=question["section"],
            item_key=question_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "legacy_section": question["section"],
                "section_label": question["section_label"],
                "selected_choice": selected_choice,
                "selected_answer": question["choices"][selected_choice],
                "correct_choice": feedback["correct_choice"],
                "correct_answer": feedback["correct_answer"],
                "source_type": "official_legacy",
                "source_page": question.get("source_page", 0),
                "visual": bool(question.get("image")),
            },
        )
        return {
            "ok": True,
            "correct": correct,
            **feedback,
            "image": question.get("image", ""),
            "image_alt": question.get("image_alt", ""),
            "progress": ACTIVITY_STORE.item_progress("afoqt", "official_legacy"),
            "diagnostics": self.afoqt_official_samples_diagnostics(),
            "vocab_credit": [],
        }

    def math_review_payload(self):
        topics = self.math_topic_configs()
        counts = ACTIVITY_STORE.module_counts(topic["module"] for topic in topics)
        topic_payloads = []
        review_items = []
        recent_answers = []
        for topic in topics:
            progress = (
                self.transformation_progress()
                if topic["key"] == "transformations"
                else ACTIVITY_STORE.item_progress(topic["module"], topic["section"])
            )
            activity = counts.get(topic["module"], {})
            answered = int(activity.get("answered", 0))
            correct = int(activity.get("correct", 0))
            wrong = int(activity.get("wrong", 0))
            current_correct = sum(1 for item in progress.values() if item.get("last_correct"))
            due_review = sum(
                1
                for item in progress.values()
                if item.get("attempts", 0) and not item.get("last_correct")
            )
            active_seconds = float(activity.get("active_seconds", 0.0))
            topic_payloads.append(
                {
                    "key": topic["key"],
                    "title": topic["title"],
                    "route": topic["route"],
                    "available": bool(topic["available"]),
                    "total_problems": topic["total_problems"],
                    "attempted_items": len(progress),
                    "current_correct": current_correct,
                    "due_review": due_review,
                    "answered": answered,
                    "correct": correct,
                    "wrong": wrong,
                    "accuracy": round(correct / answered * 100) if answered else 0,
                    "active_minutes": round(active_seconds / 60, 1),
                }
            )
            for event in ACTIVITY_STORE.latest_item_events(
                topic["module"],
                topic["section"],
                wrong_only=True,
                limit=8,
            ):
                review_items.append(self.math_review_item(topic, event))
            for event in ACTIVITY_STORE.recent_events(
                topic["module"],
                topic["section"],
                limit=6,
            ):
                recent_answers.append(self.math_review_item(topic, event))

        review_items.sort(key=lambda item: item["event_id"], reverse=True)
        recent_answers.sort(key=lambda item: item["event_id"], reverse=True)
        return {
            "ok": True,
            "topics": topic_payloads,
            "review_items": review_items[:18],
            "recent_answers": recent_answers[:18],
        }

    @staticmethod
    def math_topic_configs():
        return [
            {
                "key": "logs",
                "module": "logs",
                "section": "logarithms",
                "title": "Logarithms",
                "route": "/logs",
                "bank": LOG_BANK,
                "available": True,
                "total_problems": len(LOG_BANK.problems),
            },
            {
                "key": "factorization",
                "module": "factorization",
                "section": "polynomial_factorization",
                "title": "Polynomial Factorization",
                "route": "/factorization",
                "bank": FACTORIZATION_BANK,
                "available": FACTORIZATION_BANK is not None,
                "total_problems": len(FACTORIZATION_BANK.problems) if FACTORIZATION_BANK else 0,
            },
            {
                "key": "transformations",
                "module": "transformations",
                "section": "function_transformations",
                "title": "Function Transformations",
                "route": "/transformations",
                "bank": TRANSFORMATION_BANK,
                "available": True,
                "total_problems": len(TRANSFORMATION_BANK.problems),
            },
        ]

    def math_review_item(self, topic, event):
        problem = self.get_math_problem(topic["bank"], event["item_key"])
        details = event.get("details", {})
        prompt = (
            details.get("prompt")
            or problem.get("prompt")
            or problem.get("expression")
            or event["item_key"]
        )
        correct_answer = (
            details.get("correct_answer")
            or problem.get("correct_answer")
            or problem.get("answer")
            or ""
        )
        student_answer = (
            details.get("student_answer")
            or details.get("selected_answer")
            or details.get("selected_choice")
            or ""
        )
        skill = (
            details.get("skill")
            or problem.get("skill")
            or problem.get("action")
            or event["question_type"]
        )
        return {
            "event_id": event["id"],
            "topic_key": topic["key"],
            "topic_title": topic["title"],
            "route": topic["route"],
            "problem_id": event["item_key"],
            "occurred_at": event["occurred_at"],
            "mode": event["mode"],
            "skill": skill,
            "level": problem.get("level", event["mode"]),
            "prompt": prompt,
            "student_answer": str(student_answer),
            "correct_answer": str(correct_answer),
            "correct": bool(event["correct"]),
            "revealed": bool(details.get("revealed")),
            "response_seconds": event["response_seconds"],
            "steps": list(problem.get("steps", []))[:3],
        }

    @staticmethod
    def get_math_problem(bank, problem_id):
        if not bank:
            return {}
        try:
            return bank.get(problem_id)
        except KeyError:
            return {}

    def answer_log_problem(self, body, reveal=False):
        problem_id = str(body.get("problem_id", ""))
        try:
            problem = LOG_BANK.get(problem_id)
        except KeyError:
            return {"ok": False, "message": "Unknown logarithm problem."}
        student_answer = str(body.get("answer", "")).strip()
        correct = False if reveal else LOG_BANK.check(problem_id, student_answer)
        ACTIVITY_STORE.record_event(
            module="logs",
            section="logarithms",
            mode=problem["level"].lower().replace(" ", "_"),
            question_type=problem["action"].lower(),
            item_key=problem_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "student_answer": student_answer[:500],
                "correct_answer": problem["answer"],
                "revealed": bool(reveal),
                "expression": problem["expression"],
                "action": problem["action"],
                "level": problem["level"],
            },
        )
        return {
            "ok": True,
            "correct": correct,
            "revealed": bool(reveal),
            **LOG_BANK.feedback(problem),
            "progress": ACTIVITY_STORE.item_progress("logs"),
        }

    def recognize_log_work(self, body):
        problem_id = str(body.get("problem_id", ""))
        try:
            problem = LOG_BANK.get(problem_id)
            result = HANDWRITING_OCR.recognize(body.get("image", ""), problem)
        except KeyError:
            return {"ok": False, "message": "Unknown logarithm problem."}
        except HandwritingOcrError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result}

    def answer_factorization_problem(self, body, reveal=False):
        if not FACTORIZATION_BANK:
            return {"ok": False, "message": self.factorization_setup_message()}
        problem_id = str(body.get("problem_id", ""))
        try:
            problem = FACTORIZATION_BANK.get(problem_id)
        except KeyError:
            return {"ok": False, "message": "Unknown factorization problem."}
        student_answer = str(body.get("answer", "")).strip()
        correct = False if reveal else FACTORIZATION_BANK.check(problem_id, student_answer)
        ACTIVITY_STORE.record_event(
            module="factorization",
            section="polynomial_factorization",
            mode=problem["level"],
            question_type="factor_completely",
            item_key=problem_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "student_answer": student_answer[:500],
                "correct_answer": problem["answer"],
                "revealed": bool(reveal),
                "expression": problem["expression"],
                "action": problem["action"],
                "level": problem["level"],
            },
        )
        return {
            "ok": True,
            "correct": correct,
            "revealed": bool(reveal),
            **FACTORIZATION_BANK.feedback(problem),
            "progress": ACTIVITY_STORE.item_progress("factorization"),
        }

    def recognize_factorization_work(self, body):
        if not FACTORIZATION_BANK:
            return {"ok": False, "message": self.factorization_setup_message()}
        problem_id = str(body.get("problem_id", ""))
        try:
            problem = FACTORIZATION_BANK.get(problem_id)
            result = HANDWRITING_OCR.recognize(body.get("image", ""), problem)
        except KeyError:
            return {"ok": False, "message": "Unknown factorization problem."}
        except HandwritingOcrError as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **result}

    def answer_transformation_problem(self, body, reveal=False):
        problem_id = str(body.get("problem_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        try:
            problem = TRANSFORMATION_BANK.get(problem_id)
        except KeyError as exc:
            return {"ok": False, "message": str(exc)}
        if not reveal and selected_choice not in "ABCD":
            return {"ok": False, "message": "Choose one answer from A through D."}
        correct = False if reveal else TRANSFORMATION_BANK.check(problem_id, selected_choice)
        ACTIVITY_STORE.record_event(
            module="transformations",
            section="function_transformations",
            mode=problem["level"],
            question_type=problem["skill"],
            item_key=problem_id,
            correct=correct,
            response_seconds=body.get("response_seconds", 0),
            source="web",
            session_id=SESSION.activity_session_id,
            details={
                "selected_choice": selected_choice,
                "selected_answer": (
                    problem["choices"]["ABCD".index(selected_choice)]
                    if selected_choice in "ABCD"
                    else ""
                ),
                "correct_choice": problem["correct_choice"],
                "correct_answer": problem["correct_answer"],
                "skill": problem["skill"],
                "prompt": problem["prompt"],
                "level": problem["level"],
                "revealed": bool(reveal),
            },
        )
        return {
            "ok": True,
            "correct": correct,
            "revealed": bool(reveal),
            **TRANSFORMATION_BANK.feedback(problem_id),
            "progress": self.transformation_progress(),
        }

    @staticmethod
    def transformation_progress():
        progress = ACTIVITY_STORE.item_progress("transformations")
        verified_ids = {problem["id"] for problem in TRANSFORMATION_BANK.problems}
        return {
            problem_id: stats
            for problem_id, stats in progress.items()
            if problem_id in verified_ids
        }

    def transformation_follow_up(self, body):
        problem_id = str(body.get("problem_id", ""))
        selected_choice = str(body.get("choice", "")).strip().upper()
        try:
            source = TRANSFORMATION_BANK.get(problem_id)
        except KeyError as exc:
            return {"ok": False, "message": str(exc)}
        progress = ACTIVITY_STORE.item_progress("transformations")
        follow_up = TRANSFORMATION_BANK.follow_up(problem_id, progress)
        selected_answer = (
            source["choices"]["ABCD".index(selected_choice)]
            if selected_choice in "ABCD"
            else ""
        )
        tutor_message = source["explanation"]
        tutor_source = "verified explanation"
        try:
            tutor_message = TRANSFORMATION_TUTOR.explain(source, selected_answer, follow_up)
            tutor_source = "local Gemma"
        except TransformationTutorError:
            pass
        public_follow_up = next(
            item
            for item in TRANSFORMATION_BANK.public_problems()
            if item["id"] == follow_up["id"]
        )
        return {
            "ok": True,
            "message": tutor_message,
            "source": tutor_source,
            "follow_up": public_follow_up,
        }

    def start_adaptive_transformations(self, body):
        count = 10
        progress = ACTIVITY_STORE.item_progress("transformations")
        activity_diagnostics = ACTIVITY_STORE.question_type_diagnostics(
            "transformations",
            "function_transformations",
        )
        diagnostics = TRANSFORMATION_BANK.skill_diagnostics(
            progress,
            activity_diagnostics,
        )
        plan = TRANSFORMATION_BANK.weak_skill_plan(
            progress,
            count,
            activity_diagnostics,
        )
        source = "recorded weak-skill fallback"
        try:
            plan = TRANSFORMATION_TUTOR.plan_adaptive_drill(diagnostics, count)
            source = "local Gemma weak-skill plan"
        except TransformationTutorError:
            pass
        problems = TRANSFORMATION_BANK.build_adaptive_drill(
            progress,
            count=count,
            skill_plan=plan,
            activity_diagnostics=activity_diagnostics,
        )
        return {
            "ok": True,
            "source": source,
            "diagnostics": diagnostics,
            "problems": [TRANSFORMATION_BANK.public_problem(problem) for problem in problems],
        }

    def transformation_reinforcement(self, body):
        try:
            problem = TRANSFORMATION_BANK.reinforcement(str(body.get("problem_id", "")))
        except KeyError as exc:
            return {"ok": False, "message": str(exc)}
        return {
            "ok": True,
            "problem": TRANSFORMATION_BANK.public_problem(problem),
            "message": "Added one verified same-skill reinforcement after the miss.",
        }

    @staticmethod
    def factorization_setup_message():
        if "sympy" in FACTORIZATION_ERROR.lower():
            return "Polynomial Factorization needs SymPy. Run: pip install -r requirements.txt"
        return FACTORIZATION_ERROR or "Polynomial Factorization is unavailable."

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        request_limit = (
            MAX_READING_AUDIO_REQUEST_BYTES
            if self.path == "/api/daily/reading/audio"
            else MAX_JSON_REQUEST_BYTES
        )
        if length > request_limit:
            self.send_json(
                {"ok": False, "message": "That upload is too large. Use a shorter recording or smaller image."},
                status=413,
            )
            return None
        raw = self.rfile.read(length).decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def is_loopback_request(self):
        try:
            return ipaddress.ip_address(self.client_address[0]).is_loopback
        except (AttributeError, IndexError, TypeError, ValueError):
            return False

    def is_rosetta_focus_request_allowed(self):
        if not self.is_loopback_request():
            return False
        origin = str(self.headers.get("Origin", "")).strip()
        if not origin:
            return True
        parsed = urlparse(origin)
        return parsed.scheme == "chrome-extension" and bool(parsed.hostname)

    def is_same_origin_request_allowed(self):
        origin = str(self.headers.get("Origin", "")).strip()
        if not origin:
            return True
        parsed = urlparse(origin)
        host = str(self.headers.get("Host", "")).strip().lower()
        return parsed.scheme in {"http", "https"} and parsed.netloc.lower() == host

    def send_json(self, payload, status=200):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_redirect(self, location):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def send_html(self, markup, status=200):
        data = markup.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_reading_pdf(self, item_id):
        try:
            item = READING_LIBRARY.readable_pdf_item(item_id)
        except KeyError:
            self.send_error(404, "Unknown reading library item.")
            return
        except FileNotFoundError as exc:
            self.send_error(404, str(exc))
            return
        except ValueError as exc:
            self.send_error(400, str(exc))
            return

        path = item["path"]
        file_size = os.path.getsize(path)
        byte_range = self.parse_byte_range(self.headers.get("Range", ""), file_size)
        if byte_range is None:
            start = 0
            end = file_size - 1
            status = 200
        else:
            start, end = byte_range
            status = 206
        content_length = max(0, end - start + 1)
        filename = self.safe_header_filename(item.get("file_name") or "reading.pdf")

        self.send_response(status)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Disposition", f'inline; filename="{filename}"')
        self.send_header("Content-Length", str(content_length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.end_headers()

        with open(path, "rb") as handle:
            handle.seek(start)
            remaining = content_length
            while remaining > 0:
                chunk = handle.read(min(1024 * 256, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def send_reading_pdf_info(self, item_id):
        try:
            item = READING_LIBRARY.readable_pdf_item(item_id)
            info = READING_PDF_RENDERER.info(item["path"])
        except KeyError:
            self.send_json({"ok": False, "message": "Unknown reading library item."}, status=404)
            return
        except FileNotFoundError as exc:
            self.send_json({"ok": False, "message": str(exc)}, status=404)
            return
        except ValueError as exc:
            self.send_json({"ok": False, "message": str(exc)}, status=400)
            return
        except Exception as exc:
            self.send_json({"ok": False, "message": str(exc)}, status=500)
            return
        self.send_json({"ok": True, "item_id": item_id, **info})

    def send_reading_pdf_page(self, request_path):
        parts = request_path.split("/")
        if len(parts) < 6:
            self.send_error(404, "Unknown PDF page.")
            return
        item_id = parts[-2]
        page_name = parts[-1]
        page_text = page_name.rsplit(".", 1)[0]
        try:
            page_number = int(page_text)
            item = READING_LIBRARY.readable_pdf_item(item_id)
            data = READING_PDF_RENDERER.render_page_png(item["path"], page_number)
        except KeyError:
            self.send_error(404, "Unknown reading library item.")
            return
        except FileNotFoundError as exc:
            self.send_error(404, str(exc))
            return
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        except RuntimeError as exc:
            self.send_error(501, str(exc))
            return
        except Exception as exc:
            self.send_error(500, str(exc))
            return

        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Cache-Control", "private, max-age=300")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_reading_pdf_thumbnail(self, item_id):
        try:
            item = READING_LIBRARY.readable_pdf_item(item_id)
            data = READING_PDF_RENDERER.render_page_png(item["path"], 1, zoom=0.34)
        except KeyError:
            self.send_error(404, "Unknown reading library item.")
            return
        except FileNotFoundError as exc:
            self.send_error(404, str(exc))
            return
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        except RuntimeError as exc:
            self.send_error(501, str(exc))
            return
        except Exception as exc:
            self.send_error(500, str(exc))
            return

        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Cache-Control", "private, max-age=3600")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def parse_byte_range(header_value, file_size):
        header_value = str(header_value or "").strip()
        if not header_value or not header_value.startswith("bytes="):
            return None
        raw_range = header_value.split("=", 1)[1].split(",", 1)[0].strip()
        if "-" not in raw_range:
            return None
        start_text, end_text = raw_range.split("-", 1)
        try:
            if start_text == "":
                suffix_length = int(end_text)
                if suffix_length <= 0:
                    return None
                start = max(0, file_size - suffix_length)
                end = file_size - 1
            else:
                start = int(start_text)
                end = int(end_text) if end_text else file_size - 1
        except ValueError:
            return None
        if start < 0 or end < start or start >= file_size:
            return None
        return start, min(end, file_size - 1)

    @staticmethod
    def safe_header_filename(value):
        clean = str(value or "reading.pdf").replace("\\", "_").replace("/", "_")
        clean = clean.replace("\r", "").replace("\n", "").replace('"', "'")
        return clean[:180] or "reading.pdf"

    def start_withings_authorization(self):
        try:
            result = HEALTH_INTEGRATIONS.begin_withings_authorization(
                self.withings_callback_url()
            )
        except ValueError as exc:
            self.send_health_oauth_page(
                "Withings setup is not ready",
                str(exc),
                ok=False,
                status=400,
            )
            return
        self.send_redirect(result["authorization_url"])

    def finish_withings_authorization(self, query):
        error = (query.get("error") or [""])[0]
        if error:
            description = (query.get("error_description") or [error])[0]
            self.send_health_oauth_page(
                "Withings did not connect",
                description,
                ok=False,
                status=400,
            )
            return
        code = (query.get("code") or [""])[0]
        state = (query.get("state") or [""])[0]
        try:
            result = HEALTH_INTEGRATIONS.complete_withings_authorization(code, state)
        except ValueError as exc:
            self.send_health_oauth_page(
                "Withings did not connect",
                str(exc),
                ok=False,
                status=400,
            )
            return
        user_id = result.get("user_id") or "authorized account"
        self.send_health_oauth_page(
            "Withings is connected",
            f"Account access is saved locally for {user_id}.",
            ok=True,
        )

    def start_google_health_authorization(self):
        try:
            result = HEALTH_INTEGRATIONS.begin_google_health_authorization(
                self.google_health_callback_url()
            )
        except ValueError as exc:
            self.send_health_oauth_page(
                "Google Health setup is not ready",
                str(exc),
                ok=False,
                status=400,
            )
            return
        self.send_redirect(result["authorization_url"])

    def finish_google_health_authorization(self, query):
        error = (query.get("error") or [""])[0]
        if error:
            description = (query.get("error_description") or [error])[0]
            self.send_health_oauth_page(
                "Google Health did not connect",
                description,
                ok=False,
                status=400,
            )
            return
        code = (query.get("code") or [""])[0]
        state = (query.get("state") or [""])[0]
        try:
            HEALTH_INTEGRATIONS.complete_google_health_authorization(code, state)
        except ValueError as exc:
            self.send_health_oauth_page(
                "Google Health did not connect",
                str(exc),
                ok=False,
                status=400,
            )
            return
        self.send_health_oauth_page(
            "Google Health is connected",
            "Account access is saved locally for this app.",
            ok=True,
        )

    def withings_callback_url(self):
        return self.provider_callback_url("withings")

    def google_health_callback_url(self):
        configured = os.environ.get("CODEX_GOOGLE_HEALTH_REDIRECT_URI", "").strip()
        if configured:
            return configured
        return f"http://127.0.0.1:{PORT}/api/health/google/callback"

    def provider_callback_url(self, provider):
        if PUBLIC_BASE_URL:
            return f"{PUBLIC_BASE_URL}/api/health/{provider}/callback"
        host = self.headers.get("Host") or f"127.0.0.1:{PORT}"
        return f"{self.request_scheme()}://{host}/api/health/{provider}/callback"

    def request_scheme(self):
        forwarded = (self.headers.get("X-Forwarded-Proto") or "").split(",", 1)[0].strip().lower()
        if forwarded in {"http", "https"}:
            return forwarded
        return getattr(self.server, "codex_scheme", server_scheme())

    def send_health_oauth_page(self, title, message, ok=True, status=200):
        escaped_title = html.escape(str(title))
        escaped_message = html.escape(str(message))
        redirect_meta = '<meta http-equiv="refresh" content="2; url=/health">' if ok else ""
        action = '<a href="/health">Back to Health Baseline</a>'
        markup = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  {redirect_meta}
  <title>{escaped_title}</title>
  <style>
    body {{
      margin: 0;
      min-height: 100vh;
      display: grid;
      place-items: center;
      font-family: Arial, sans-serif;
      background: #f6f7f9;
      color: #15171a;
    }}
    main {{
      width: min(520px, calc(100vw - 32px));
      background: white;
      border: 1px solid #d7dce2;
      border-radius: 8px;
      padding: 28px;
      box-shadow: 0 16px 38px rgba(15, 23, 42, 0.10);
    }}
    h1 {{ margin: 0 0 12px; font-size: 24px; }}
    p {{ margin: 0 0 22px; line-height: 1.5; color: #47505c; }}
    a {{
      display: inline-block;
      color: white;
      background: #15171a;
      border-radius: 6px;
      padding: 11px 14px;
      text-decoration: none;
      font-weight: 700;
    }}
  </style>
</head>
<body>
  <main>
    <h1>{escaped_title}</h1>
    <p>{escaped_message}</p>
    {action}
  </main>
</body>
</html>"""
        self.send_html(markup, status=status)

    def send_static(self):
        path = unquote(self.path.split("?", 1)[0])
        route_path = path.rstrip("/") or "/"
        if route_path in APP_ROUTES:
            path = "/index.html"
        safe_path = os.path.normpath(path.lstrip("/"))
        full_path = os.path.abspath(os.path.join(WEB_DIR, safe_path))
        if not full_path.startswith(os.path.abspath(WEB_DIR)) or not os.path.exists(full_path):
            self.send_error(404)
            return
        with open(full_path, "rb") as f:
            data = f.read()
        content_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        return


def local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def local_config_path(path):
    if not path:
        return ""
    if os.path.isabs(path):
        return path
    return os.path.join(BASE_DIR, path)


def https_enabled():
    return bool(HTTPS_CERT_FILE or HTTPS_KEY_FILE)


def server_scheme():
    return "https" if https_enabled() else "http"


def create_server():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.codex_scheme = "http"
    if not https_enabled():
        return server
    if not HTTPS_CERT_FILE or not HTTPS_KEY_FILE:
        raise RuntimeError("Set both CODEX_HTTPS_CERT_FILE and CODEX_HTTPS_KEY_FILE for HTTPS.")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(
        certfile=local_config_path(HTTPS_CERT_FILE),
        keyfile=local_config_path(HTTPS_KEY_FILE),
    )
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.codex_scheme = "https"
    return server


def connected_health_provider_keys():
    allowed = set(HEALTH_AUTO_SYNC_PROVIDERS)
    return [
        provider["key"]
        for provider in HEALTH_INTEGRATIONS.provider_statuses()
        if provider["connection_status"] == "connected"
        and provider["key"] in allowed
    ]


def run_health_auto_sync(reason):
    for provider_key in connected_health_provider_keys():
        try:
            result = HEALTH_INTEGRATIONS.sync_provider(provider_key)
        except Exception as exc:
            print(f"Health auto-sync {provider_key} failed during {reason}: {exc}")
            continue
        print(
            "Health auto-sync "
            f"{provider_key} during {reason}: "
            f"{result.get('observations_inserted', 0)}/"
            f"{result.get('observations_seen', 0)} inserted"
        )


def health_auto_sync_loop():
    if HEALTH_AUTO_SYNC_ON_START:
        time.sleep(10)
        run_health_auto_sync("startup")
    while True:
        time.sleep(max(HEALTH_AUTO_SYNC_SECONDS, 3600))
        run_health_auto_sync("scheduled")


def start_health_auto_sync():
    if HEALTH_AUTO_SYNC_SECONDS <= 0 or not HEALTH_AUTO_SYNC_PROVIDERS:
        print("Health auto-sync disabled.")
        return
    thread = threading.Thread(target=health_auto_sync_loop, daemon=True)
    thread.start()
    hours = max(HEALTH_AUTO_SYNC_SECONDS, 3600) / 3600
    print(f"Health auto-sync enabled for {', '.join(HEALTH_AUTO_SYNC_PROVIDERS)} every {hours:g}h.")


def main():
    spanish_migration = READING_NOTES.migrate_legacy_spanish_notes()
    server = create_server()
    ip = local_ip()
    scheme = getattr(server, "codex_scheme", server_scheme())
    print("Codex Study Hub local web server")
    print(
        "Spanish note migration: "
        f"{spanish_migration.get('status', 'unknown')} "
        f"({spanish_migration.get('count', 0)} moved)"
    )
    print(f"Computer: {scheme}://127.0.0.1:{PORT}")
    print(f"Phone on same Wi-Fi: {scheme}://{ip}:{PORT}")
    if PUBLIC_BASE_URL:
        print(f"Public callback base: {PUBLIC_BASE_URL}")
    start_health_auto_sync()
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
