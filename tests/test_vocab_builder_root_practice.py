import json
import unittest
from pathlib import Path

from vocab import VocabBank
from vocab_builder_roots import VocabularyBuilderRootBank


ROOT = Path(__file__).resolve().parent.parent


class VocabularyBuilderRootPracticeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.curated = json.loads((ROOT / "data" / "vocab_builder_roots.json").read_text(encoding="utf-8"))
        cls.vocab = VocabBank()
        cls.vocab.load()
        cls.bank = VocabularyBuilderRootBank(vocab_bank=cls.vocab)

    def test_curated_unit_one_roots_are_complete(self):
        self.assertEqual(self.curated["summary"]["curated_root_groups"], 8)
        for root in self.curated["roots"]:
            with self.subTest(root=root["id"]):
                self.assertEqual(root["curation_status"], "curated_original")
                self.assertEqual(root["unit"], 1)
                self.assertEqual(len(root["linked_words"]), 4)
                self.assertTrue(root["meaning"])
                self.assertTrue(root["memory_aid"])
                for word in root["linked_words"]:
                    self.assertIsNotNone(self.vocab.get(word))

    def test_root_questions_hide_answer_keys_and_have_unique_choices(self):
        self.assertEqual(len(self.bank.roots), 8)
        self.assertEqual(len(self.bank.questions), 32)
        public = self.bank.public_questions()
        for question in public:
            with self.subTest(question=question["id"]):
                self.assertNotIn("correct_choice", question)
                self.assertNotIn("correct_answer", question)
                choices = question["choices"]
                self.assertEqual([choice["label"] for choice in choices], list("ABCD"))
                self.assertEqual(len({choice["text"].casefold() for choice in choices}), 4)

    def test_check_feedback_selection_and_diagnostics_are_separate(self):
        question = self.bank.questions[0]
        self.assertTrue(self.bank.check(question["id"], question["correct_choice"]))
        feedback = self.bank.feedback(question, question["correct_choice"])
        self.assertEqual(feedback["root_id"], question["root_id"])
        self.assertEqual(feedback["correct_answer"], question["correct_answer"])
        self.assertTrue(feedback["linked_words"])

        progress = {
            question["id"]: {
                "attempts": 1,
                "correct": 1,
                "wrong": 0,
                "last_correct": True,
            }
        }
        selected = self.bank.select_question_ids("study", progress, 12)
        self.assertEqual(len(selected), 12)
        self.assertTrue(set(selected).issubset({item["id"] for item in self.bank.questions}))
        diagnostics = self.bank.diagnostics(progress)
        self.assertEqual(diagnostics["attempts"], 1)
        self.assertIn("roots", diagnostics)

    def test_curated_root_data_does_not_copy_book_entry_content(self):
        serialized = json.dumps(self.curated)
        for excluded_field in (
            "book_definition",
            "pronunciation",
            "example_sentence",
            "explanatory_paragraph",
            "quiz",
            "answer_key",
        ):
            self.assertNotIn(excluded_field, serialized)
        self.assertNotIn("source", self.curated)
        for root in self.curated["roots"]:
            self.assertFalse(any(field.startswith("source_") for field in root))


if __name__ == "__main__":
    unittest.main()
