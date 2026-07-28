import json
import os
import re
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


LETTERS = "ABCD"
DEFAULT_LM_STUDIO_ENDPOINT = "http://127.0.0.1:1234/v1/chat/completions"
TRANSFORMATION_SKILLS = (
    "horizontal_notation",
    "notation_translation",
    "inverse_rewrite",
    "point_mapping",
    "vertical_vs_horizontal",
    "shifts_reflections",
)


class TransformationTutorError(RuntimeError):
    pass


class FunctionTransformationsBank:
    """Verified multiple-choice drills for Algebra 2 function transformations."""

    def __init__(self):
        self.problems = []
        self.by_id = {}
        self.generated_ids = []
        self._adaptive_counter = 0
        self._build()

    def _build(self):
        for factor in (2, 3, 4, 5):
            self._add(
                f"horizontal-compress-{factor}",
                "horizontal_notation",
                "recognition",
                f"Relative to y = f(x), what transformation produces g(x) = f({factor}x)?",
                f"Horizontal compression by a factor of 1/{factor}",
                [
                    f"Horizontal stretch by a factor of {factor}",
                    f"Vertical stretch by a factor of {factor}",
                    f"Shift right {factor} units",
                ],
                f"The input reaches the same f-value when x is 1/{factor} as large, so every x-coordinate is divided by {factor}.",
                [f"Inside multiplication changes x-coordinates inversely.", f"({factor}x, not {factor}f(x)) means horizontal compression."],
            )
            self._add(
                f"horizontal-stretch-{factor}",
                "horizontal_notation",
                "recognition",
                f"Relative to y = f(x), what transformation produces g(x) = f(x/{factor})?",
                f"Horizontal stretch by a factor of {factor}",
                [
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Vertical compression by a factor of 1/{factor}",
                    f"Shift left {factor} units",
                ],
                f"To feed f the old input, x must become {factor} times larger, so x-coordinates are multiplied by {factor}.",
                [f"Inside division changes x-coordinates inversely.", f"f(x/{factor}) stretches horizontally by {factor}."],
            )
            self._add(
                f"write-horizontal-stretch-{factor}",
                "notation_translation",
                "notation",
                f"Which equation horizontally stretches the graph of y = f(x) by a factor of {factor}?",
                f"g(x) = f(x/{factor})",
                [
                    f"g(x) = f({factor}x)",
                    f"g(x) = {factor}f(x)",
                    f"g(x) = f(x) + {factor}",
                ],
                f"Horizontal changes work inversely inside the function. A stretch by {factor} uses x/{factor}.",
                ["Choose an inside change because the requested transformation is horizontal.", f"Use x/{factor}, not {factor}x."],
            )
            self._add(
                f"write-horizontal-compress-{factor}",
                "notation_translation",
                "notation",
                f"Which equation horizontally compresses the graph of y = f(x) by a factor of 1/{factor}?",
                f"g(x) = f({factor}x)",
                [
                    f"g(x) = f(x/{factor})",
                    f"g(x) = f(x)/{factor}",
                    f"g(x) = f(x - {factor})",
                ],
                f"A horizontal compression by 1/{factor} uses the larger input {factor}x inside f.",
                ["Horizontal transformations change the input.", f"Multiplying x by {factor} compresses x-coordinates to 1/{factor}."],
            )
            self._add(
                f"inverse-rewrite-{factor}",
                "inverse_rewrite",
                "notation",
                f"Given g(x) = f(x/{factor}), which equation correctly expresses f in terms of g?",
                f"f(x) = g({factor}x)",
                [
                    f"f(x) = g(x/{factor})",
                    f"f(x) = {factor}g(x)",
                    f"f(x) = g(x) + {factor}",
                ],
                f"Replace x with {factor}x in g: g({factor}x) = f(({factor}x)/{factor}) = f(x).",
                [f"Start with g(u) = f(u/{factor}).", f"Set u = {factor}x so the input to f becomes x."],
            )
            point_x = factor * 2
            point_y = factor + 1
            self._add(
                f"point-map-{factor}",
                "point_mapping",
                "application",
                f"The point ({point_x}, {point_y}) lies on y = f(x). Which corresponding point lies on g(x) = f({factor}x)?",
                f"(2, {point_y})",
                [
                    f"({point_x * factor}, {point_y})",
                    f"({point_x}, {point_y * factor})",
                    f"({point_x}, {point_y})",
                ],
                f"Set {factor}x = {point_x}. Then x = 2, while the y-value stays {point_y}.",
                [f"Match the old input: {factor}x = {point_x}.", "A horizontal transformation changes x, not y."],
            )

        for factor in (2, 3, 4):
            self._add(
                f"vertical-stretch-{factor}",
                "vertical_vs_horizontal",
                "recognition",
                f"Relative to y = f(x), what transformation produces g(x) = {factor}f(x)?",
                f"Vertical stretch by a factor of {factor}",
                [
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Horizontal stretch by a factor of {factor}",
                    f"Shift up {factor} units",
                ],
                f"The factor {factor} is outside f, so it multiplies every output or y-coordinate.",
                ["Outside multiplication changes outputs.", f"Every y-value is multiplied by {factor}."],
            )
            self._add(
                f"vertical-compress-{factor}",
                "vertical_vs_horizontal",
                "recognition",
                f"Relative to y = f(x), what transformation produces g(x) = f(x)/{factor}?",
                f"Vertical compression by a factor of 1/{factor}",
                [
                    f"Horizontal stretch by a factor of {factor}",
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Shift down {factor} units",
                ],
                f"Division occurs outside the function input, so every output is divided by {factor}.",
                ["Outside division changes y-values.", f"Each output becomes 1/{factor} of its original value."],
            )

        fixed = [
            (
                "shift-right-3",
                "shifts_reflections",
                "recognition",
                "Relative to y = f(x), what does g(x) = f(x - 3) do?",
                "Shifts the graph right 3 units",
                ["Shifts the graph left 3 units", "Shifts the graph down 3 units", "Reflects the graph across the y-axis"],
                "Inside horizontal shifts use the opposite visible sign: x - 3 moves the graph right 3.",
            ),
            (
                "shift-left-4",
                "shifts_reflections",
                "recognition",
                "Relative to y = f(x), what does g(x) = f(x + 4) do?",
                "Shifts the graph left 4 units",
                ["Shifts the graph right 4 units", "Shifts the graph up 4 units", "Reflects the graph across the x-axis"],
                "Inside horizontal shifts use the opposite visible sign: x + 4 moves the graph left 4.",
            ),
            (
                "shift-up-5",
                "shifts_reflections",
                "recognition",
                "Relative to y = f(x), what does g(x) = f(x) + 5 do?",
                "Shifts the graph up 5 units",
                ["Shifts the graph right 5 units", "Shifts the graph down 5 units", "Vertically stretches the graph by 5"],
                "The +5 is outside f, so it adds 5 to every output.",
            ),
            (
                "reflect-x-axis",
                "shifts_reflections",
                "recognition",
                "Relative to y = f(x), what does g(x) = -f(x) do?",
                "Reflects the graph across the x-axis",
                ["Reflects the graph across the y-axis", "Shifts the graph down 1 unit", "Horizontally compresses the graph"],
                "The negative sign is outside f, so every y-coordinate changes sign.",
            ),
            (
                "reflect-y-axis",
                "shifts_reflections",
                "recognition",
                "Relative to y = f(x), what does g(x) = f(-x) do?",
                "Reflects the graph across the y-axis",
                ["Reflects the graph across the x-axis", "Shifts the graph left 1 unit", "Vertically compresses the graph"],
                "The negative sign is inside f, so every x-coordinate changes sign.",
            ),
            (
                "combined-transform",
                "shifts_reflections",
                "application",
                "Which description matches g(x) = 2f(x - 3) + 1?",
                "Right 3, vertical stretch by 2, then up 1",
                ["Left 3, horizontal stretch by 2, then down 1", "Right 3, horizontal compression by 1/2, then up 1", "Left 3, vertical stretch by 2, then up 1"],
                "The inside x - 3 shifts right 3; the outside 2 stretches vertically; the outside +1 shifts up.",
            ),
        ]
        for problem_id, skill, level, prompt, answer, distractors, explanation in fixed:
            self._add(problem_id, skill, level, prompt, answer, distractors, explanation, [explanation])

    def _add(self, problem_id, skill, level, prompt, answer, distractors, explanation, steps):
        choices = [answer, *distractors]
        rotation = len(self.problems) % len(choices)
        choices = choices[rotation:] + choices[:rotation]
        correct_choice = LETTERS[choices.index(answer)]
        problem = {
            "id": problem_id,
            "skill": skill,
            "level": level,
            "prompt": prompt,
            "choices": choices,
            "correct_choice": correct_choice,
            "correct_answer": answer,
            "explanation": explanation,
            "steps": list(steps),
        }
        if problem_id in self.by_id:
            raise ValueError(f"Duplicate transformation problem id: {problem_id}")
        if len(set(choices)) != 4:
            raise ValueError(f"Transformation problem has duplicate choices: {problem_id}")
        self.problems.append(problem)
        self.by_id[problem_id] = problem

    def public_problems(self):
        return [self.public_problem(problem) for problem in self.problems]

    @staticmethod
    def public_problem(problem):
        return {
            "id": problem["id"],
            "skill": problem["skill"],
            "level": problem["level"],
            "prompt": problem["prompt"],
            "choices": list(problem["choices"]),
            "generated": bool(problem.get("generated")),
        }

    def get(self, problem_id):
        problem = self.by_id.get(str(problem_id or ""))
        if not problem:
            raise KeyError("Unknown function-transformation problem.")
        return problem

    def check(self, problem_id, selected_choice):
        problem = self.get(problem_id)
        selected = str(selected_choice or "").strip().upper()
        return selected == problem["correct_choice"]

    def feedback(self, problem_id):
        problem = self.get(problem_id)
        return {
            "problem_id": problem["id"],
            "skill": problem["skill"],
            "correct_choice": problem["correct_choice"],
            "correct_answer": problem["correct_answer"],
            "explanation": problem["explanation"],
            "steps": list(problem["steps"]),
        }

    def follow_up(self, problem_id, progress):
        source = self.get(problem_id)
        candidates = [
            problem
            for problem in self.problems
            if problem["skill"] == source["skill"] and problem["id"] != source["id"]
        ]
        candidates.sort(
            key=lambda problem: (
                bool(progress.get(problem["id"], {}).get("last_correct")),
                int(progress.get(problem["id"], {}).get("attempts", 0)),
                problem["id"],
            )
        )
        return candidates[0] if candidates else source

    def weak_skill_plan(self, progress, count=10, activity_diagnostics=None):
        skill_scores = self.skill_diagnostics(progress, activity_diagnostics)
        scores = {item["skill"]: item["priority_score"] for item in skill_scores}
        priority = [item["skill"] for item in skill_scores]
        weights = {skill: max(1, min(4, 1 + scores[skill])) for skill in priority}
        selected = {skill: 0 for skill in priority}
        plan = []
        for _index in range(max(1, int(count))):
            skill = min(
                priority,
                key=lambda candidate: (
                    selected[candidate] / weights[candidate],
                    priority.index(candidate),
                ),
            )
            plan.append(skill)
            selected[skill] += 1
        return plan

    def skill_diagnostics(self, progress, activity_diagnostics=None):
        skill_scores = {skill: 0 for skill in TRANSFORMATION_SKILLS}
        skill_attempts = {skill: 0 for skill in TRANSFORMATION_SKILLS}
        skill_wrong = {skill: 0 for skill in TRANSFORMATION_SKILLS}
        if activity_diagnostics:
            for item in activity_diagnostics:
                skill = str(item.get("skill", ""))
                if skill not in skill_scores:
                    continue
                attempts = int(item.get("attempts", 0))
                wrong = int(item.get("wrong", 0))
                skill_attempts[skill] += attempts
                skill_wrong[skill] += wrong
                skill_scores[skill] += wrong * 3
                if attempts and wrong:
                    skill_scores[skill] += 2
            return self._ordered_skill_diagnostics(skill_scores, skill_attempts, skill_wrong)
        for problem in self.problems:
            stats = progress.get(problem["id"], {})
            if not stats:
                continue
            score = int(stats.get("wrong", 0)) * 3
            if not stats.get("last_correct"):
                score += 2
            skill_scores[problem["skill"]] += score
            skill_attempts[problem["skill"]] += int(stats.get("attempts", 0))
            skill_wrong[problem["skill"]] += int(stats.get("wrong", 0))
        return self._ordered_skill_diagnostics(skill_scores, skill_attempts, skill_wrong)

    @staticmethod
    def _ordered_skill_diagnostics(skill_scores, skill_attempts, skill_wrong):
        priority = sorted(
            TRANSFORMATION_SKILLS,
            key=lambda skill: (-skill_scores[skill], TRANSFORMATION_SKILLS.index(skill)),
        )
        return [
            {
                "skill": skill,
                "priority_score": skill_scores[skill],
                "attempts": skill_attempts[skill],
                "wrong": skill_wrong[skill],
            }
            for skill in priority
        ]

    def build_adaptive_drill(self, progress, count=10, skill_plan=None, activity_diagnostics=None):
        count = max(1, min(20, int(count)))
        fallback = self.weak_skill_plan(progress, count, activity_diagnostics)
        requested = [skill for skill in (skill_plan or []) if skill in TRANSFORMATION_SKILLS]
        plan = (requested + fallback)[:count]
        token = uuid.uuid4().hex[:10]
        return [
            self._generate_adaptive_problem(skill, token, index)
            for index, skill in enumerate(plan)
        ]

    def reinforcement(self, problem_id):
        source = self.get(problem_id)
        token = uuid.uuid4().hex[:10]
        return self._generate_adaptive_problem(source["skill"], token, 0)

    def _generate_adaptive_problem(self, skill, token, index):
        sequence = self._adaptive_counter
        self._adaptive_counter += 1
        factor = 2 + sequence % 8
        variant = sequence % 4
        problem_id = f"adaptive-{token}-{index + 1}"
        if skill == "horizontal_notation":
            if variant % 2 == 0:
                prompt = f"Relative to y = f(x), what does h(x) = f({factor}x) do?"
                answer = f"Horizontal compression by a factor of 1/{factor}"
                distractors = [
                    f"Horizontal stretch by a factor of {factor}",
                    f"Vertical stretch by a factor of {factor}",
                    f"Shift right {factor} units",
                ]
                explanation = f"The {factor} multiplies the input, so x-coordinates are divided by {factor}."
            else:
                prompt = f"Relative to y = f(x), what does h(x) = f(x/{factor}) do?"
                answer = f"Horizontal stretch by a factor of {factor}"
                distractors = [
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Vertical compression by a factor of 1/{factor}",
                    f"Shift left {factor} units",
                ]
                explanation = f"Dividing the input by {factor} multiplies x-coordinates by {factor}."
        elif skill == "notation_translation":
            if variant % 2 == 0:
                prompt = f"Which equation horizontally stretches y = f(x) by a factor of {factor}?"
                answer = f"h(x) = f(x/{factor})"
                distractors = [
                    f"h(x) = f({factor}x)",
                    f"h(x) = {factor}f(x)",
                    f"h(x) = f(x) + {factor}",
                ]
                explanation = f"A horizontal stretch by {factor} uses the inverse input x/{factor}."
            else:
                prompt = f"Which equation horizontally compresses y = f(x) by a factor of 1/{factor}?"
                answer = f"h(x) = f({factor}x)"
                distractors = [
                    f"h(x) = f(x/{factor})",
                    f"h(x) = f(x)/{factor}",
                    f"h(x) = f(x - {factor})",
                ]
                explanation = f"A horizontal compression by 1/{factor} uses {factor}x inside f."
        elif skill == "inverse_rewrite":
            if variant % 2 == 0:
                prompt = f"Given h(x) = f(x/{factor}), which equation expresses f in terms of h?"
                answer = f"f(x) = h({factor}x)"
                distractors = [
                    f"f(x) = h(x/{factor})",
                    f"f(x) = {factor}h(x)",
                    f"f(x) = h(x) + {factor}",
                ]
                explanation = f"Substitute {factor}x into h: h({factor}x) = f(x)."
            else:
                prompt = f"Given h(x) = f({factor}x), which equation expresses f in terms of h?"
                answer = f"f(x) = h(x/{factor})"
                distractors = [
                    f"f(x) = h({factor}x)",
                    f"f(x) = h(x)/{factor}",
                    f"f(x) = h(x - {factor})",
                ]
                explanation = f"Substitute x/{factor} into h: h(x/{factor}) = f(x)."
        elif skill == "point_mapping":
            y_value = 2 + sequence % 7
            base_x = 2 + sequence % 4
            if variant % 2 == 0:
                old_x = factor * base_x
                prompt = (
                    f"The point ({old_x}, {y_value}) lies on y = f(x). Which corresponding point "
                    f"lies on h(x) = f({factor}x)?"
                )
                answer = f"({base_x}, {y_value})"
                distractors = [
                    f"({old_x * factor}, {y_value})",
                    f"({old_x}, {y_value * factor})",
                    f"({old_x}, {y_value})",
                ]
                explanation = f"Solve {factor}x = {old_x}; x = {base_x}, and y is unchanged."
            else:
                prompt = (
                    f"The point ({base_x}, {y_value}) lies on y = f(x). Which corresponding point "
                    f"lies on h(x) = f(x/{factor})?"
                )
                answer = f"({base_x * factor}, {y_value})"
                distractors = [
                    f"({base_x}/{factor}, {y_value})",
                    f"({base_x}, {y_value * factor})",
                    f"({base_x}, {y_value})",
                ]
                explanation = f"The horizontal stretch multiplies the x-coordinate by {factor}."
        elif skill == "vertical_vs_horizontal":
            if variant % 2 == 0:
                prompt = f"Relative to y = f(x), what does h(x) = {factor}f(x) do?"
                answer = f"Vertical stretch by a factor of {factor}"
                distractors = [
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Horizontal stretch by a factor of {factor}",
                    f"Shift up {factor} units",
                ]
                explanation = f"The factor is outside f, so every output is multiplied by {factor}."
            else:
                prompt = f"Relative to y = f(x), what does h(x) = f(x)/{factor} do?"
                answer = f"Vertical compression by a factor of 1/{factor}"
                distractors = [
                    f"Horizontal stretch by a factor of {factor}",
                    f"Horizontal compression by a factor of 1/{factor}",
                    f"Shift down {factor} units",
                ]
                explanation = f"The division is outside f, so every output is divided by {factor}."
        else:
            if variant == 0:
                prompt = f"Relative to y = f(x), what does h(x) = f(x - {factor}) do?"
                answer = f"Shifts the graph right {factor} units"
                distractors = [f"Shifts the graph left {factor} units", f"Shifts the graph down {factor} units", "Reflects across the y-axis"]
                explanation = "Inside horizontal shifts use the opposite visible sign."
            elif variant == 1:
                prompt = f"Relative to y = f(x), what does h(x) = f(x + {factor}) do?"
                answer = f"Shifts the graph left {factor} units"
                distractors = [f"Shifts the graph right {factor} units", f"Shifts the graph up {factor} units", "Reflects across the x-axis"]
                explanation = "Inside horizontal shifts use the opposite visible sign."
            elif variant == 2:
                prompt = f"Relative to y = f(x), what does h(x) = f(x) + {factor} do?"
                answer = f"Shifts the graph up {factor} units"
                distractors = [f"Shifts the graph down {factor} units", f"Shifts the graph right {factor} units", f"Vertically stretches by {factor}"]
                explanation = "An outside addition changes every output directly."
            else:
                prompt = "Relative to y = f(x), what does h(x) = f(-x) do?"
                answer = "Reflects the graph across the y-axis"
                distractors = ["Reflects the graph across the x-axis", "Shifts the graph left 1 unit", "Vertically compresses the graph"]
                explanation = "The negative sign changes the input x, so x-coordinates reverse."
        choices = [answer, *distractors]
        rotation = sequence % 4
        choices = choices[rotation:] + choices[:rotation]
        problem = {
            "id": problem_id,
            "skill": skill,
            "level": "adaptive",
            "prompt": prompt,
            "choices": choices,
            "correct_choice": LETTERS[choices.index(answer)],
            "correct_answer": answer,
            "explanation": explanation,
            "steps": [explanation],
            "generated": True,
        }
        self.by_id[problem_id] = problem
        self.generated_ids.append(problem_id)
        while len(self.generated_ids) > 500:
            expired = self.generated_ids.pop(0)
            self.by_id.pop(expired, None)
        return problem


