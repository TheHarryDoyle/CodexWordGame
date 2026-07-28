import unittest
from collections import Counter

from afoqt_reading import (
    AFOQT_READING_QUESTION_COUNT,
    AFOQT_READING_SECONDS,
    QUESTION_TYPES,
    AfoqtReadingComprehensionBank,
)
from vocab import VocabBank


class AfoqtReadingComprehensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = AfoqtReadingComprehensionBank()
        cls.vocab = VocabBank()
        cls.vocab.load()

    def test_bank_contains_two_complete_balanced_sections(self):
        self.assertEqual(len(self.bank.passages), 10)
        self.assertEqual(len(self.bank.questions), 50)
        self.assertEqual(
            Counter(question["correct_choice"] for question in self.bank.questions),
            Counter({letter: 10 for letter in "ABCDE"}),
        )
        self.assertEqual(
            Counter(question["question_type"] for question in self.bank.questions),
            Counter({question_type: 10 for question_type in QUESTION_TYPES}),
        )

    def test_each_passage_has_five_distinct_skills_and_substantial_text(self):
        for passage in self.bank.passages:
            questions = [
                question
                for question in self.bank.questions
                if question["passage_id"] == passage["passage_id"]
            ]
            with self.subTest(passage=passage["passage_id"]):
                self.assertGreaterEqual(len(passage["passage"].split()), 100)
                self.assertEqual(len(questions), 5)
                self.assertEqual({question["question_type"] for question in questions}, QUESTION_TYPES)

    def test_questions_have_one_valid_key_and_five_unique_choices(self):
        for question in self.bank.questions:
            with self.subTest(question=question["id"]):
                self.assertEqual(list(question["choices"]), list("ABCDE"))
                self.assertEqual(len({value.casefold() for value in question["choices"].values()}), 5)
                self.assertTrue(self.bank.check(question["id"], question["correct_choice"]))
                for letter in "ABCDE".replace(question["correct_choice"], ""):
                    self.assertFalse(self.bank.check(question["id"], letter))

    def test_public_questions_hide_keys_and_explanations(self):
        public = self.bank.public_questions()
        self.assertEqual(len(public), 50)
        self.assertTrue(all("correct_choice" not in question for question in public))
        self.assertTrue(all("explanation" not in question for question in public))
        self.assertTrue(all(question["passage"] for question in public))

    def test_context_questions_use_existing_word_game_terms(self):
        context = [
            question
            for question in self.bank.questions
            if question["question_type"] == "vocabulary_in_context"
        ]
        self.assertEqual(len(context), 10)
        self.assertTrue(all(self.vocab.get(question["vocab_word"]) for question in context))

    def test_selection_sizes_match_study_targeted_and_timed_modes(self):
        progress = {
            "afoqt-rc-003": {"attempts": 2, "correct": 0, "wrong": 2, "last_correct": False}
        }
        diagnostics = {
            "by_skill": [
                {"question_type": "inference", "accuracy": 0, "answered": 2},
                {"question_type": "main_idea", "accuracy": 50, "answered": 2},
            ]
        }
        study = self.bank.select_question_ids("study", progress, diagnostics, 10)
        targeted = self.bank.select_question_ids("targeted", progress, diagnostics, 10)
        timed = self.bank.select_question_ids("timed", progress, diagnostics, 25)
        self.assertEqual(len(study), 10)
        self.assertEqual(len(set(study)), 10)
        self.assertEqual(len(targeted), 10)
        self.assertEqual(len(set(targeted)), 10)
        self.assertEqual(len(timed), AFOQT_READING_QUESTION_COUNT)
        self.assertEqual(len(set(timed)), AFOQT_READING_QUESTION_COUNT)
        targeted_types = {self.bank.get(question_id)["question_type"] for question_id in targeted}
        self.assertTrue(targeted_types.issuperset({"inference", "main_idea"}))

    def test_section_format_matches_current_published_structure(self):
        section = self.bank.section_format()
        self.assertEqual(section["question_count"], 25)
        self.assertEqual(section["seconds"], AFOQT_READING_SECONDS)
        self.assertEqual(section["minutes"], 24)
        self.assertEqual(section["choice_count"], 5)
        self.assertEqual(section["bank_size"], 50)


if __name__ == "__main__":
    unittest.main()
