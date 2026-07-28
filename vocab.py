import json
import os
import random
from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from settings import VOCAB_FILE, VOCAB_SUPPLEMENT_FILES


@dataclass
class VocabEntry:
    word: str
    part_of_speech: str
    definition: str
    synonyms: List[str]
    antonyms: List[str]
    example_sentence: str
    difficulty: str
    memory_hook: str = ""
    source_tags: List[str] = field(default_factory=list)
    roots: List[str] = field(default_factory=list)
    root_meanings: List[str] = field(default_factory=list)
    source_units: List[int] = field(default_factory=list)
    source_page: int = 0


class VocabBank:
    def __init__(self, path: str = VOCAB_FILE, supplement_paths: Optional[List[str]] = None):
        self.path = path
        self.supplement_paths = (
            list(VOCAB_SUPPLEMENT_FILES)
            if supplement_paths is None and os.path.normcase(path) == os.path.normcase(VOCAB_FILE)
            else list(supplement_paths or [])
        )
        self.entries: List[VocabEntry] = []
        self.by_word: Dict[str, VocabEntry] = {}

    def load(self, custom_entries: Optional[List[dict]] = None) -> None:
        if not os.path.exists(self.path):
            raise FileNotFoundError(
                f"Missing {self.path}. Add a JSON list of vocabulary entries before running."
            )
        with open(self.path, "r", encoding="utf-8") as f:
            raw_entries = json.load(f)
        merged_entries = list(raw_entries)
        existing_words = {str(item.get("word", "")).strip().lower() for item in raw_entries}
        for supplement_path in self.supplement_paths:
            if not os.path.exists(supplement_path):
                continue
            with open(supplement_path, "r", encoding="utf-8") as f:
                supplement_entries = json.load(f)
            if not isinstance(supplement_entries, list):
                raise ValueError(f"Vocabulary supplement must be a JSON list: {supplement_path}")
            for item in supplement_entries:
                word = str(item.get("word", "")).strip().lower()
                if not word:
                    raise ValueError(f"Vocabulary supplement has a blank word: {supplement_path}")
                if word in existing_words:
                    raise ValueError(f"Duplicate vocabulary word across files: {word}")
                merged_entries.append(item)
                existing_words.add(word)
        for item in custom_entries or []:
            word = str(item.get("word", "")).strip().lower()
            if word and word not in existing_words:
                merged_entries.append(item)
                existing_words.add(word)
        self.entries = [VocabEntry(**self.clean_entry(item)) for item in merged_entries]
        self.by_word = {entry.word.lower(): entry for entry in self.entries}

    def add_entry(self, item: dict) -> VocabEntry:
        entry = VocabEntry(**self.clean_entry(item))
        existing = self.by_word.get(entry.word.lower())
        if existing:
            return existing
        self.entries.append(entry)
        self.by_word[entry.word.lower()] = entry
        return entry

    def clean_entry(self, item: dict) -> dict:
        allowed = set(VocabEntry.__dataclass_fields__.keys())
        cleaned = {key: value for key, value in item.items() if key in allowed}
        cleaned.setdefault("memory_hook", "")
        cleaned.setdefault("source_tags", [])
        cleaned.setdefault("roots", [])
        cleaned.setdefault("root_meanings", [])
        cleaned.setdefault("source_units", [])
        cleaned.setdefault("source_page", 0)
        return cleaned

    def get(self, word: str) -> Optional[VocabEntry]:
        return self.by_word.get(word.lower())

    def random_entry(
        self,
        progress: Optional[dict] = None,
        require: Optional[str] = None,
        current_round: int = 1,
        daily_section: str = "",
    ) -> VocabEntry:
        candidates = self.entries
        if require == "synonym":
            candidates = [entry for entry in candidates if entry.synonyms]
        elif require == "antonym":
            candidates = [entry for entry in candidates if entry.antonyms]

        if not candidates:
            candidates = self.entries

        if not progress:
            return random.choice(candidates)

        per_word = progress.get("per_word", {})
        section_candidates = self.section_candidates(candidates, per_word, daily_section)
        if section_candidates:
            candidates = section_candidates

        due_candidates = []
        if daily_section in ("review", "weak", "reinforce", "adaptive", "backlog"):
            today = date.today().isoformat()
            for entry in candidates:
                stats = per_word.get(entry.word, {})
                next_due_round = stats.get("next_due_round", 1)
                next_due = stats.get("next_due", today)
                if not stats or next_due_round <= current_round or next_due <= today:
                    due_candidates.append(entry)

        if due_candidates:
            candidates = due_candidates

        weights = []
        for entry in candidates:
            stats = per_word.get(entry.word, {})
            mastery = stats.get("mastery_score", 0)
            missed = stats.get("missed_count", 0)
            if not stats:
                weight = 8
            elif mastery <= 0:
                weight = 14 + missed * 3
            else:
                weight = max(1, 8 - mastery) + missed * 2
            weights.append(weight)
        return random.choices(candidates, weights=weights, k=1)[0]

    def section_candidates(self, candidates: List[VocabEntry], per_word: Dict, section: str) -> List[VocabEntry]:
        today = date.today().isoformat()
        if section == "new":
            return [
                entry
                for entry in candidates
                if per_word.get(entry.word, {}).get("seen_count", 0) == 0
                and per_word.get(entry.word, {}).get("exam_unknown_count", 0) == 0
            ]
        if section == "review":
            return [
                entry
                for entry in candidates
                if per_word.get(entry.word, {}).get("seen_count", 0) > 0
                and per_word.get(entry.word, {}).get("next_due", today) <= today
            ]
        if section in ("weak", "reinforce"):
            return [
                entry
                for entry in candidates
                if per_word.get(entry.word, {}).get("status") in ("weak", "leech")
                or per_word.get(entry.word, {}).get("mastery_score", 0) <= 0
                or per_word.get(entry.word, {}).get("missed_count", 0) > per_word.get(entry.word, {}).get("correct_count", 0)
            ]
        if section == "adaptive":
            return [
                entry
                for entry in candidates
                if per_word.get(entry.word, {}).get("status") in ("review", "weak", "leech")
                or per_word.get(entry.word, {}).get("next_due", today) <= today
                or per_word.get(entry.word, {}).get("mastery_score", 0) <= 0
                or per_word.get(entry.word, {}).get("missed_count", 0) > per_word.get(entry.word, {}).get("correct_count", 0)
            ]
        if section == "backlog":
            return [
                entry
                for entry in candidates
                if per_word.get(entry.word, {}).get("status") in ("review", "weak", "leech")
            ]
        return []

    def random_other_entries(self, entry: VocabEntry, count: int) -> List[VocabEntry]:
        others = [candidate for candidate in self.entries if candidate.word != entry.word]
        if count >= len(others):
            random.shuffle(others)
            return others
        return random.sample(others, count)
