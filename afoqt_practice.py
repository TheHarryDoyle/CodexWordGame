import json
import random
from collections import Counter
from typing import Dict, List

from settings import (
    AFOQT_VERBAL_ANALOGIES_FILE,
    VOCAB_ANALOGY_CANDIDATES_FILE,
)


AFOQT_VERBAL_ANALOGIES_QUESTION_COUNT = 25
AFOQT_VERBAL_ANALOGIES_SECONDS = 8 * 60
CHOICE_LETTERS = "ABCDE"
OFFICIAL_PREP_MATERIALS_URL = "https://access.afpc.af.mil/pcsmdmz/AFOQTPrepMaterials.html"

CONFUSION_EXPLANATIONS = {
    ("tool_user", "worker_workplace"): "You matched a worker with a workplace, but the stem asks for a tool and the person who uses it.",
    ("creator_product", "worker_workplace"): "You matched a person with an associated workplace, but the stem asks for a creator and the thing created.",
    ("degree", "cause_effect"): "You matched a cause with its result, but the stem asks for a weaker thing followed by a stronger degree of the same thing.",
    ("young_to_adult", "part_whole"): "You matched a part with its whole, but the stem asks for an immature form followed by its mature form.",
    ("item_container", "category_member"): "You matched a category with one of its members, but the stem asks for contents followed by their container.",
    ("part_whole", "category_member"): "You matched a category with an example, but the stem asks for a component followed by the whole containing it.",
    ("category_member", "part_whole"): "You matched a part with its whole, but the stem asks for a category followed by one of its members.",
    ("synonym", "cause_effect"): "You matched a cause with its result, but the stem asks for two words with the same meaning.",
    ("synonym", "antonym"): "You chose an opposite-meaning relationship, but the stem words have the same meaning.",
    ("antonym", "synonym"): "You chose a same-meaning relationship, but the stem words have opposite meanings.",
}

RELATIONSHIP_RECOGNITION_CHOICES = (
    ("synonym", "Synonym"),
    ("antonym", "Antonym"),
    ("cause_effect", "Cause / effect"),
    ("part_whole", "Part / whole"),
    ("tool_user", "Tool / user"),
    ("creator_product", "Creator / creation"),
    ("item_container", "Container / content"),
    ("category_member", "Category / member"),
    ("young_to_adult", "Immature / mature"),
    ("degree", "Degree / intensity"),
    ("worker_workplace", "Worker / workplace"),
    ("other", "Other"),
)
RECOGNITION_LABELS = dict(RELATIONSHIP_RECOGNITION_CHOICES)
DIRECT_RECOGNITION_TYPES = set(RECOGNITION_LABELS) - {"other"}


