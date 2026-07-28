import json
import unittest
from collections import Counter
from pathlib import Path


class FactorizationCandidateTests(unittest.TestCase):
    def test_candidate_bank_is_complete_but_inactive(self):
        path = Path("data/factorization_candidates.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        problems = data["problems"]

        self.assertEqual(data["status"], "candidate")
        self.assertEqual(len(problems), 100)
        self.assertEqual(len({problem["id"] for problem in problems}), 100)
        self.assertEqual(len({problem["expression"] for problem in problems}), 100)
        self.assertEqual(
            Counter(problem["difficulty"] for problem in problems),
            Counter({"easy": 25, "medium": 25, "hard": 25, "very_hard": 25}),
        )
        self.assertTrue(all("answer" not in problem for problem in problems))


if __name__ == "__main__":
    unittest.main()
