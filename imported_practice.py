import json
import random
from pathlib import Path


SECTION_CONFIG = {
    "gre_verbal": {
        "module": "gre",
        "section": "text_completion",
        "source_bank": "gre_mixed",
        "question_type": "text_completion",
        "label": "GRE Text Completion Practice",
        "warning": "Optional locally supplied practice content.",
        "route": "/gre/text-completion",
        "endpoint": "/api/gre/text-completion/questions",
        "timed_count": 20,
        "timed_minutes": 30,
        "timed_label": "30-minute source set",
    },
    "gre_quant": {
        "module": "gre",
        "section": "quant_foundations",
        "source_bank": "gre_mixed",
        "question_type": "quant_single_choice",
        "label": "GRE Quant Practice",
        "warning": "Optional locally supplied practice content.",
        "route": "/gre/quant",
        "endpoint": "/api/gre/quant/questions",
        "timed_count": 20,
        "timed_minutes": 35,
        "timed_label": "35-minute source set",
    },
    "gre_writing": {
        "module": "gre",
        "section": "analytical_writing",
        "source_bank": "gre_mixed",
        "question_type": "analytical_writing",
        "label": "GRE Analyze an Issue Practice",
        "warning": "Optional locally supplied prompts; essays are not automatically scored.",
        "route": "/gre/writing",
        "endpoint": "/api/gre/writing/prompts",
    },
    "aws_devops_professional": {
        "module": "certifications",
        "section": "aws_devops_professional",
        "source_bank": "aws_devops_professional",
        "question_type": "aws_devops_professional",
        "label": "AWS DevOps Engineer Professional",
        "warning": "Optional locally supplied practice content.",
        "route": "/certifications/aws-devops",
        "endpoint": "/api/imported-practice/questions/aws_devops_professional",
        "timed_count": 20,
        "timed_minutes": 30,
        "timed_label": "30-minute sprint",
        "review_card_count": 12,
    },
    "terraform_associate": {
        "module": "certifications",
        "section": "terraform_associate",
        "source_bank": "terraform_associate",
        "question_type": "terraform_associate",
        "label": "Terraform Associate",
        "warning": "Optional locally supplied practice content.",
        "route": "/certifications/terraform",
        "endpoint": "/api/imported-practice/questions/terraform_associate",
        "timed_count": 20,
        "timed_minutes": 30,
        "timed_label": "30-minute sprint",
        "review_card_count": 12,
    },
    "pmp_legacy": {
        "module": "certifications",
        "section": "pmp_legacy",
        "source_bank": "pmp_legacy",
        "question_type": "pmp_legacy",
        "label": "PMP Legacy Process Practice",
        "warning": "Optional locally supplied practice content.",
        "route": "/certifications/pmp",
        "endpoint": "/api/imported-practice/questions/pmp_legacy",
        "timed_count": 20,
        "timed_minutes": 30,
        "timed_label": "30-minute sprint",
        "review_card_count": 12,
    },
}