class AfoqtVerbalAnalogiesBank:
    """Loads and checks the hub's original AFOQT-style analogy items."""

    def __init__(
        self,
        path: str = AFOQT_VERBAL_ANALOGIES_FILE,
        candidate_path: str = VOCAB_ANALOGY_CANDIDATES_FILE,
    ):
        self.path = path
        self.candidate_path = candidate_path
        self.questions: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.relationships: Dict[str, Dict] = {}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                core_data = json.load(file)
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"AFOQT Verbal Analogies data is missing: {self.path}."
            ) from exc
        if not isinstance(core_data, list) or not core_data:
            raise ValueError("AFOQT Verbal Analogies data must be a non-empty JSON list.")
        data = core_data

        required = {
            "id",
            "prompt",
            "choices",
            "correct_choice",
            "relationship",
            "relation_type",
            "relation_label",
            "relation_template",
            "relation_direction",
            "choice_relationships",
            "choice_relationship_labels",
            "confusion_diagnoses",
            "pair_terms",
            "covered_vocab_words",
            "vocab_credit_eligibility",
            "vocab_terms",
            "explanation",
            "difficulty",
            "source_type",
        }
        prompts = set()
        correct_pairs = set()
        for question in data:
            missing = required.difference(question)
            if missing:
                raise ValueError(f"AFOQT analogy is missing fields: {sorted(missing)}")
            question_id = str(question["id"])
            if question_id in self.by_id:
                raise ValueError(f"Duplicate AFOQT analogy id: {question_id}")
            prompt_key = self.normalize_text(question["prompt"])
            if prompt_key in prompts:
                raise ValueError(f"Duplicate AFOQT analogy prompt: {question['prompt']}")
            prompts.add(prompt_key)

            choices = question["choices"]
            if not isinstance(choices, dict) or set(choices) != set(CHOICE_LETTERS):
                raise ValueError(f"AFOQT analogy {question_id} must have choices A-E.")
            normalized_choices = [self.normalize_text(choices[letter]) for letter in CHOICE_LETTERS]
            if any(not choice for choice in normalized_choices) or len(set(normalized_choices)) != 5:
                raise ValueError(f"AFOQT analogy {question_id} has blank or duplicate choices.")
            correct_choice = str(question["correct_choice"]).upper()
            if correct_choice not in CHOICE_LETTERS:
                raise ValueError(f"AFOQT analogy {question_id} has an invalid answer key.")
            correct_pair = self.normalize_text(choices[correct_choice])
            if correct_pair in correct_pairs:
                raise ValueError(f"Duplicate AFOQT analogy correct pair: {choices[correct_choice]}")
            correct_pairs.add(correct_pair)
            if not str(question["explanation"]).strip():
                raise ValueError(f"AFOQT analogy {question_id} needs an explanation.")
            if question["relation_type"] != question["relationship"]:
                raise ValueError(f"AFOQT analogy {question_id} has inconsistent relationship metadata.")
            choice_relationships = question["choice_relationships"]
            if not isinstance(choice_relationships, dict) or set(choice_relationships) != set(CHOICE_LETTERS):
                raise ValueError(f"AFOQT analogy {question_id} needs relationship metadata for A-E.")
            if choice_relationships[correct_choice] != question["relation_type"]:
                raise ValueError(f"AFOQT analogy {question_id} has an incorrect relationship key.")
            if any(
                relationship == question["relation_type"]
                for letter, relationship in choice_relationships.items()
                if letter != correct_choice
            ):
                raise ValueError(f"AFOQT analogy {question_id} has a competing distractor relationship.")
            if set(question["choice_relationship_labels"]) != set(CHOICE_LETTERS):
                raise ValueError(f"AFOQT analogy {question_id} needs distractor relationship labels.")
            wrong_letters = set(CHOICE_LETTERS) - {correct_choice}
            if set(question["confusion_diagnoses"]) != wrong_letters:
                raise ValueError(f"AFOQT analogy {question_id} needs confusion diagnosis support.")
            if not str(question["relation_template"]).strip():
                raise ValueError(f"AFOQT analogy {question_id} needs a relationship template.")
            pair_terms = question["pair_terms"]
            if len(pair_terms.get("prompt", [])) != 2 or set(pair_terms.get("choices", {})) != set(CHOICE_LETTERS):
                raise ValueError(f"AFOQT analogy {question_id} needs pair-term metadata.")
            eligibility = question["vocab_credit_eligibility"]
            if not isinstance(eligibility, list):
                raise ValueError(f"AFOQT analogy {question_id} needs vocabulary-credit metadata.")
            if question["covered_vocab_words"] != eligibility:
                raise ValueError(f"AFOQT analogy {question_id} has inconsistent coverage metadata.")
            if question["source_type"] == "vocab_verified" and len(eligibility) < 2:
                raise ValueError(f"AFOQT analogy {question_id} must credit at least two deck words.")
            self.relationships.setdefault(
                question["relation_type"],
                {
                    "label": question["relation_label"],
                    "template": question["relation_template"],
                    "direction": question["relation_direction"],
                },
            )

            self.questions.append(question)
            self.by_id[question_id] = question

        if len(self.questions) < AFOQT_VERBAL_ANALOGIES_QUESTION_COUNT:
            raise ValueError("The AFOQT analogy bank cannot supply one official-length section.")
        balance_questions = self.questions
        answer_counts = Counter(item["correct_choice"] for item in balance_questions)
        if max(answer_counts.values()) - min(answer_counts.values()) > 1:
            raise ValueError("AFOQT analogy answer positions are not balanced.")

    def public_questions(self) -> List[Dict]:
        return [
            {
                "id": question["id"],
                "prompt": question["prompt"],
                "choices": question["choices"],
                "difficulty": question["difficulty"],
                "vocab_credit_count": len(question["vocab_credit_eligibility"]),
                "stem_pair": question["pair_terms"]["prompt"],
                "synonym_antonym_eligible": question["relation_type"] in {"synonym", "antonym"},
                "source_type": question["source_type"],
                "official": question["source_type"] == "official_legacy",
            }
            for question in self.questions
        ]

    def section_format(self) -> Dict:
        return {
            "question_count": AFOQT_VERBAL_ANALOGIES_QUESTION_COUNT,
            "seconds": AFOQT_VERBAL_ANALOGIES_SECONDS,
            "minutes": AFOQT_VERBAL_ANALOGIES_SECONDS // 60,
            "choice_count": len(CHOICE_LETTERS),
            "bank_size": len(self.questions),
            "official_question_count": 0,
            "official_prep_materials_url": OFFICIAL_PREP_MATERIALS_URL,
            "practice_notice": (
                "The 250 items are original, unofficial AFOQT-style practice. "
                "Source-locked sample material is not included in this public snapshot."
            ),
        }

    def official_question_ids(self) -> List[str]:
        return []

    def candidate_summary(self) -> Dict:
        try:
            with open(self.candidate_path, "r", encoding="utf-8") as file:
                candidates = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return {
                "candidate_records": 0,
                "verified_candidates": 0,
                "candidate_coverage": 0,
                "verified_coverage": 0,
                "uncovered_words": 0,
                "rejected_candidates": 0,
                "candidate_synonym_coverage": 0,
                "candidate_antonym_coverage": 0,
            }
        candidate_covered = {
            word
            for candidate in candidates
            if candidate.get("audit_status") != "rejected"
            for word in candidate.get("covered_vocab_words", [])
        }
        verified_covered = {
            word
            for candidate in candidates
            if candidate.get("audit_status") == "verified"
            for word in candidate.get("covered_vocab_words", [])
        }
        relation_covered = {
            relation_type: {
                word
                for candidate in candidates
                if candidate.get("audit_status") != "rejected"
                and candidate.get("relation_type") == relation_type
                for word in candidate.get("covered_vocab_words", [])
            }
            for relation_type in ("synonym", "antonym")
        }
        rejected = sum(1 for candidate in candidates if candidate.get("audit_status") == "rejected")
        return {
            "candidate_records": len(candidates),
            "verified_candidates": sum(1 for candidate in candidates if candidate.get("audit_status") == "verified"),
            "candidate_coverage": len(candidate_covered),
            "verified_coverage": len(verified_covered),
            "uncovered_words": max(0, len(candidates) - len(candidate_covered)),
            "rejected_candidates": rejected,
            "candidate_synonym_coverage": len(relation_covered["synonym"]),
            "candidate_antonym_coverage": len(relation_covered["antonym"]),
        }

    def targeted_question_ids(
        self,
        diagnostics: Dict,
        custom_vocab: List[Dict],
        progress: Dict,
        relationship_diagnostics: Dict = None,
        vocab_progress: Dict = None,
        count: int = 10,
    ) -> List[str]:
        """Build a varied drill from weak relationships and explicit custom terms."""
        count = max(1, min(int(count), len(self.questions)))
        relationship_diagnostics = relationship_diagnostics or {}
        vocab_progress = vocab_progress or {}
        combined_confusions = list(diagnostics.get("confusions", [])) + list(
            relationship_diagnostics.get("confusions", [])
        )
        contrast_confusion = any(
            {
                item.get("correct_relation"),
                item.get("selected_relation"),
            } == {"synonym", "antonym"}
            and item.get("count", 0) > 0
            for item in combined_confusions
        )
        confused_relationships = [
            item.get("correct_relation")
            for item in sorted(combined_confusions, key=lambda item: -int(item.get("count", 0)))
            if item.get("correct_relation")
        ]
        diagnostic_relationships = [
            item["relation_type"]
            for item in diagnostics.get("by_relationship", [])
            if item.get("wrong", 0) > 0
        ]
        weak_relationships = list(
            dict.fromkeys(confused_relationships + diagnostic_relationships)
        )[:3]
        custom_words = {
            str(item.get("word", "")).strip().lower()
            for item in custom_vocab
            if str(item.get("word", "")).strip()
        }
        weak_pool = [
            question
            for question in self.questions
            if question["relation_type"] in weak_relationships
        ]
        unknown_pool = [
            question
            for question in self.questions
            if custom_words.intersection(self.question_vocab_words(question))
        ]
        contrast_pool = [
            question
            for question in self.questions
            if question["relation_type"] in {"synonym", "antonym"}
        ]
        deck_pool = [question for question in self.questions if question["vocab_credit_eligibility"]]
        per_word = vocab_progress.get("per_word", {})
        priority_statuses = {"review", "weak", "leech"}
        selected: List[Dict] = []
        selected_ids = set()

        def add_from(pool: List[Dict], limit: int) -> None:
            candidates = [item for item in pool if item["id"] not in selected_ids]
            random.shuffle(candidates)
            candidates.sort(
                key=lambda item: (
                    -sum(
                        1
                        for word in item.get("vocab_credit_eligibility", [])
                        if per_word.get(word, {}).get("status") in priority_statuses
                        or word in custom_words
                    ),
                    int(progress.get(item["id"], {}).get("attempts", 0)),
                )
            )
            for item in candidates[:limit]:
                selected.append(item)
                selected_ids.add(item["id"])

        if contrast_confusion:
            add_from(weak_pool, round(count * 0.4))
            add_from(contrast_pool, round(count * 0.3))
            add_from(deck_pool, round(count * 0.2))
        else:
            add_from(weak_pool, round(count * 0.5))
            add_from(unknown_pool, round(count * 0.25))
        add_from(self.questions, count - len(selected))
        return [item["id"] for item in selected[:count]]

    def get(self, question_id: str) -> Dict:
        question = self.by_id.get(str(question_id))
        if not question:
            raise KeyError(f"Unknown AFOQT Verbal Analogies question: {question_id}")
        return question

    def check(self, question_id: str, choice: str) -> bool:
        question = self.get(question_id)
        return str(choice).strip().upper() == question["correct_choice"]

    def vocab_term(self, question_id: str, word: str) -> Dict:
        question = self.get(question_id)
        target = str(word).strip().lower()
        vocab = question.get("vocab_terms", {})
        terms = list(vocab.get("prompt", []))
        for choice_terms in vocab.get("choices", {}).values():
            terms.extend(choice_terms)
        for term in terms:
            if str(term.get("word", "")).strip().lower() == target:
                return term
        raise KeyError(f"Unknown analogy vocabulary term: {word}")

    @staticmethod
    def question_vocab_words(question: Dict) -> set:
        vocab = question.get("vocab_terms", {})
        terms = list(vocab.get("prompt", []))
        for choice_terms in vocab.get("choices", {}).values():
            terms.extend(choice_terms)
        return {
            str(term.get("word", "")).strip().lower()
            for term in terms
            if str(term.get("word", "")).strip()
        }

    def feedback(self, question: Dict, selected_choice: str) -> Dict:
        correct_choice = question["correct_choice"]
        selected_choice = str(selected_choice).strip().upper()
        selected_relationship = question["choice_relationships"][selected_choice]
        selected_meta = self.relationships.get(
            selected_relationship,
            {
                "label": question["choice_relationship_labels"][selected_choice],
                "template": question["choice_relationship_labels"][selected_choice].lower(),
                "direction": "forward",
            },
        )
        correct = selected_choice == correct_choice
        confusion_type = "" if correct else f"{question['relation_type']}_confused_with_{selected_relationship}"
        diagnosis = "" if correct else CONFUSION_EXPLANATIONS.get(
            (question["relation_type"], selected_relationship),
            question.get("confusion_diagnoses", {}).get(
                selected_choice,
                (
                    f"You matched {selected_meta['template']}, but the stem asks for "
                    f"{question['relation_template']}."
                ),
            ),
        )
        return {
            "question_id": question["id"],
            "correct_choice": correct_choice,
            "correct_answer": question["choices"][correct_choice],
            "relationship": question["relationship"],
            "relation_type": question["relation_type"],
            "relation_label": question["relation_label"],
            "relation_template": question["relation_template"],
            "relation_direction": question["relation_direction"],
            "selected_relation_type": selected_relationship,
            "selected_relation_label": selected_meta["label"],
            "selected_relation_template": selected_meta["template"],
            "confusion_type": confusion_type,
            "diagnosis": diagnosis,
            "vocab_terms": self.feedback_vocab_terms(question, selected_choice),
            "explanation": question["explanation"],
        }

    @staticmethod
    def recognition_category(relation_type: str) -> str:
        return relation_type if relation_type in DIRECT_RECOGNITION_TYPES else "other"

    @staticmethod
    def relationship_choices() -> List[Dict]:
        return [
            {"value": value, "label": label}
            for value, label in RELATIONSHIP_RECOGNITION_CHOICES
        ]

    def relationship_feedback(self, question: Dict, selected_relationship: str) -> Dict:
        selected_relationship = str(selected_relationship).strip().lower()
        if selected_relationship not in RECOGNITION_LABELS:
            raise ValueError("Choose one available relationship type.")
        relation_type = question["relation_type"]
        expected = self.recognition_category(relation_type)
        correct = selected_relationship == expected
        left, right = question["pair_terms"]["prompt"]
        if relation_type == "synonym":
            relation_sentence = f"{left} means {right}."
        elif relation_type == "antonym":
            relation_sentence = f"{left} contrasts with {right}."
        else:
            relation_sentence = f"{left} to {right} follows: {question['relation_template']}."
        confusion_type = "" if correct else f"{relation_type}_confused_with_{selected_relationship}"
        diagnosis = "" if correct else CONFUSION_EXPLANATIONS.get(
            (relation_type, selected_relationship),
            (
                f"You chose {RECOGNITION_LABELS[selected_relationship]}, but the pair follows "
                f"{question['relation_label']}: {question['relation_template']}."
            ),
        )
        return {
            "question_id": question["id"],
            "correct": correct,
            "relation_type": relation_type,
            "relation_label": question["relation_label"],
            "relation_template": question["relation_template"],
            "recognition_category": expected,
            "selected_relation_type": selected_relationship,
            "selected_relation_label": RECOGNITION_LABELS[selected_relationship],
            "confusion_type": confusion_type,
            "diagnosis": diagnosis,
            "source_words": [left, right],
            "pair_definitions": self.relationship_pair_definitions(question),
            "vocab_terms": list(question.get("vocab_terms", {}).get("prompt", [])),
            "feedback_text": f"Correct: {question['relation_label'].lower()} - {relation_sentence}" if correct else (
                f"Wrong. Correct relationship: {question['relation_label'].lower()} - {relation_sentence}"
            ),
        }

    @staticmethod
    def relationship_pair_definitions(question: Dict) -> List[Dict]:
        prompt_terms = {
            str(term.get("word", "")).strip().casefold(): term
            for term in question.get("vocab_terms", {}).get("prompt", [])
            if str(term.get("word", "")).strip()
        }
        known_term = next(iter(prompt_terms.values()), None)
        results = []
        for word in question.get("pair_terms", {}).get("prompt", []):
            key = str(word).strip().casefold()
            term = prompt_terms.get(key)
            if term:
                definition = term.get("definition", "")
                in_word_game = True
            elif known_term and question["relation_type"] == "synonym":
                definition = (
                    f"a synonym of {known_term['word']}; "
                    f"{known_term['word']} means {known_term['definition']}"
                )
                in_word_game = False
            elif known_term and question["relation_type"] == "antonym":
                definition = (
                    f"an antonym of {known_term['word']}; it contrasts with "
                    f"{known_term['definition']}"
                )
                in_word_game = False
            else:
                definition = f"used here in this relationship: {question['relation_template']}"
                in_word_game = False
            results.append(
                {
                    "word": str(word),
                    "definition": str(definition),
                    "in_word_game": in_word_game,
                }
            )
        return results

    @staticmethod
    def feedback_vocab_terms(question: Dict, selected_choice: str) -> List[Dict]:
        vocab = question.get("vocab_terms", {})
        terms = list(vocab.get("prompt", []))
        choices = vocab.get("choices", {})
        terms.extend(choices.get(selected_choice, []))
        terms.extend(choices.get(question["correct_choice"], []))
        unique = {}
        for term in terms:
            word = str(term.get("word", "")).strip().lower()
            if word:
                unique[word] = term
        return list(unique.values())

    @staticmethod
    def normalize_text(value) -> str:
        return " ".join(str(value).strip().casefold().split())