class FunctionTransformationTutor:
    """Optional local Gemma explanation grounded in a verified problem and answer."""

    def __init__(self, timeout=60):
        self.endpoint = os.environ.get("CODEX_NOTES_ENDPOINT", DEFAULT_LM_STUDIO_ENDPOINT)
        self.model = os.environ.get("CODEX_NOTES_MODEL", "").strip()
        self.timeout = timeout
        parsed = urlparse(self.endpoint)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("CODEX_NOTES_ENDPOINT must use a local HTTP loopback address.")

    def explain(self, source, selected_answer, follow_up):
        model = self.model or self._discover_model()
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a concise Algebra 2 tutor. The application supplies a verified "
                        "question and answer. Explain the learner's likely confusion without changing "
                        "the answer key. Emphasize that horizontal changes act inversely inside f. "
                        "Use at most 140 words and plain text."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Question: {source['prompt']}\n"
                        f"Learner chose: {selected_answer or 'no answer'}\n"
                        f"Verified answer: {source['correct_answer']}\n"
                        f"Verified explanation: {source['explanation']}\n"
                        f"Next verified practice question: {follow_up['prompt']}"
                    ),
                },
            ],
            "temperature": 0.2,
            "max_tokens": 240,
        }
        return self._response_text(self._request_json(self.endpoint, payload))

    def plan_adaptive_drill(self, diagnostics, count=10):
        count = max(1, min(20, int(count)))
        model = self.model or self._discover_model()
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Choose an adaptive Algebra 2 function-transformation skill sequence. "
                        "Return only a JSON array using the allowed skill IDs. Overweight high wrong "
                        "and priority counts while retaining interleaving. Do not write questions or answers."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Allowed skills: {json.dumps(list(TRANSFORMATION_SKILLS))}\n"
                        f"Need exactly {count} items.\n"
                        f"Recorded diagnostics: {json.dumps(diagnostics, separators=(',', ':'))}"
                    ),
                },
            ],
            "temperature": 0.1,
            "max_tokens": 260,
        }
        text = self._response_text(self._request_json(self.endpoint, payload))
        match = re.search(r"\[[\s\S]*\]", text)
        if not match:
            raise TransformationTutorError("Local Gemma returned no usable adaptive skill plan.")
        try:
            values = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise TransformationTutorError("Local Gemma returned an invalid adaptive skill plan.") from exc
        plan = [str(value) for value in values if str(value) in TRANSFORMATION_SKILLS]
        if len(plan) < count:
            raise TransformationTutorError("Local Gemma returned an incomplete adaptive skill plan.")
        return plan[:count]

    def _discover_model(self):
        parsed = urlparse(self.endpoint)
        data = self._request_json(f"{parsed.scheme}://{parsed.netloc}/v1/models")
        models = [str(item.get("id", "")).strip() for item in data.get("data", [])]
        models = [model for model in models if model]
        if not models:
            raise TransformationTutorError("LM Studio is reachable, but no model is loaded.")
        return models[0]

    def _request_json(self, url, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(url, data=body, method="GET" if body is None else "POST")
        request.add_header("Accept", "application/json")
        if body is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise TransformationTutorError(
                f"LM Studio rejected the tutoring request ({exc.code}). {detail}"
            ) from exc
        except URLError as exc:
            raise TransformationTutorError(
                "LM Studio is not reachable on the Hub computer. The verified follow-up is still available."
            ) from exc
        except (json.JSONDecodeError, TimeoutError) as exc:
            raise TransformationTutorError("LM Studio returned an unreadable or timed-out response.") from exc

    @staticmethod
    def _response_text(data):
        choices = data.get("choices") or []
        if not choices:
            raise TransformationTutorError("LM Studio returned no tutoring response.")
        content = choices[0].get("message", {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise TransformationTutorError("LM Studio returned an empty tutoring response.")
        return content.strip()
