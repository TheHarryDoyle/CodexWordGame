import json
import re
from typing import Dict, List

from sympy import Add, Integer, Mul, Poly, Pow, Rational, Symbol, expand, factor_list
from sympy.core.sympify import SympifyError
from sympy.polys.polyerrors import PolynomialError
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from settings import FACTORIZATION_PROBLEMS_FILE


SAFE_EXPRESSION = re.compile(r"[0-9xX+\-*/^().\s]+")
MAX_INPUT_LENGTH = 300
MAX_EXPONENT = 24
TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
X = Symbol("x")
PARSE_GLOBALS = {
    "Add": Add,
    "Integer": Integer,
    "Mul": Mul,
    "Pow": Pow,
    "Rational": Rational,
    "Symbol": Symbol,
}


class FactorizationPracticeBank:
    """Loads and validates complete polynomial factorizations over the rationals."""

    def __init__(self, path: str = FACTORIZATION_PROBLEMS_FILE):
        self.path = path
        self.problems: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.expressions: Dict[str, object] = {}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"Factorization data is missing: {self.path}. Restore the verified problem bank."
            ) from exc
        if not isinstance(data, list) or not data:
            raise ValueError("Factorization data must be a non-empty JSON list.")

        required = {"id", "action", "expression", "answer", "steps", "level"}
        for problem in data:
            missing = required.difference(problem)
            if missing:
                raise ValueError(f"Factorization problem is missing fields: {sorted(missing)}")
            problem_id = str(problem["id"])
            if problem_id in self.by_id:
                raise ValueError(f"Duplicate factorization problem id: {problem_id}")
            original = self.parse(problem["expression"])
            expected = self.parse(problem["answer"])
            if original is None or expected is None or not self.equivalent(original, expected):
                raise ValueError(f"Invalid factorization answer for {problem_id}")
            if not self.is_complete_factorization(expected):
                raise ValueError(f"Incomplete factorization answer for {problem_id}")
            self.problems.append(problem)
            self.by_id[problem_id] = problem
            self.expressions[problem_id] = original

    def public_problems(self) -> List[Dict]:
        return [
            {
                "id": problem["id"],
                "action": problem["action"],
                "expression": problem["expression"],
                "level": problem["level"],
            }
            for problem in self.problems
        ]

    def get(self, problem_id: str) -> Dict:
        problem = self.by_id.get(str(problem_id))
        if not problem:
            raise KeyError(f"Unknown factorization problem: {problem_id}")
        return problem

    def check(self, problem_id: str, raw_answer: str) -> bool:
        self.get(problem_id)
        answer = self.parse(raw_answer)
        if answer is None:
            return False
        original = self.expressions[str(problem_id)]
        return self.equivalent(original, answer) and self.is_complete_factorization(answer)

    def parse(self, raw):
        if raw is None:
            return None
        value = str(raw).strip()
        if not value or len(value) > MAX_INPUT_LENGTH:
            return None
        value = value.translate(str.maketrans({"−": "-", "×": "*", "·": "*"}))
        value = value.replace("**", "^").replace("X", "x")
        if not SAFE_EXPRESSION.fullmatch(value):
            return None
        for exponent in re.findall(r"\^\s*(\d+)", value):
            if int(exponent) > MAX_EXPONENT:
                return None
        try:
            expression = parse_expr(
                value,
                local_dict={"x": X},
                global_dict=PARSE_GLOBALS,
                transformations=TRANSFORMATIONS,
                evaluate=False,
            )
            polynomial = Poly(expression, X, domain="QQ")
        except (PolynomialError, SympifyError, SyntaxError, TypeError, ValueError):
            return None
        if polynomial.degree() > MAX_EXPONENT:
            return None
        return expression

    @staticmethod
    def equivalent(original, answer) -> bool:
        try:
            return Poly(expand(answer - original), X, domain="QQ").is_zero
        except PolynomialError:
            return False

    def is_complete_factorization(self, expression) -> bool:
        if expression.func is Mul:
            factors = list(expression.args)
        elif expression.func is Pow and self.positive_integer_exponent(expression.exp) > 1:
            factors = [expression]
        else:
            return False

        effective_factors = 0
        for item in factors:
            if X not in item.free_symbols:
                continue
            if item.func is Pow:
                exponent = self.positive_integer_exponent(item.exp)
                if exponent < 1 or not self.is_irreducible(item.base):
                    return False
                effective_factors += exponent
            else:
                if not self.is_irreducible(item):
                    return False
                effective_factors += 1
        return effective_factors >= 2

    @staticmethod
    def positive_integer_exponent(value) -> int:
        if value.is_Integer and value > 0:
            return int(value)
        return 0

    @staticmethod
    def is_irreducible(expression) -> bool:
        try:
            polynomial = Poly(expression, X, domain="QQ")
            _, factors = factor_list(polynomial.as_expr(), X)
        except PolynomialError:
            return False
        return (
            polynomial.degree() >= 1
            and len(factors) == 1
            and factors[0][1] == 1
            and Poly(factors[0][0], X).degree() == polynomial.degree()
        )

    @staticmethod
    def feedback(problem: Dict) -> Dict:
        return {
            "problem_id": problem["id"],
            "correct_answer": problem["answer"],
            "steps": problem["steps"],
        }