class ImportedPracticeBank:
    """Validated loader for user-provided GRE and certification practice banks."""

    def __init__(self, gre_path, certification_path, vocab_bank=None):
        self.vocab_bank = vocab_bank
        self.questions = []
        self.by_id = {}
        self.loaded_paths = []
        self._load_file(gre_path)
        self._load_file(certification_path)
        self._validate()

    def _load_file(self, path):
        source_path = Path(path)
        if not source_path.is_file():
            return False
        payload = json.loads(source_path.read_text(encoding="utf-8"))
        self.loaded_paths.append(str(source_path))
        for question in payload.get("questions", []):
            if not question.get("active"):
                continue
            item = dict(question)
            item["choices"] = [dict(choice) for choice in question.get("choices", [])]
            item["correct_answers"] = [str(value).upper() for value in question.get("correct_answers", [])]
            item["linked_vocab_words"] = self._linked_vocab_words(item)
            self.questions.append(item)
        return True

    def _linked_vocab_words(self, question):
        if not self.vocab_bank or question.get("question_type") != "text_completion":
            return []
        linked = []
        for choice in question.get("choices", []):
            word = str(choice.get("text", "")).strip().lower()
            entry = self.vocab_bank.get(word)
            if entry and entry.word not in linked:
                linked.append(entry.word)
        return linked

    def _validate(self):
        seen = set()
        for question in self.questions:
            question_id = str(question.get("id", ""))
            if not question_id or question_id in seen:
                raise ValueError(f"Duplicate or blank imported practice ID: {question_id}")
            seen.add(question_id)
            labels = [choice.get("label") for choice in question.get("choices", [])]
            if question.get("question_type") == "analytical_writing":
                if labels or question.get("correct_answers"):
                    raise ValueError(f"Writing prompt must not have an answer key: {question_id}")
                self.by_id[question_id] = question
                continue
            if len(labels) not in {4, 5} or len(set(labels)) != len(labels):
                raise ValueError(f"Invalid answer choices for imported practice question: {question_id}")
            answers = question.get("correct_answers", [])
            if not answers or any(answer not in labels for answer in answers):
                raise ValueError(f"Invalid answer key for imported practice question: {question_id}")
            self.by_id[question_id] = question

    def get(self, question_id):
        question = self.by_id.get(str(question_id or ""))
        if not question:
            raise KeyError("Unknown imported practice question.")
        return question

    def section_questions(self, section_key):
        config = SECTION_CONFIG.get(section_key)
        if not config:
            raise KeyError("Unknown practice section.")
        return [
            question
            for question in self.questions
            if question["source_bank"] == config["source_bank"]
            and question["question_type"] == config["question_type"]
        ]

    def public_question(self, question):
        return {
            "id": question["id"],
            "source_bank": question["source_bank"],
            "question_type": question["question_type"],
            "prompt": question["prompt"],
            "choices": [dict(choice) for choice in question["choices"]],
            "selection_type": "multiple" if len(question["correct_answers"]) > 1 else "single",
            "linked_vocab_words": list(question.get("linked_vocab_words", [])),
            "release_tier": question.get("release_tier", "screened_source_bank"),
        }

    def section_payload(self, section_key, progress, latest_details=None):
        config = dict(SECTION_CONFIG[section_key])
        questions = self.section_questions(section_key)
        foundation = [
            question for question in questions
            if question.get("release_tier") == "audited_foundation"
        ]
        study_count = int(config.get("study_count", 20))
        weak_count = int(config.get("weak_count", 20))
        foundation_count = int(config.get("foundation_run_count", 20))
        timed_count = int(config.get("timed_count", 0))
        available = bool(questions)
        warning = (
            config["warning"]
            if available
            else "This optional local practice bank is not included in the public review snapshot."
        )
        return {
            "key": section_key,
            "label": config["label"],
            "warning": warning,
            "available": available,
            "unavailable_reason": "" if available else warning,
            "module": config["module"],
            "section": config["section"],
            "route": config.get("route", ""),
            "endpoint": config.get("endpoint", ""),
            "question_count": len(questions),
            "foundation_count": len(foundation),
            "questions": [self.public_question(question) for question in questions],
            "foundation_question_ids": self.select_ids(foundation, progress, "study", foundation_count),
            "study_question_ids": self.select_ids(questions, progress, "study", study_count),
            "weak_question_ids": self.select_ids(questions, progress, "weak", weak_count),
            "timed_question_ids": (
                self.select_ids(questions, progress, "timed", timed_count)
                if timed_count
                else []
            ),
            "review_question_ids": self.select_ids(questions, progress, "review", weak_count),
            "progress": {
                question["id"]: progress[question["id"]]
                for question in questions
                if question["id"] in progress
            },
            "diagnostics": self.diagnostics(questions, progress),
            "section_format": {
                "study_question_count": study_count,
                "repair_question_count": weak_count,
                "timed_question_count": timed_count,
                "timed_minutes": int(config.get("timed_minutes", 0)),
                "timed_label": config.get("timed_label", ""),
            },
            "review_cards": self.review_cards(
                section_key,
                progress,
                latest_details or {},
                int(config.get("review_card_count", 0)),
            ),
        }

    def writing_payload(self):
        questions = self.section_questions("gre_writing")
        available = bool(questions)
        warning = (
            SECTION_CONFIG["gre_writing"]["warning"]
            if available
            else "This optional local prompt bank is not included in the public review snapshot."
        )
        return {
            "key": "gre_writing",
            "label": SECTION_CONFIG["gre_writing"]["label"],
            "warning": warning,
            "available": available,
            "unavailable_reason": "" if available else warning,
            "question_count": len(questions),
            "prompts": [
                {
                    "id": question["id"],
                    "prompt": question["prompt"],
                    "guidance": question.get("explanation", ""),
                }
                for question in questions
            ],
        }

    @staticmethod
    def select_ids(questions, progress, mode, count):
        unseen = [question for question in questions if question["id"] not in progress]
        weak = [
            question
            for question in questions
            if question["id"] in progress
            and (
                not progress[question["id"]].get("last_correct")
                or progress[question["id"]].get("wrong", 0) >= progress[question["id"]].get("correct", 0)
            )
        ]
        unresolved = [
            question
            for question in questions
            if question["id"] in progress
            and int(progress[question["id"]].get("wrong", 0)) > 0
            and not progress[question["id"]].get("last_correct")
        ]
        reviewed = [question for question in questions if question not in unseen and question not in weak]
        random.shuffle(unseen)
        random.shuffle(weak)
        random.shuffle(unresolved)
        random.shuffle(reviewed)
        if mode == "review":
            ordered = unresolved
        elif mode in {"weak", "timed"}:
            ordered = weak + unseen + reviewed
        else:
            ordered = unseen + weak + reviewed
        return [question["id"] for question in ordered[: min(count, len(ordered))]]

    @staticmethod
    def diagnostics(questions, progress):
        ids = {question["id"] for question in questions}
        values = [stats for question_id, stats in progress.items() if question_id in ids]
        attempts = sum(int(stats.get("attempts", 0)) for stats in values)
        correct = sum(int(stats.get("correct", 0)) for stats in values)
        wrong = sum(int(stats.get("wrong", 0)) for stats in values)
        return {
            "encountered": len(values),
            "currently_correct": sum(bool(stats.get("last_correct")) for stats in values),
            "needs_review": sum(
                bool(stats.get("wrong", 0)) and not bool(stats.get("last_correct"))
                for stats in values
            ),
            "ever_missed": sum(bool(stats.get("wrong", 0)) for stats in values),
            "unseen": len(ids) - len(values),
            "attempts": attempts,
            "correct": correct,
            "wrong": wrong,
            "unresolved": sum(
                1
                for stats in values
                if int(stats.get("wrong", 0)) > 0 and not stats.get("last_correct")
            ),
            "accuracy": round(correct / attempts * 100) if attempts else 0,
        }

    def review_cards(self, section_key, progress, latest_details, count):
        if count <= 0:
            return []
        questions = self.section_questions(section_key)
        cards = []
        for question in questions:
            stats = progress.get(question["id"])
            if not stats or int(stats.get("wrong", 0)) <= 0:
                continue
            details = latest_details.get(question["id"], {})
            selected = details.get("selected_answers", [])
            if isinstance(selected, str):
                selected = [selected]
            selected = [str(value).upper() for value in selected if str(value).strip()]
            answer_lookup = {choice["label"]: choice["text"] for choice in question["choices"]}
            cards.append(
                {
                    **self.public_question(question),
                    **self.feedback(question),
                    "progress": dict(stats),
                    "selected_answers": selected,
                    "selected_answer_text": "; ".join(
                        answer_lookup.get(label, label) for label in selected
                    ),
                    "last_correct": bool(details.get("last_correct", stats.get("last_correct"))),
                    "last_mode": details.get("mode", ""),
                    "last_attempt_at": details.get("occurred_at", ""),
                    "last_response_seconds": details.get("response_seconds", 0),
                }
            )
        cards.sort(
            key=lambda item: (
                item["last_correct"],
                -int(item["progress"].get("wrong", 0)),
                -int(item["progress"].get("attempts", 0)),
                item["id"],
            )
        )
        return cards[:count]

    @staticmethod
    def check(question, selected_answers):
        selected = sorted(set(str(value).upper() for value in selected_answers))
        return selected == sorted(question["correct_answers"])

    @staticmethod
    def feedback(question):
        answer_lookup = {choice["label"]: choice["text"] for choice in question["choices"]}
        return {
            "correct_answers": list(question["correct_answers"]),
            "correct_answer_text": "; ".join(
                answer_lookup[label] for label in question["correct_answers"]
            ),
            "explanation": question.get("explanation", "") or "The source provided no explanation.",
            "linked_vocab_words": list(question.get("linked_vocab_words", [])),
        }
