import json
import random
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Dict, List

from settings import VOCAB_BUILDER_ROOTS_FILE


ROOT_QUESTION_TYPES = (
    "root_to_meaning",
    "meaning_to_root",
    "identify_root",
    "word_family",
)


class VocabularyBuilderRootBank:
    """Curated Vocabulary Builder roots with separate practice questions."""

    def __init__(self, path: str = VOCAB_BUILDER_ROOTS_FILE, vocab_bank=None):
        self.path = path
        self.vocab_bank = vocab_bank
        self.roots: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.questions: List[Dict] = []
        self.by_question_id: Dict[str, Dict] = {}
        self.load()

    def load(self) -> None:
        payload = json.loads(Path(self.path).read_text(encoding="utf-8"))
        roots = payload.get("roots", [])
        if payload.get("schema_version") != 1 or not isinstance(roots, list) or not roots:
            raise ValueError("Vocabulary Builder root data must be schema version 1 with roots.")
        seen = set()
        for raw in roots:
            root = self._normalize_root(raw)
            if root["id"] in seen:
                raise ValueError(f"Duplicate root ID: {root['id']}")
            seen.add(root["id"])
            self.roots.append(root)
            self.by_id[root["id"]] = root
        self._validate_roots()
        self.questions = self._build_questions()
        self.by_question_id = {question["id"]: question for question in self.questions}

    def _normalize_root(self, raw: Dict) -> Dict:
        linked_words = [str(word).strip() for word in raw.get("linked_words", []) if str(word).strip()]
        return {
            "id": str(raw.get("id", "")).strip(),
            "unit": int(raw.get("unit", 0)),
            "canonical_root": str(raw.get("canonical_root", "")).strip().upper(),
            "variants": [str(value).strip().upper() for value in raw.get("variants", []) if str(value).strip()],
            "origin": str(raw.get("origin", "")).strip(),
            "meaning": str(raw.get("meaning", "")).strip(),
            "meaning_keywords": [
                str(value).strip().lower()
                for value in raw.get("meaning_keywords", [])
                if str(value).strip()
            ],
            "memory_aid": str(raw.get("memory_aid", "")).strip(),
            "linked_words": linked_words,
            "curation_status": str(raw.get("curation_status", "")).strip(),
            "difficulty": str(raw.get("difficulty", "medium")).strip().lower(),
        }

    def _validate_roots(self) -> None:
        root_labels = Counter(root["canonical_root"] for root in self.roots)
        meanings = Counter(root["meaning"].casefold() for root in self.roots)
        for root in self.roots:
            if not root["id"] or not root["canonical_root"]:
                raise ValueError("Every curated root needs an ID and canonical root.")
            if root["difficulty"] not in {"easy", "medium", "hard"}:
                raise ValueError(f"Invalid root difficulty for {root['id']}.")
            if not root["variants"] or root["canonical_root"] not in root["variants"]:
                raise ValueError(f"{root['id']} must include its canonical root as a variant.")
            if not root["origin"] or not root["meaning"] or not root["memory_aid"]:
                raise ValueError(f"{root['id']} is missing required curation fields.")
            if root["curation_status"] != "curated_original":
                raise ValueError(f"{root['id']} is not marked as curated original data.")
            if len(root["linked_words"]) != 4:
                raise ValueError(f"{root['id']} must link exactly four taught words.")
            if root_labels[root["canonical_root"]] > 1:
                raise ValueError(f"Duplicate canonical root requires sense-specific handling: {root['canonical_root']}")
            if meanings[root["meaning"].casefold()] > 1:
                raise ValueError(f"Duplicate root meaning needs a stronger distractor plan: {root['meaning']}")
            if self.vocab_bank:
                missing = [word for word in root["linked_words"] if not self.vocab_bank.get(word)]
                if missing:
                    raise ValueError(f"{root['id']} links words not loaded in the vocabulary bank: {missing}")

    def _build_questions(self) -> List[Dict]:
        questions = []
        for root in self.roots:
            questions.extend(
                [
                    self._question(root, "root_to_meaning"),
                    self._question(root, "meaning_to_root"),
                    self._question(root, "identify_root"),
                    self._question(root, "word_family"),
                ]
            )
        return questions

    def _question(self, root: Dict, question_type: str) -> Dict:
        question_id = f"{root['id']}:{question_type}"
        if question_type == "root_to_meaning":
            prompt = f"What does the root {root['canonical_root']} mean?"
            choices = self._choices(root, lambda item: item["meaning"])
            answer_text = root["meaning"]
        elif question_type == "meaning_to_root":
            prompt = f"Which root means {root['meaning']}?"
            choices = self._choices(root, lambda item: item["canonical_root"])
            answer_text = root["canonical_root"]
        elif question_type == "identify_root":
            word = root["linked_words"][0]
            prompt = f"Which root is being taught through {word}?"
            choices = self._choices(root, lambda item: item["canonical_root"])
            answer_text = root["canonical_root"]
        elif question_type == "word_family":
            prompt = f"Which word belongs to the {root['canonical_root']} family?"
            choices = self._word_choices(root)
            answer_text = root["linked_words"][0]
        else:
            raise ValueError(f"Unknown root question type: {question_type}")

        correct_label = next(choice["label"] for choice in choices if choice["text"] == answer_text)
        return {
            "id": question_id,
            "root_id": root["id"],
            "unit": root["unit"],
            "root": root["canonical_root"],
            "origin": root["origin"],
            "question_type": question_type,
            "prompt": prompt,
            "choices": choices,
            "correct_choice": correct_label,
            "correct_answer": answer_text,
        }

    def _choices(self, root: Dict, text_for_root) -> List[Dict]:
        distractors = [item for item in self.roots if item["id"] != root["id"]]
        rng = random.Random(f"{root['id']}:{text_for_root(root)}")
        rng.shuffle(distractors)
        values = [text_for_root(root)] + [text_for_root(item) for item in distractors[:3]]
        return self._labeled_choices(values, seed=root["id"])

    def _word_choices(self, root: Dict) -> List[Dict]:
        distractor_words = []
        for item in self.roots:
            if item["id"] == root["id"]:
                continue
            distractor_words.append(item["linked_words"][0])
        rng = random.Random(f"{root['id']}:word_family")
        rng.shuffle(distractor_words)
        values = [root["linked_words"][0]] + distractor_words[:3]
        return self._labeled_choices(values, seed=f"{root['id']}:word")

    @staticmethod
    def _labeled_choices(values: List[str], seed: str) -> List[Dict]:
        if len(values) != 4 or len({value.casefold() for value in values}) != 4:
            raise ValueError("Root practice questions require four unique choices.")
        rng = random.Random(seed)
        shuffled = list(values)
        rng.shuffle(shuffled)
        return [
            {"label": label, "text": text}
            for label, text in zip("ABCD", shuffled)
        ]

    def public_questions(self) -> List[Dict]:
        hidden = {"correct_choice", "correct_answer"}
        return [
            {key: value for key, value in question.items() if key not in hidden}
            for question in self.questions
        ]

    def get(self, question_id: str) -> Dict:
        try:
            return self.by_question_id[str(question_id)]
        except KeyError as exc:
            raise KeyError("Unknown root question.") from exc

    def check(self, question_id: str, choice: str) -> bool:
        question = self.get(question_id)
        return question["correct_choice"] == str(choice).strip().upper()

    def feedback(self, question: Dict, selected_choice: str) -> Dict:
        root = self.by_id[question["root_id"]]
        selected_choice = str(selected_choice).strip().upper()
        selected_text = next(
            (choice["text"] for choice in question["choices"] if choice["label"] == selected_choice),
            "",
        )
        return {
            "correct_choice": question["correct_choice"],
            "correct_answer": question["correct_answer"],
            "selected_choice": selected_choice,
            "selected_answer": selected_text,
            "root_id": root["id"],
            "root": root["canonical_root"],
            "meaning": root["meaning"],
            "origin": root["origin"],
            "memory_aid": root["memory_aid"],
            "linked_words": list(root["linked_words"]),
            "curation_status": root["curation_status"],
        }

    def select_question_ids(self, mode: str, progress: Dict[str, Dict], count: int = 12) -> List[str]:
        mode = str(mode or "study").strip().lower()
        requested = max(1, min(int(count), len(self.questions)))
        pool = list(self.questions)
        if mode == "families":
            pool = [item for item in pool if item["question_type"] in {"identify_root", "word_family"}]
        elif mode == "meanings":
            pool = [item for item in pool if item["question_type"] in {"root_to_meaning", "meaning_to_root"}]

        rng = random.Random(f"{date.today().isoformat()}:{mode}:{len(progress)}")
        rng.shuffle(pool)
        pool.sort(key=lambda item: self._priority(item, progress, mode))
        return [item["id"] for item in pool[:requested]]

    @staticmethod
    def _priority(question: Dict, progress: Dict[str, Dict], mode: str) -> tuple:
        stats = progress.get(question["id"], {})
        attempts = int(stats.get("attempts", 0))
        wrong = int(stats.get("wrong", 0))
        correct = int(stats.get("correct", 0))
        last_correct = bool(stats.get("last_correct", False))
        weak = attempts > 0 and (wrong >= correct or not last_correct)
        if mode == "weak":
            return (0 if weak else 1, -wrong, attempts, question["root_id"], question["question_type"])
        return (0 if attempts == 0 else 1, 0 if weak else 1, -wrong, attempts, question["root_id"], question["question_type"])

    def diagnostics(self, progress: Dict[str, Dict]) -> Dict:
        root_rows = []
        statuses = Counter()
        attempts = correct = wrong = 0
        for root in self.roots:
            question_ids = [question["id"] for question in self.questions if question["root_id"] == root["id"]]
            root_stats = [progress.get(question_id, {}) for question_id in question_ids]
            root_attempts = sum(int(stats.get("attempts", 0)) for stats in root_stats)
            root_correct = sum(int(stats.get("correct", 0)) for stats in root_stats)
            root_wrong = sum(int(stats.get("wrong", 0)) for stats in root_stats)
            mastery = max(-5, min(10, root_correct - (2 * root_wrong)))
            if root_attempts == 0:
                status = "new"
            elif mastery < 0 or root_wrong >= root_correct:
                status = "weak"
            elif root_correct >= len(ROOT_QUESTION_TYPES) and root_wrong == 0:
                status = "mastered"
            elif root_correct >= 2:
                status = "review"
            else:
                status = "learning"
            statuses[status] += 1
            attempts += root_attempts
            correct += root_correct
            wrong += root_wrong
            root_rows.append(
                {
                    "root_id": root["id"],
                    "root": root["canonical_root"],
                    "meaning": root["meaning"],
                    "unit": root["unit"],
                    "attempts": root_attempts,
                    "correct": root_correct,
                    "wrong": root_wrong,
                    "mastery": mastery,
                    "status": status,
                }
            )
        root_rows.sort(key=lambda item: (item["status"] != "weak", item["status"] != "new", item["mastery"], item["root"]))
        return {
            "root_count": len(self.roots),
            "question_count": len(self.questions),
            "attempts": attempts,
            "correct": correct,
            "wrong": wrong,
            "accuracy": round(correct / attempts * 100) if attempts else 0,
            "statuses": dict(statuses),
            "roots": root_rows,
        }

    def summary(self) -> Dict:
        return {
            "curated_root_groups": len(self.roots),
            "question_count": len(self.questions),
            "units": sorted({root["unit"] for root in self.roots}),
            "linked_words": sum(len(root["linked_words"]) for root in self.roots),
            "practice_notice": (
                "Unit 1 roots are curated as original study records. Root results are stored "
                "as a separate roots activity module and do not change Word Game mastery."
            ),
        }
