import json
from pathlib import Path

from sympy import expand, factor, symbols
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "factorization_candidates.json"
TARGET = ROOT / "data" / "factorization_problems.json"
TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
X = symbols("x")


def display(expression):
    return str(expression).replace("**", "^")


def method_for(number):
    if number <= 50 or 61 <= number <= 66 or 82 <= number <= 87:
        return "factoring by grouping"
    if 76 <= number <= 81 or number in (91, 96, 97, 98):
        return "a special-product or binomial pattern"
    if number >= 67:
        return "a common factor followed by polynomial substitution"
    return "a lower-degree substitution or rational-root pattern"


def main():
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    output = []
    for number, candidate in enumerate(source["problems"], start=1):
        expression = parse_expr(
            candidate["expression"],
            local_dict={"x": X},
            transformations=TRANSFORMATIONS,
        )
        factored = factor(expression)
        if factored == expression:
            raise ValueError(f"No nontrivial factorization for {candidate['id']}")
        if expand(factored - expression) != 0:
            raise ValueError(f"Factorization does not expand correctly for {candidate['id']}")
        answer = display(factored)
        method = method_for(number)
        output.append(
            {
                "id": candidate["id"],
                "action": "Factor completely",
                "expression": candidate["expression"],
                "answer": answer,
                "steps": [
                    f"Look for {method}.",
                    f"Complete factorization: {answer}",
                    "Expanding these factors reproduces the original polynomial.",
                ],
                "level": candidate["difficulty"],
            }
        )
    TARGET.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(output)} verified problems to {TARGET}")


if __name__ == "__main__":
    main()
