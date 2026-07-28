import unittest
from collections import Counter

from afoqt_practice import (
    AFOQT_VERBAL_ANALOGIES_QUESTION_COUNT,
    AFOQT_VERBAL_ANALOGIES_SECONDS,
    AfoqtVerbalAnalogiesBank,
)


class AfoqtVerbalAnalogiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = AfoqtVerbalAnalogiesBank()

    def test_bank_contains_ten_original_section_sets(self):
        self.assertEqual(len(self.bank.questions), AFOQT_VERBAL_ANALOGIES_QUESTION_COUNT * 10)
        self.assertEqual(self.bank.official_question_ids(), [])
        self.assertEqual(
            len({question["prompt"].casefold() for question in self.bank.questions}),
            len(self.bank.questions),
        )

    def test_questions_have_five_unique_choices_and_one_valid_key(self):
        for question in self.bank.questions:
            with self.subTest(question=question["id"]):
                self.assertEqual(set(question["choices"]), set("ABCDE"))
                self.assertEqual(len(set(question["choices"].values())), 5)
                self.assertIn(question["correct_choice"], "ABCDE")
                self.assertEqual(set(question["choice_relationships"]), set("ABCDE"))
                self.assertEqual(set(question["choice_relationship_labels"]), set("ABCDE"))
                self.assertEqual(
                    set(question["confusion_diagnoses"]),
                    set("ABCDE") - {question["correct_choice"]},
                )
                self.assertEqual(len(question["pair_terms"]["prompt"]), 2)
                self.assertEqual(set(question["pair_terms"]["choices"]), set("ABCDE"))
                self.assertIsInstance(question["vocab_credit_eligibility"], list)
                self.assertEqual(question["covered_vocab_words"], question["vocab_credit_eligibility"])
                self.assertEqual(question["relation_type"], question["relationship"])
                self.assertTrue(question["relation_template"])
                self.assertIn(question["relation_direction"], {"left_to_right", "right_to_left", "bidirectional", "forward"})
                self.assertTrue(self.bank.check(question["id"], question["correct_choice"]))
                for letter in "ABCDE".replace(question["correct_choice"], ""):
                    self.assertFalse(self.bank.check(question["id"], letter))
                    self.assertNotEqual(
                        question["choice_relationships"][letter],
                        question["relation_type"],
                    )

    def test_answer_positions_and_relationship_coverage_are_balanced(self):
        core = [
            question
            for question in self.bank.questions
            if question["source_type"] != "official_legacy"
        ]
        answer_counts = Counter(question["correct_choice"] for question in core)
        self.assertEqual(answer_counts, Counter({letter: 50 for letter in "ABCDE"}))
        relationship_counts = Counter(question["relationship"] for question in core)
        self.assertGreaterEqual(len(relationship_counts), 12)
        self.assertGreaterEqual(min(relationship_counts.values()), 3)

    def test_public_questions_do_not_expose_answers_or_explanations(self):
        for question in self.bank.public_questions():
            self.assertIn("vocab_credit_count", question)
            self.assertNotIn("correct_choice", question)
            self.assertNotIn("explanation", question)
            self.assertNotIn("relationship", question)
            self.assertNotIn("relation_type", question)
            self.assertNotIn("choice_relationships", question)
            self.assertNotIn("choice_relationship_labels", question)
            self.assertNotIn("confusion_diagnoses", question)
            self.assertNotIn("vocab_terms", question)
            self.assertNotIn("pair_terms", question)
            self.assertNotIn("vocab_credit_eligibility", question)

    def test_official_format_metadata_is_25_questions_in_8_minutes(self):
        section_format = self.bank.section_format()
        self.assertEqual(AFOQT_VERBAL_ANALOGIES_SECONDS, 480)
        self.assertEqual(section_format["question_count"], 25)
        self.assertEqual(section_format["minutes"], 8)
        self.assertEqual(section_format["choice_count"], 5)
        self.assertEqual(section_format["bank_size"], 250)
        self.assertEqual(section_format["official_question_count"], 0)
        self.assertIn("not included", section_format["practice_notice"])

    def test_source_locked_supplement_is_not_in_the_public_bank(self):
        source_locked = [
            question
            for question in self.bank.questions
            if question["source_type"] == "official_legacy"
        ]
        self.assertEqual(source_locked, [])

    def test_verified_vocab_expansion_has_credit_eligible_deck_terms(self):
        expanded = [question for question in self.bank.questions if question["source_type"] == "vocab_verified"]
        self.assertEqual(len(expanded), 200)
        self.assertTrue(all(len(question["vocab_credit_eligibility"]) >= 2 for question in expanded))

    def assert_relationship_pairs_are_not_distractors(self, source_relationship, prompt_relationship):
        source_pairs = {
            question["choices"][question["correct_choice"]]
            for question in self.bank.questions
            if question["relationship"] == source_relationship
        }
        for question in self.bank.questions:
            if question["relationship"] != prompt_relationship:
                continue
            distractors = {
                text
                for letter, text in question["choices"].items()
                if letter != question["correct_choice"]
            }
            self.assertTrue(
                distractors.isdisjoint(source_pairs),
                f"{question['id']} has a defensible {source_relationship} distractor",
            )

    def test_maturation_pairs_are_not_causal_distractors(self):
        self.assert_relationship_pairs_are_not_distractors("young_to_adult", "cause_effect")

    def test_sequence_pairs_are_not_object_function_distractors(self):
        self.assert_relationship_pairs_are_not_distractors("sequence", "object_function")

    def test_wrong_feedback_identifies_distractor_relationship(self):
        question = next(
            item
            for item in self.bank.questions
            if item["relationship"] == "tool_user"
            and "worker_workplace" in item["choice_relationships"].values()
        )
        wrong_choice = next(
            letter
            for letter in "ABCDE"
            if letter != question["correct_choice"]
            and question["choice_relationships"][letter] == "worker_workplace"
        )
        feedback = self.bank.feedback(question, wrong_choice)
        self.assertEqual(feedback["relation_type"], "tool_user")
        self.assertEqual(feedback["selected_relation_type"], "worker_workplace")
        self.assertEqual(feedback["confusion_type"], "tool_user_confused_with_worker_workplace")
        self.assertIn("workplace", feedback["diagnosis"])

    def test_relationship_feedback_supports_synonym_antonym_confusion(self):
        question = next(item for item in self.bank.questions if item["prompt"].startswith("CAJOLE"))
        feedback = self.bank.relationship_feedback(question, "antonym")
        self.assertFalse(feedback["correct"])
        self.assertEqual(feedback["relation_type"], "synonym")
        self.assertEqual(feedback["confusion_type"], "synonym_confused_with_antonym")
        self.assertIn("same meaning", feedback["diagnosis"])
        self.assertEqual(
            {item["word"] for item in feedback["pair_definitions"]},
            {"cajole", "coax"},
        )
        self.assertTrue(all(item["definition"] for item in feedback["pair_definitions"]))

    def test_relationship_recognition_choices_include_requested_families(self):
        choices = {item["value"] for item in self.bank.relationship_choices()}
        self.assertEqual(
            choices,
            {
                "synonym", "antonym", "cause_effect", "part_whole", "tool_user",
                "creator_product", "item_container", "category_member", "young_to_adult",
                "degree", "worker_workplace", "other",
            },
        )

    def test_specialized_terms_are_available_for_explicit_vocab_review(self):
        question = next(item for item in self.bank.questions if item["prompt"].startswith("RIVET"))
        words = {term["word"] for term in question["vocab_terms"]["prompt"]}
        self.assertEqual(words, {"rivet", "fuselage"})
        self.assertEqual(self.bank.vocab_term(question["id"], "rivet")["source_tags"], ["afoqt_analogy"])

    def test_targeted_drill_mixes_weak_relationships_unknown_terms_and_review(self):
        diagnostics = {
            "by_relationship": [
                {"relation_type": "tool_user", "wrong": 4, "accuracy": 20},
                {"relation_type": "cause_effect", "wrong": 2, "accuracy": 40},
                {"relation_type": "synonym", "wrong": 0, "accuracy": 100},
            ]
        }
        ids = self.bank.targeted_question_ids(
            diagnostics,
            [{"word": "trowel"}],
            {},
            count=10,
        )
        self.assertEqual(len(ids), 10)
        self.assertEqual(len(set(ids)), 10)
        selected = [self.bank.get(question_id) for question_id in ids]
        weak_count = sum(
            question["relation_type"] in {"tool_user", "cause_effect"}
            for question in selected
        )
        unknown_count = sum(
            "trowel" in self.bank.question_vocab_words(question)
            for question in selected
        )
        self.assertGreaterEqual(weak_count, 5)
        self.assertGreaterEqual(unknown_count, 2)

    def test_targeted_drill_overweights_synonym_antonym_after_contrast_confusion(self):
        diagnostics = {
            "by_relationship": [{"relation_type": "synonym", "wrong": 2, "accuracy": 40}],
            "confusions": [],
        }
        relationship_diagnostics = {
            "confusions": [
                {
                    "correct_relation": "synonym",
                    "selected_relation": "antonym",
                    "count": 2,
                }
            ]
        }
        ids = self.bank.targeted_question_ids(
            diagnostics,
            [],
            {},
            relationship_diagnostics,
            {"per_word": {}},
            count=10,
        )
        selected = [self.bank.get(question_id) for question_id in ids]
        contrast_count = sum(item["relation_type"] in {"synonym", "antonym"} for item in selected)
        self.assertEqual(len(ids), 10)
        self.assertGreaterEqual(contrast_count, 7)


if __name__ == "__main__":
    unittest.main()
