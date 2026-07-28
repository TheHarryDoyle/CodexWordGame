import tempfile
import unittest
from pathlib import Path

from stats import ProgressManager


class CrossModuleVocabCreditTests(unittest.TestCase):
    def make_manager(self, temp_dir):
        manager = ProgressManager(str(Path(temp_dir) / "progress.json"))
        manager.load()
        return manager

    def test_exposure_does_not_change_mastery(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            result = manager.apply_exam_vocab_credits(
                [{"word": "laconic", "credit_type": "exposure_only"}],
                "afoqt",
                "verbal_analogies",
                "question-1",
            )
            stats = manager.progress["per_word"]["laconic"]
            self.assertEqual(result[0]["points"], 0)
            self.assertEqual(stats["mastery_score"], 0)
            self.assertEqual(stats["exam_exposure_count"], 1)

    def test_partial_credit_cannot_promote_an_unseen_word_to_mastered(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            for index in range(40):
                manager.apply_exam_vocab_credits(
                    [{"word": "laconic", "credit_type": "partial_vocab_rep"}],
                    "afoqt",
                    "verbal_analogies",
                    f"question-{index}",
                )
            stats = manager.progress["per_word"]["laconic"]
            self.assertEqual(stats["mastery_score"], 10)
            self.assertEqual(stats["seen_count"], 0)
            self.assertEqual(manager.word_status(stats), "new")

    def test_direct_word_knowledge_can_apply_a_full_rep(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            result = manager.apply_exam_vocab_credits(
                [{"word": "laconic", "credit_type": "full_vocab_rep", "correct": True}],
                "afoqt",
                "word_knowledge",
                "question-1",
            )
            stats = manager.progress["per_word"]["laconic"]
            self.assertEqual(result[0]["points"], 1)
            self.assertEqual(stats["seen_count"], 1)
            self.assertEqual(stats["correct_count"], 1)
            self.assertEqual(stats["mastery_score"], 1)

    def test_wrong_direct_word_knowledge_counts_as_a_rep_and_a_miss(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            result = manager.apply_exam_vocab_credits(
                [{"word": "laconic", "credit_type": "full_vocab_rep", "correct": False}],
                "afoqt",
                "word_knowledge",
                "question-2",
            )
            stats = manager.progress["per_word"]["laconic"]
            self.assertEqual(result[0]["points"], 0)
            self.assertEqual(stats["seen_count"], 1)
            self.assertEqual(stats["missed_count"], 1)
            self.assertEqual(stats["mastery_score"], -2)
            self.assertIn("laconic", manager.progress["missed_words"])

    def test_unknown_flag_places_an_unseen_word_in_weak_review(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            stats = manager.flag_unknown_word("rivet", "afoqt:verbal_analogies")
            self.assertEqual(stats["status"], "weak")
            self.assertIn("rivet", manager.progress["missed_words"])
            self.assertEqual(stats["next_due"], manager.progress["per_word"]["rivet"]["next_due"])

    def test_daily_plan_vocab_credit_and_word_game_activity_stay_distinct(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            manager.record_answer("laconic", True, 100, 1, mode="definition")
            manager.apply_exam_vocab_credits(
                [{"word": "prudent", "credit_type": "partial_vocab_rep"}],
                "afoqt",
                "verbal_analogies",
                "question-1",
            )
            daily = manager.daily_status(total_words=2)
            self.assertEqual(daily["today_answered"], 0)
            self.assertEqual(daily["activity_today_answered"], 1)
            self.assertEqual(daily["cross_module_vocab_points"], 0.25)
            self.assertEqual(daily["vocab_credit_today"], 1.25)


if __name__ == "__main__":
    unittest.main()
