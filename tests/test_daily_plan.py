import tempfile
import unittest
from pathlib import Path

from settings import DAILY_QUESTION_GOAL
from stats import ProgressManager


class DailyPlanTests(unittest.TestCase):
    def make_manager(self, temp_dir):
        manager = ProgressManager(str(Path(temp_dir) / "progress.json"))
        manager.load()
        return manager

    def test_recommended_goal_is_locked_as_daily_minimum_and_tracks_completion_time(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            plan = manager.ensure_daily_plan()
            plan["carryover_questions"] = 8

            daily = manager.daily_status(total_words=1)
            self.assertEqual(daily["base_daily_goal"], DAILY_QUESTION_GOAL)
            self.assertEqual(daily["daily_goal"], DAILY_QUESTION_GOAL + 8)

            for index in range(DAILY_QUESTION_GOAL):
                manager.record_daily_answer(
                    True,
                    manager.daily_status(total_words=1)["current_section"]["key"],
                    response_seconds=10,
                )

            daily = manager.daily_status(total_words=1)
            self.assertFalse(daily["completed_today"])
            self.assertEqual(daily["daily_goal"], DAILY_QUESTION_GOAL + 8)

            for index in range(8):
                manager.record_daily_answer(
                    True,
                    manager.daily_status(total_words=1)["current_section"]["key"],
                    response_seconds=10,
                )

            daily = manager.daily_status(total_words=1)
            self.assertTrue(daily["completed_today"])
            self.assertEqual(daily["carryover_questions"], 0)
            self.assertEqual(daily["today_active_seconds"], (DAILY_QUESTION_GOAL + 8) * 10)
            self.assertEqual(daily["today_completion_answered"], DAILY_QUESTION_GOAL + 8)
            self.assertEqual(daily["today_completion_active_seconds"], (DAILY_QUESTION_GOAL + 8) * 10)

    def test_daily_queue_uses_adaptive_review_after_base_sections_until_required_goal(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            plan = manager.ensure_daily_plan()
            plan["carryover_questions"] = 6
            manager.daily_status(total_words=1)
            plan["today_answered"] = DAILY_QUESTION_GOAL
            plan["section_counts"] = manager.empty_section_counts()
            for section in plan["section_counts"].values():
                section["answered"] = section["target"]

            daily = manager.daily_status(total_words=1)
            section = daily["current_section"]
            self.assertEqual(section["key"], "adaptive")
            self.assertEqual(section["label"], "Adaptive Review")
            self.assertEqual(section["target"], 6)
            self.assertEqual(section["answered"], 0)
            self.assertFalse(daily["completed_today"])

    def test_incomplete_adaptive_minimum_carries_remaining_work_to_next_day(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
            manager = self.make_manager(temp_dir)
            plan = manager.ensure_daily_plan()
            plan["today_required_goal"] = DAILY_QUESTION_GOAL + 10
            plan["today_base_goal"] = DAILY_QUESTION_GOAL
            plan["today_carryover_goal"] = 10
            plan["today_answered"] = DAILY_QUESTION_GOAL
            plan["today_correct"] = DAILY_QUESTION_GOAL
            manager.add_carryover_if_incomplete(plan)

            self.assertEqual(plan["carryover_questions"], 10)


if __name__ == "__main__":
    unittest.main()
