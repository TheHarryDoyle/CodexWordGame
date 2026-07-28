import hashlib
import random
import re
from collections import Counter
from datetime import date
from typing import Dict, List

from afoqt_practice import OFFICIAL_PREP_MATERIALS_URL


AFOQT_WORD_KNOWLEDGE_QUESTION_COUNT = 25
AFOQT_WORD_KNOWLEDGE_SECONDS = 5 * 60
CHOICE_LETTERS = "ABCDE"
TOKEN_PATTERN = re.compile(r"[a-z]+")
DEFINITION_STOP_WORDS = {
    "a", "an", "and", "as", "at", "be", "by", "for", "from", "in", "is",
    "it", "of", "or", "that", "the", "to", "with",
}


class AfoqtWordKnowledgeBank:
    """Builds one audited five-choice meaning question per Word Game entry."""

    def __init__(self, vocab_bank):
        self.vocab_bank = vocab_bank
        self.questions: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.build()

    def build(self) -> None:
        entries = sorted(self.vocab_bank.entries, key=lambda entry: entry.word.casefold())
        self._pos_buckets: Dict[str, List] = {}
        self._difficulty_buckets: Dict[str, List] = {}
        self._length_buckets: Dict[tuple, List] = {}
        for entry in entries:
            self._pos_buckets.setdefault(entry.part_of_speech, []).append(entry)
            self._difficulty_buckets.setdefault(entry.difficulty, []).append(entry)
            key = (entry.part_of_speech, entry.difficulty, len(entry.definition) // 18)
            self._length_buckets.setdefault(key, []).append(entry)
        for index, entry in enumerate(entries):
            distractors = self._distractors(entry, entries)
            correct_position = index % len(CHOICE_LETTERS)
            definitions = [item.definition for item in distractors]
            definitions.insert(correct_position, entry.definition)
            choices = dict(zip(CHOICE_LETTERS, definitions))
            question = {
                "id": f"afoqt-wk-{index + 1:04d}",
                "word": entry.word,
                "prompt": f"Choose the word or phrase that most nearly means {entry.word.upper()}.",
                "choices": choices,
                "correct_choice": CHOICE_LETTERS[correct_position],
                "definition": entry.definition,
                "part_of_speech": entry.part_of_speech,
                "synonyms": list(entry.synonyms),
                "antonyms": list(entry.antonyms),
                "example_sentence": entry.example_sentence,
                "difficulty": entry.difficulty,
                "source_type": "word_game_deck",
            }
            self.questions.append(question)
            self.by_id[question["id"]] = question
        self._validate()

    def _distractors(self, source, entries) -> List:
        selected = []
        definitions = {source.definition.casefold()}
        seen_words = {source.word.casefold()}
        band = len(source.definition) // 18
        pools = []
        for distance in range(4):
            for candidate_band in {max(0, band - distance), band + distance}:
                pools.append(
                    (
                        self._length_buckets.get(
                            (source.part_of_speech, source.difficulty, candidate_band),
                            [],
                        ),
                        True,
                    )
                )
        pools.extend(
            [
                (self._pos_buckets.get(source.part_of_speech, []), True),
                (self._difficulty_buckets.get(source.difficulty, []), False),
                (entries, False),
            ]
        )
        for pool, strict in pools:
            for entry in self._stable_cycle(source.word, pool):
                if entry.word.casefold() in seen_words:
                    continue
                seen_words.add(entry.word.casefold())
                if not self._safe_distractor(source, entry, strict=strict):
                    continue
                definition = entry.definition.casefold()
                if definition in definitions:
                    continue
                selected.append(entry)
                definitions.add(definition)
                if len(selected) == 4:
                    return selected
        raise ValueError(f"Could not build four Word Knowledge distractors for {source.word}.")

    @staticmethod
    def _stable_cycle(source_word: str, entries: List):
        if not entries:
            return []
        seed = int(
            hashlib.sha256(source_word.casefold().encode("utf-8")).hexdigest()[:12],
            16,
        )
        start = seed % len(entries)
        return [entries[(start + offset) % len(entries)] for offset in range(len(entries))]

    def _safe_distractor(self, source, candidate, strict: bool) -> bool:
        if source.word.casefold() == candidate.word.casefold():
            return False
        if source.definition.casefold() == candidate.definition.casefold():
            return False
        source_relations = {
            str(term).strip().casefold()
            for term in [*source.synonyms, *source.antonyms]
        }
        candidate_relations = {
            str(term).strip().casefold()
            for term in [*candidate.synonyms, *candidate.antonyms]
        }
        if candidate.word.casefold() in source_relations or source.word.casefold() in candidate_relations:
            return False
        if strict and source.part_of_speech != candidate.part_of_speech:
            return False
        source_tokens = self._definition_tokens(source.definition)
        candidate_tokens = self._definition_tokens(candidate.definition)
        union = source_tokens | candidate_tokens
        overlap = source_tokens & candidate_tokens
        if len(overlap) >= 2 and union and len(overlap) / len(union) >= 0.45:
            return False
        return True

    @staticmethod
    def _definition_tokens(definition: str) -> set:
        return {
            token
            for token in TOKEN_PATTERN.findall(definition.casefold())
            if token not in DEFINITION_STOP_WORDS
        }

    def _validate(self) -> None:
        if len(self.questions) != len(self.vocab_bank.entries):
            raise ValueError("Word Knowledge must include every loaded vocabulary entry once.")
        if len(self.by_id) != len(self.questions):
            raise ValueError("Word Knowledge question IDs must be unique.")
        if len({item["word"].casefold() for item in self.questions}) != len(self.questions):
            raise ValueError("Word Knowledge source words must be unique.")
        for question in self.questions:
            if set(question["choices"]) != set(CHOICE_LETTERS):
                raise ValueError(f"Word Knowledge {question['id']} must have choices A-E.")
            if len({choice.casefold() for choice in question["choices"].values()}) != 5:
                raise ValueError(f"Word Knowledge {question['id']} has duplicate choices.")
            if question["choices"][question["correct_choice"]] != question["definition"]:
                raise ValueError(f"Word Knowledge {question['id']} has an invalid answer key.")
        positions = Counter(item["correct_choice"] for item in self.questions)
        if max(positions.values()) - min(positions.values()) > 1:
            raise ValueError("Word Knowledge answer positions must be balanced.")

    def public_questions(self) -> List[Dict]:
        return [
            {
                "id": question["id"],
                "word": question["word"],
                "prompt": question["prompt"],
                "choices": question["choices"],
                "difficulty": question["difficulty"],
            }
            for question in self.questions
        ]

    def section_format(self) -> Dict:
        return {
            "question_count": AFOQT_WORD_KNOWLEDGE_QUESTION_COUNT,
            "seconds": AFOQT_WORD_KNOWLEDGE_SECONDS,
            "minutes": AFOQT_WORD_KNOWLEDGE_SECONDS // 60,
            "choice_count": len(CHOICE_LETTERS),
            "bank_size": len(self.questions),
            "official_prep_materials_url": OFFICIAL_PREP_MATERIALS_URL,
            "practice_notice": "Original unofficial practice built from the audited Word Game deck.",
        }

    def get(self, question_id: str) -> Dict:
        question = self.by_id.get(str(question_id))
        if not question:
            raise KeyError(f"Unknown AFOQT Word Knowledge question: {question_id}")
        return question

    def check(self, question_id: str, choice: str) -> bool:
        return str(choice).strip().upper() == self.get(question_id)["correct_choice"]

    def feedback(self, question: Dict, selected_choice: str) -> Dict:
        selected_choice = str(selected_choice).strip().upper()
        correct_choice = question["correct_choice"]
        return {
            "question_id": question["id"],
            "word": question["word"],
            "correct_choice": correct_choice,
            "correct_answer": question["choices"][correct_choice],
            "selected_choice": selected_choice,
            "selected_answer": question["choices"][selected_choice],
            "definition": question["definition"],
            "part_of_speech": question["part_of_speech"],
            "synonyms": question["synonyms"],
            "antonyms": question["antonyms"],
            "example_sentence": question["example_sentence"],
            "difficulty": question["difficulty"],
            "source_type": question.get("source_type", "word_game_deck"),
            "source_page": question.get("source_page", 0),
            "explanation": f"{question['word']} means {question['definition']}.",
        }

    def select_question_ids(
        self,
        mode: str,
        progress: Dict,
        item_progress: Dict,
        count: int,
    ) -> List[str]:
        count = max(1, min(int(count), len(self.questions)))
        per_word = progress.get("per_word", {})
        today = date.today().isoformat()

        def stats(question):
            return per_word.get(question["word"], {})

        unseen = [question for question in self.questions if stats(question).get("seen_count", 0) == 0]
        weak = [
            question
            for question in self.questions
            if stats(question).get("status") in {"weak", "leech"}
            or (
                stats(question).get("seen_count", 0) > 0
                and stats(question).get("mastery_score", 0) <= 0
            )
        ]
        due = [
            question
            for question in self.questions
            if stats(question).get("seen_count", 0) > 0
            and (
                stats(question).get("status") == "review"
                or stats(question).get("next_due", today) <= today
            )
        ]
        learning = [
            question
            for question in self.questions
            if stats(question).get("status") == "learning"
        ]
        exam_missed = [
            question
            for question in self.questions
            if item_progress.get(question["word"], {}).get("wrong", 0) > 0
        ]

        selected: List[Dict] = []
        selected_ids = set()

        def add(pool: List[Dict], target_total: int, priority: str = "mixed") -> None:
            candidates = list(pool)
            random.shuffle(candidates)
            if priority == "weak":
                candidates.sort(
                    key=lambda item: (
                        -int(stats(item).get("missed_count", 0)),
                        float(stats(item).get("mastery_score", 0)),
                        int(item_progress.get(item["word"], {}).get("attempts", 0)),
                    )
                )
            elif priority == "unseen":
                candidates.sort(
                    key=lambda item: int(item_progress.get(item["word"], {}).get("attempts", 0))
                )
            else:
                candidates.sort(
                    key=lambda item: (
                        int(item_progress.get(item["word"], {}).get("attempts", 0)),
                        float(stats(item).get("mastery_score", 0)),
                    )
                )
            for question in candidates:
                if question["id"] in selected_ids:
                    continue
                selected.append(question)
                selected_ids.add(question["id"])
                if len(selected) >= target_total:
                    break

        if mode == "unseen":
            add(unseen, count, "unseen")
        elif mode == "targeted":
            add(weak, round(count * 0.6), "weak")
            add(exam_missed, round(count * 0.8), "weak")
            add(due, round(count * 0.9), "weak")
            add(unseen, count, "unseen")
        elif mode == "timed":
            add(due + weak, round(count * 0.28), "weak")
            add(unseen, round(count * 0.52), "unseen")
            add(learning, round(count * 0.76))
        else:
            add(due + weak, round(count * 0.4), "weak")
            add(unseen, round(count * 0.7), "unseen")
            add(learning, round(count * 0.9))
        add(self.questions, count)
        return [question["id"] for question in selected[:count]]
