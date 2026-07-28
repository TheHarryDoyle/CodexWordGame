import json
import unittest
from pathlib import Path

from vocab import VocabBank


ROOT = Path(__file__).resolve().parent.parent


class VocabularyBuilderEntryTests(unittest.TestCase):
    ALLOWED_POS = {
        "noun", "verb", "adjective", "adverb", "preposition", "conjunction",
        "interjection", "phrase", "noun/verb", "adjective/noun",
    }
    @classmethod
    def setUpClass(cls):
        cls.entries = json.loads(
            (ROOT / "data" / "vocab_builder_entries.json").read_text(encoding="utf-8")
        )
        cls.base = json.loads((ROOT / "data" / "vocab.json").read_text(encoding="utf-8"))
        cls.bank = VocabBank()
        cls.bank.load()

    def test_all_1008_supplement_words_are_complete_entries(self):
        self.assertEqual(len(self.entries), 1008)
        self.assertEqual(len({entry["word"] for entry in self.entries}), 1008)
        required = {
            "word", "part_of_speech", "definition", "synonyms", "antonyms",
            "example_sentence", "difficulty", "roots", "root_meanings",
        }
        provenance_fields = {"source_tags", "source_units", "source_page", "source_definition"}
        for entry in self.entries:
            with self.subTest(word=entry["word"]):
                self.assertTrue(required.issubset(entry))
                self.assertIn(entry["part_of_speech"], self.ALLOWED_POS)
                self.assertTrue(entry["definition"])
                self.assertLessEqual(len(entry["definition"].split()), 24)
                self.assertIn(entry["word"].casefold(), entry["example_sentence"].casefold())
                self.assertEqual(len(entry["roots"]), len(entry["root_meanings"]))
                self.assertTrue(provenance_fields.isdisjoint(entry))

    def test_every_supplement_headword_maps_to_exactly_one_loaded_word(self):
        supplement_words = {item["word"].casefold() for item in self.entries}
        loaded_words = {entry.word.casefold() for entry in self.bank.entries}
        self.assertEqual(len(supplement_words), 1008)
        self.assertTrue(supplement_words.issubset(loaded_words))
        self.assertEqual(len(self.bank.entries), len(self.base) + 1008)

    def test_supplement_does_not_duplicate_the_existing_deck(self):
        base_words = {entry["word"].casefold() for entry in self.base}
        supplement_words = {entry["word"].casefold() for entry in self.entries}
        self.assertTrue(base_words.isdisjoint(supplement_words))


if __name__ == "__main__":
    unittest.main()
