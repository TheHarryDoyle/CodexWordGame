import unittest

from function_transformations import FunctionTransformationsBank


class FunctionTransformationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = FunctionTransformationsBank()

    def test_bank_is_unique_and_answer_positions_are_balanced(self):
        self.assertEqual(len(self.bank.problems), 36)
        self.assertTrue(all(problem["id"] in self.bank.by_id for problem in self.bank.problems))
        prompts = {problem["prompt"] for problem in self.bank.problems}
        self.assertEqual(len(prompts), 36)
        positions = {letter: 0 for letter in "ABCD"}
        for problem in self.bank.problems:
            positions[problem["correct_choice"]] += 1
            self.assertEqual(len(problem["choices"]), 4)
            self.assertEqual(len(set(problem["choices"])), 4)
        self.assertEqual(set(positions.values()), {9})

    def test_horizontal_rules_and_inverse_rewrite_are_correct(self):
        compressed = self.bank.get("horizontal-compress-3")
        stretched = self.bank.get("horizontal-stretch-3")
        rewritten = self.bank.get("inverse-rewrite-3")
        self.assertEqual(compressed["correct_answer"], "Horizontal compression by a factor of 1/3")
        self.assertEqual(stretched["correct_answer"], "Horizontal stretch by a factor of 3")
        self.assertEqual(rewritten["correct_answer"], "f(x) = g(3x)")
        self.assertTrue(self.bank.check(compressed["id"], compressed["correct_choice"]))

    def test_follow_up_stays_in_the_missed_skill(self):
        source = self.bank.get("inverse-rewrite-3")
        follow_up = self.bank.follow_up(source["id"], {})
        self.assertNotEqual(follow_up["id"], source["id"])
        self.assertEqual(follow_up["skill"], source["skill"])

    def test_public_bank_hides_answer_keys(self):
        public = self.bank.public_problems()
        self.assertEqual(len(public), 36)
        self.assertNotIn("correct_choice", public[0])
        self.assertNotIn("correct_answer", public[0])
        self.assertNotIn("explanation", public[0])

    def test_adaptive_drill_has_verified_unique_answer_keys(self):
        diagnostics = [
            {"skill": "horizontal_notation", "attempts": 6, "wrong": 5},
            {"skill": "point_mapping", "attempts": 2, "wrong": 1},
        ]
        problems = self.bank.build_adaptive_drill(
            {},
            count=10,
            activity_diagnostics=diagnostics,
        )
        self.assertEqual(len(problems), 10)
        self.assertEqual(len({problem["id"] for problem in problems}), 10)
        for problem in problems:
            self.assertTrue(problem["generated"])
            self.assertEqual(len(problem["choices"]), 4)
            self.assertEqual(len(set(problem["choices"])), 4)
            self.assertIn(problem["correct_answer"], problem["choices"])
            self.assertTrue(self.bank.check(problem["id"], problem["correct_choice"]))

    def test_activity_history_prioritizes_weak_skill_and_reinforces_it(self):
        diagnostics = [
            {"skill": "inverse_rewrite", "attempts": 8, "wrong": 7},
            {"skill": "horizontal_notation", "attempts": 8, "wrong": 1},
        ]
        plan = self.bank.weak_skill_plan({}, 10, diagnostics)
        self.assertEqual(plan[0], "inverse_rewrite")
        source = self.bank.build_adaptive_drill({}, 1, ["inverse_rewrite"])[0]
        reinforcement = self.bank.reinforcement(source["id"])
        self.assertEqual(reinforcement["skill"], "inverse_rewrite")
        self.assertNotEqual(reinforcement["id"], source["id"])


if __name__ == "__main__":
    unittest.main()
