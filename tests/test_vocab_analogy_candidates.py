import json
import unittest
from pathlib import Path

from afoqt_practice import AfoqtVerbalAnalogiesBank
from scripts.build_vocab_analogy_candidates import build_candidates, load_vocab


ROOT = Path(__file__).resolve().parent.parent


class VocabAnalogyCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocab = load_vocab()
        cls.candidates = build_candidates()

    def test_candidate_ledger_reads_every_vocab_entry(self):
        self.assertEqual(len(self.candidates), len(self.vocab))
        self.assertEqual(
            {candidate["target_word"] for candidate in self.candidates},
            {entry["word"] for entry in self.vocab},
        )

    def test_only_high_confidence_synonym_or_antonym_candidates_are_verified(self):
        verified = [candidate for candidate in self.candidates if candidate["audit_status"] == "verified"]
        self.assertEqual(len(verified), 200)
        for candidate in verified:
            with self.subTest(candidate=candidate["id"]):
                self.assertEqual(candidate["confidence"], "high")
                self.assertIn(candidate["relation_type"], {"synonym", "antonym"})
                self.assertEqual(set(candidate["choices"]), set("ABCDE"))
                self.assertEqual(set(candidate["pair_terms"]["choices"]), set("ABCDE"))
                self.assertEqual(
                    candidate["choice_relationships"][candidate["correct_choice"]],
                    candidate["relation_type"],
                )
                for letter, relation in candidate["choice_relationships"].items():
                    if letter != candidate["correct_choice"]:
                        self.assertNotEqual(relation, candidate["relation_type"])

    def test_low_confidence_candidates_are_never_active(self):
        active = AfoqtVerbalAnalogiesBank().questions
        active_prompts = {question["prompt"].split(" as:")[0].lower() for question in active}
        low_prompts = {
            " is to ".join(candidate["prompt_pair"]).lower()
            for candidate in self.candidates
            if candidate["confidence"] == "low" and len(candidate["prompt_pair"]) == 2
        }
        self.assertTrue(active_prompts.isdisjoint(low_prompts))

    def test_active_expansion_matches_verified_candidate_prompts(self):
        active = AfoqtVerbalAnalogiesBank().questions
        active_vocab_prompts = {
            question["prompt"].split(" as:")[0].lower()
            for question in active
            if question["source_type"] == "vocab_verified"
        }
        verified_prompts = {
            " is to ".join(candidate["prompt_pair"]).lower()
            for candidate in self.candidates
            if candidate["audit_status"] == "verified"
        }
        self.assertEqual(active_vocab_prompts, verified_prompts)

    def test_priority_recent_and_high_value_words_are_active(self):
        active = AfoqtVerbalAnalogiesBank().questions
        covered = {
            word
            for question in active
            for word in question["covered_vocab_words"]
        }
        self.assertTrue(
            {
                "cajole", "calumny", "coalesce", "cogent", "ingenuous", "fringe",
                "abstemious", "acrimony", "equivocal", "insidious", "nebulous",
                "obstreperous", "prerogative", "sanctimonious",
            }.issubset(covered)
        )


if __name__ == "__main__":
    unittest.main()
