import tempfile
import unittest
from pathlib import Path

from stats import ProgressManager
from vocab import VocabBank


class CustomVocabTests(unittest.TestCase):
    def test_explicit_custom_term_joins_vocab_without_touching_base_file(self):
        entry = {
            "word": "trowel",
            "part_of_speech": "noun",
            "definition": "a small hand tool for spreading mortar",
            "synonyms": [],
            "antonyms": [],
            "example_sentence": "The mason spread mortar with a trowel.",
            "difficulty": "medium",
            "memory_hook": "",
            "source_tags": ["afoqt_analogy"],
        }
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = ProgressManager(str(Path(temp_dir) / "progress.json"))
            manager.load()
            self.assertTrue(manager.add_custom_vocab(entry))
            self.assertFalse(manager.add_custom_vocab(entry))

            bank = VocabBank()
            bank.load(manager.progress["custom_vocab"])
            self.assertEqual(bank.get("trowel").definition, entry["definition"])


if __name__ == "__main__":
    unittest.main()
