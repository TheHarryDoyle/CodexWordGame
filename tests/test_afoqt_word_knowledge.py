import unittest
from collections import Counter

from afoqt_word_knowledge import (
    AFOQT_WORD_KNOWLEDGE_QUESTION_COUNT,
    AFOQT_WORD_KNOWLEDGE_SECONDS,
    AfoqtWordKnowledgeBank,
)
from vocab import VocabBank


class AfoqtWordKnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocab = VocabBank()
        cls.vocab.load()
        cls.bank = AfoqtWordKnowledgeBank(cls.vocab)

    def test_bank_covers_every_loaded_word_once(self):
        self.assertEqual(len(self.bank.questions), len(self.vocab.entries))
        self.assertEqual(len(self.bank.questions), 2195)
        self.assertEqual(
            len({question["word"].casefold() for question in self.bank.questions}),
            len(self.bank.questions),
        )

    def test_questions_have_five_unique_choices_and_valid_keys(self):
        for question in self.bank.questions:
            with self.subTest(question=question["id"]):
                self.assertEqual(set(question["choices"]), set("ABCDE"))
                self.assertEqual(len({choice.casefold() for choice in question["choices"].values()}), 5)
                self.assertEqual(
                    question["choices"][question["correct_choice"]],
                    question["definition"],
                )
                self.assertTrue(self.bank.check(question["id"], question["correct_choice"]))

    def test_answer_positions_are_balanced(self):
        positions = Counter(question["correct_choice"] for question in self.bank.questions)
        self.assertEqual(set(positions), set("ABCDE"))
        self.assertLessEqual(max(positions.values()) - min(positions.values()), 1)

    def test_public_questions_hide_answers_and_definitions(self):
        question = self.bank.public_questions()[0]
        self.assertNotIn("correct_choice", question)
        self.assertNotIn("definition", question)
        self.assertIn("word", question)
        self.assertEqual(set(question["choices"]), set("ABCDE"))

    def test_official_practice_format_is_25_questions_in_5_minutes(self):
        section_format = self.bank.section_format()
        self.assertEqual(AFOQT_WORD_KNOWLEDGE_QUESTION_COUNT, 25)
        self.assertEqual(AFOQT_WORD_KNOWLEDGE_SECONDS, 300)
        self.assertEqual(section_format["question_count"], 25)
        self.assertEqual(section_format["minutes"], 5)
        self.assertEqual(section_format["choice_count"], 5)

    def test_unseen_and_targeted_selections_are_unique(self):
        progress = {"per_word": {}}
        unseen_ids = self.bank.select_question_ids("unseen", progress, {}, 20)
        self.assertEqual(len(unseen_ids), 20)
        self.assertEqual(len(set(unseen_ids)), 20)

        weak_words = [question["word"] for question in self.bank.questions[:20]]
        weak_progress = {
            "per_word": {
                word: {
                    "seen_count": 3,
                    "missed_count": 3,
                    "mastery_score": -4,
                    "status": "weak",
                }
                for word in weak_words
            }
        }
        targeted_ids = self.bank.select_question_ids("targeted", weak_progress, {}, 20)
        selected_words = {self.bank.get(question_id)["word"] for question_id in targeted_ids}
        self.assertEqual(len(targeted_ids), 20)
        self.assertEqual(len(set(targeted_ids)), 20)
        self.assertGreaterEqual(len(selected_words & set(weak_words)), 12)


if __name__ == "__main__":
    unittest.main()
