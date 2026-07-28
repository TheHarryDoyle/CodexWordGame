import unittest

from factorization_practice import FactorizationPracticeBank


class FactorizationPracticeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = FactorizationPracticeBank()

    def test_all_verified_answers_are_accepted(self):
        for problem in self.bank.problems:
            with self.subTest(problem=problem["id"]):
                self.assertTrue(self.bank.check(problem["id"], problem["answer"]))

    def test_factor_order_and_implicit_multiplication_are_accepted(self):
        self.assertTrue(self.bank.check("factor-001", "(x^2 + 3)(x + 2)"))

    def test_expanded_original_is_not_a_factorization(self):
        for problem in self.bank.problems:
            with self.subTest(problem=problem["id"]):
                self.assertFalse(self.bank.check(problem["id"], problem["expression"]))

    def test_partially_factored_answer_is_rejected(self):
        self.assertFalse(self.bank.check("factor-052", "(x^2 - 1)(x^2 - 9)"))
        self.assertTrue(self.bank.check("factor-052", "(x-1)(x+1)(x-3)(x+3)"))

    def test_non_polynomial_and_code_like_input_are_rejected(self):
        self.assertFalse(self.bank.check("factor-001", "1 / (x + 2)"))
        self.assertFalse(self.bank.check("factor-001", "__import__('os')"))
        self.assertFalse(self.bank.check("factor-001", "x^999999"))


if __name__ == "__main__":
    unittest.main()
