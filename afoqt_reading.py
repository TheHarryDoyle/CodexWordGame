import json
import random
from collections import Counter
from datetime import date
from typing import Dict, List

from settings import AFOQT_READING_COMPREHENSION_FILE


AFOQT_READING_QUESTION_COUNT = 25
AFOQT_READING_SECONDS = 24 * 60
CHOICE_LETTERS = "ABCDE"
QUESTION_TYPES = {
    "main_idea",
    "detail",
    "inference",
    "vocabulary_in_context",
    "purpose_structure",
}
OFFICIAL_AFOQT_URL = "https://www.pearsonvue.com/us/en/afoqt.html"


class AfoqtReadingComprehensionBank:
    """Validated original passages and one-best-answer reading questions."""

    def __init__(self, path: str = AFOQT_READING_COMPREHENSION_FILE):
        self.path = path
        self.passages: List[Dict] = []
        self.questions: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"AFOQT Reading Comprehension data is missing: {self.path}."
            ) from exc
        if not isinstance(data, list) or not data:
            raise ValueError("AFOQT Reading Comprehension data must be a non-empty JSON list.")

        answer_counts = Counter()
        type_counts = Counter()
        seen_passages = set()
        seen_questions = set()
        seen_prompts = set()
        for passage in data:
            passage_id = str(passage.get("passage_id", "")).strip()
            title = str(passage.get("title", "")).strip()
            text = str(passage.get("passage", "")).strip()
            questions = passage.get("questions", [])
            if not passage_id or passage_id in seen_passages:
                raise ValueError(f"Duplicate or blank Reading passage ID: {passage_id!r}")
            if not title or len(text.split()) < 100:
                raise ValueError(f"Reading passage {passage_id} is incomplete or too short.")
            if len(questions) != 5:
                raise ValueError(f"Reading passage {passage_id} must contain exactly five questions.")
            seen_passages.add(passage_id)
            self.passages.append({"passage_id": passage_id, "title": title, "passage": text})

            passage_types = set()
            for raw in questions:
                question_id = str(raw.get("id", "")).strip()
                prompt = str(raw.get("prompt", "")).strip()
                prompt_key = (passage_id, prompt.casefold())
                question_type = str(raw.get("question_type", "")).strip()
                choices = raw.get("choices", {})
                correct_choice = str(raw.get("correct_choice", "")).strip().upper()
                explanation = str(raw.get("explanation", "")).strip()
                difficulty = str(raw.get("difficulty", "")).strip().lower()
                if not question_id or question_id in seen_questions:
                    raise ValueError(f"Duplicate or blank Reading question ID: {question_id!r}")
                if not prompt or prompt_key in seen_prompts:
                    raise ValueError(f"Duplicate or blank Reading prompt: {question_id}")
                if question_type not in QUESTION_TYPES or question_type in passage_types:
                    raise ValueError(f"Reading question {question_id} has an invalid or repeated skill type.")
                if list(choices) != list(CHOICE_LETTERS):
                    raise ValueError(f"Reading question {question_id} must use choices A through E.")
                choice_values = [str(value).strip() for value in choices.values()]
                if any(not value for value in choice_values) or len({value.casefold() for value in choice_values}) != 5:
                    raise ValueError(f"Reading question {question_id} has blank or duplicate choices.")
                if correct_choice not in choices or not explanation:
                    raise ValueError(f"Reading question {question_id} has an invalid key or explanation.")
                if difficulty not in {"easy", "medium", "hard"}:
                    raise ValueError(f"Reading question {question_id} has an invalid difficulty.")
                vocab_word = str(raw.get("vocab_word", "")).strip().lower()
                if question_type == "vocabulary_in_context" and not vocab_word:
                    raise ValueError(f"Reading context question {question_id} needs a vocabulary word.")
                if question_type != "vocabulary_in_context" and vocab_word:
                    raise ValueError(f"Reading question {question_id} cannot grant unrelated vocabulary credit.")

                question = {
                    **raw,
                    "id": question_id,
                    "prompt": prompt,
                    "question_type": question_type,
                    "correct_choice": correct_choice,
                    "difficulty": difficulty,
                    "vocab_word": vocab_word,
                    "passage_id": passage_id,
                    "passage_title": title,
                    "passage": text,
                    "source_type": "original_curated",
                }
                self.questions.append(question)
                self.by_id[question_id] = question
                seen_questions.add(question_id)
                seen_prompts.add(prompt_key)
                passage_types.add(question_type)
                answer_counts[correct_choice] += 1
                type_counts[question_type] += 1

        if len(self.passages) < 10 or len(self.questions) < 50:
            raise ValueError("Reading bank must contain at least two complete official-length sections.")
        if len(set(answer_counts.values())) != 1:
            raise ValueError("Reading answer positions must be balanced across A through E.")
        if set(type_counts) != QUESTION_TYPES or len(set(type_counts.values())) != 1:
            raise ValueError("Reading skill coverage must be balanced across the five audited types.")

    def public_questions(self) -> List[Dict]:
        hidden = {"correct_choice", "explanation"}
        return [
            {key: value for key, value in question.items() if key not in hidden}
            for question in self.questions
        ]

    def get(self, question_id: str) -> Dict:
        if question_id not in self.by_id:
            raise KeyError(question_id)
        return self.by_id[question_id]

    def check(self, question_id: str, choice: str) -> bool:
        return self.get(question_id)["correct_choice"] == str(choice).strip().upper()

    def feedback(self, question: Dict, selected_choice: str) -> Dict:
        selected_choice = str(selected_choice).strip().upper()
        correct_choice = question["correct_choice"]
        return {
            "correct": selected_choice == correct_choice,
            "selected_choice": selected_choice,
            "selected_answer": question["choices"][selected_choice],
            "correct_choice": correct_choice,
            "correct_answer": question["choices"][correct_choice],
            "explanation": question["explanation"],
            "question_type": question["question_type"],
            "passage_id": question["passage_id"],
            "passage_title": question["passage_title"],
            "vocab_word": question.get("vocab_word", ""),
        }

    def section_format(self) -> Dict:
        return {
            "question_count": AFOQT_READING_QUESTION_COUNT,
            "seconds": AFOQT_READING_SECONDS,
            "minutes": AFOQT_READING_SECONDS // 60,
            "choice_count": len(CHOICE_LETTERS),
            "bank_size": len(self.questions),
            "passage_count": len(self.passages),
            "official_url": OFFICIAL_AFOQT_URL,
            "practice_notice": (
                "Original unofficial practice. The 25-question, 24-minute format follows "
                "the current AFOQT description published by Pearson VUE."
            ),
        }

    def select_question_ids(
        self,
        mode: str,
        progress: Dict[str, Dict],
        diagnostics: Dict,
        count: int,
    ) -> List[str]:
        mode = str(mode or "study").strip().lower()
        requested = max(1, min(int(count), len(self.questions)))
        rng = random.Random(f"{date.today().isoformat()}:{mode}:{len(progress)}")

        if mode == "targeted":
            skill_rows = diagnostics.get("by_skill", [])
            weak_types = [row["question_type"] for row in skill_rows[:2]]
            if not weak_types:
                weak_types = ["inference", "main_idea"]
            preferred = [item for item in self.questions if item["question_type"] in weak_types]
            others = [item for item in self.questions if item["question_type"] not in weak_types]
            rng.shuffle(preferred)
            rng.shuffle(others)
            preferred.sort(key=lambda item: self._question_priority(item, progress))
            others.sort(key=lambda item: self._question_priority(item, progress))
            chosen = (preferred + others)[:requested]
            chosen.sort(key=lambda item: (item["passage_id"], item["id"]))
            return [item["id"] for item in chosen]

        grouped = []
        for passage in self.passages:
            questions = [
                item for item in self.questions if item["passage_id"] == passage["passage_id"]
            ]
            wrong = sum(int(progress.get(item["id"], {}).get("wrong", 0)) for item in questions)
            attempts = sum(int(progress.get(item["id"], {}).get("attempts", 0)) for item in questions)
            grouped.append((wrong, attempts, passage["passage_id"], questions))
        rng.shuffle(grouped)
        grouped.sort(key=lambda item: (-item[0], item[1], item[2]))
        selected = []
        for _, _, _, questions in grouped:
            selected.extend(questions)
            if len(selected) >= requested:
                break
        return [item["id"] for item in selected[:requested]]

    @staticmethod
    def _question_priority(question: Dict, progress: Dict[str, Dict]) -> tuple:
        stats = progress.get(question["id"], {})
        return (
            -int(stats.get("wrong", 0)),
            int(stats.get("attempts", 0)),
            question["id"],
        )
