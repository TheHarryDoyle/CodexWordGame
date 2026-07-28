import json
import tempfile
import unittest
from pathlib import Path

from imported_practice import ImportedPracticeBank, SECTION_CONFIG


def question(
    question_id,
    source_bank,
    question_type,
    *,
    correct_answers=("A",),
    choices=None,
    release_tier="screened_source_bank",
):
    if choices is None:
        choices = [
            {"label": "A", "text": "alpha"},
            {"label": "B", "text": "bravo"},
            {"label": "C", "text": "charlie"},
            {"label": "D", "text": "delta"},
        ]
    return {
        "id": question_id,
        "active": True,
        "source_bank": source_bank,
        "question_type": question_type,
        "prompt": f"Prompt for {question_id}",
        "choices": choices,
        "correct_answers": list(correct_answers),
        "explanation": f"Explanation for {question_id}",
        "release_tier": release_tier,
    }


class ImportedPracticeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.gre_path = root / "gre.json"
        self.cert_path = root / "cert.json"
        self.gre_path.write_text(
            json.dumps(
                {
                    "questions": [
                        question(
                            "gre-verbal-1",
                            "gre_mixed",
                            "text_completion",
                            release_tier="audited_foundation",
                        ),
                        question("gre-quant-1", "gre_mixed", "quant_single_choice"),
                        question(
                            "gre-writing-1",
                            "gre_mixed",
                            "analytical_writing",
                            choices=[],
                            correct_answers=(),
                        ),
                    ]
                }
            ),
            encoding="utf-8",
        )
        self.cert_path.write_text(
            json.dumps(
                {
                    "questions": [
                        question(
                            "terraform-1",
                            "terraform_associate",
                            "terraform_associate",
                            correct_answers=("A", "C"),
                        ),
                        question(
                            "aws-1",
                            "aws_devops_professional",
                            "aws_devops_professional",
                        ),
                        question("pmp-1", "pmp_legacy", "pmp_legacy"),
                    ]
                }
            ),
            encoding="utf-8",
        )
        self.bank = ImportedPracticeBank(self.gre_path, self.cert_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_missing_optional_files_return_explicit_unavailable_payloads(self):
        root = Path(self.temp_dir.name)
        bank = ImportedPracticeBank(root / "missing-gre.json", root / "missing-cert.json")
        self.assertEqual(bank.questions, [])
        self.assertEqual(bank.loaded_paths, [])
        for section_key in SECTION_CONFIG:
            with self.subTest(section=section_key):
                payload = bank.section_payload(section_key, {})
                self.assertFalse(payload["available"])
                self.assertEqual(payload["question_count"], 0)
                self.assertEqual(payload["questions"], [])
                self.assertIn("not included", payload["unavailable_reason"])
        self.assertFalse(bank.writing_payload()["available"])

    def test_available_payload_hides_answer_keys_and_explanations(self):
        payload = self.bank.section_payload("gre_verbal", {})
        self.assertTrue(payload["available"])
        self.assertEqual(payload["question_count"], 1)
        self.assertEqual(payload["foundation_count"], 1)
        public = payload["questions"][0]
        self.assertNotIn("correct_answers", public)
        self.assertNotIn("explanation", public)
        self.assertEqual(public["selection_type"], "single")

    def test_multi_answer_questions_require_exact_selection(self):
        item = self.bank.get("terraform-1")
        self.assertTrue(self.bank.check(item, ["A", "C"]))
        self.assertTrue(self.bank.check(item, ["C", "A"]))
        self.assertFalse(self.bank.check(item, ["A"]))

    def test_writing_prompt_has_no_automatic_key(self):
        payload = self.bank.writing_payload()
        self.assertTrue(payload["available"])
        self.assertEqual(payload["question_count"], 1)
        self.assertNotIn("correct_answers", payload["prompts"][0])

    def test_review_cards_are_built_only_for_missed_items(self):
        progress = {
            "terraform-1": {
                "attempts": 1,
                "correct": 0,
                "wrong": 1,
                "last_correct": False,
            }
        }
        details = {
            "terraform-1": {
                "selected_answers": ["B"],
                "last_correct": False,
                "mode": "study",
                "occurred_at": "2026-07-27T12:00:00",
                "response_seconds": 4.5,
            }
        }
        payload = self.bank.section_payload("terraform_associate", progress, details)
        self.assertEqual(payload["diagnostics"]["needs_review"], 1)
        self.assertEqual(len(payload["review_cards"]), 1)
        card = payload["review_cards"][0]
        self.assertEqual(card["selected_answers"], ["B"])
        self.assertEqual(card["correct_answers"], ["A", "C"])
        self.assertIn("explanation", card)

    def test_one_missing_file_does_not_hide_the_other_optional_bank(self):
        root = Path(self.temp_dir.name)
        bank = ImportedPracticeBank(root / "missing.json", self.cert_path)
        self.assertFalse(bank.section_payload("gre_verbal", {})["available"])
        self.assertTrue(bank.section_payload("terraform_associate", {})["available"])


if __name__ == "__main__":
    unittest.main()
