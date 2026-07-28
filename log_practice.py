import json
import math
import re
from fractions import Fraction
from typing import Dict, List

from settings import LOG_PROBLEMS_FILE


class LogPracticeBank:
    """Loads and checks the hub's exact-answer logarithm drills."""

    def __init__(self, path: str = LOG_PROBLEMS_FILE):
        self.path = path
        self.problems: List[Dict] = []
        self.by_id: Dict[str, Dict] = {}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"Log practice data is missing: {self.path}. Restore data/log_problems.json."
            ) from exc
        if not isinstance(data, list) or not data:
            raise ValueError("Log practice data must be a non-empty JSON list.")

        required = {"id", "action", "expression", "answer", "steps", "level"}
        for problem in data:
            missing = required.difference(problem)
            if missing:
                raise ValueError(f"Log problem is missing fields: {sorted(missing)}")
            if problem["id"] in self.by_id:
                raise ValueError(f"Duplicate log problem id: {problem['id']}")
            if self.parse_number(problem["answer"]) is None:
                raise ValueError(f"Unparseable log answer for {problem['id']}")
            self.problems.append(problem)
            self.by_id[problem["id"]] = problem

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
            raise KeyError(f"Unknown log problem: {problem_id}")
        return problem

    def check(self, problem_id: str, raw_answer: str) -> bool:
        problem = self.get(problem_id)
        actual = self.parse_number(raw_answer)
        expected = self.parse_number(problem["answer"])
        if actual is None or expected is None:
            return False
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)

    @staticmethod
    def feedback(problem: Dict) -> Dict:
        return {
            "problem_id": problem["id"],
            "correct_answer": problem["answer"],
            "steps": problem["steps"],
        }

    @staticmethod
    def parse_number(raw):
        if raw is None:
            return None
        value = str(raw).strip().lower().replace("−", "-")
        value = re.sub(r"^x\s*=\s*", "", value)
        value = re.sub(r"\s+", "", value)
        radical = re.fullmatch(r"(-?)sqrt\((\d+(?:\.\d+)?)\)", value)
        if radical:
            sign = -1 if radical.group(1) else 1
            return sign * math.sqrt(float(radical.group(2)))
        try:
            return float(Fraction(value))
        except (ValueError, ZeroDivisionError):
            try:
                return float(value)
            except ValueError:
                return None
