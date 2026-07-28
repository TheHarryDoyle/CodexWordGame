import base64
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


DEFAULT_ENDPOINT = "http://127.0.0.1:1234/v1/chat/completions"
MAX_IMAGE_BYTES = 6 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
VISION_MODEL_HINTS = (
    "vision",
    "qwen2-vl",
    "qwen2.5-vl",
    "qwen3-vl",
    "llava",
    "pixtral",
    "internvl",
    "minicpm-v",
    "gemma-3",
    "molmo",
)


class HandwritingOcrError(RuntimeError):
    pass


class HandwritingOcr:
    """Transcribes handwritten math through a local OpenAI-compatible vision server."""

    def __init__(self, endpoint=None, model=None, timeout=90):
        self.endpoint = endpoint or os.environ.get("CODEX_OCR_ENDPOINT", DEFAULT_ENDPOINT)
        self.model = model if model is not None else os.environ.get("CODEX_OCR_MODEL", "")
        self.timeout = timeout
        self._validate_local_endpoint()

    def recognize(self, image_data_url, problem):
        self._validate_image(image_data_url)
        model = self.model.strip() or self._discover_model()
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a careful handwriting transcription tool. "
                        "Transcribe only work that is visibly written. Do not solve the problem "
                        "or replace the student's answer with your own answer."
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": self._instruction(problem),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": image_data_url},
                        },
                    ],
                },
            ],
            "temperature": 0,
            "max_tokens": 700,
        }
        data = self._request_json(self.endpoint, payload)
        raw_text = self._response_text(data)
        result = self._parse_result(raw_text)
        result["model"] = model
        return result

    def _instruction(self, problem):
        if "factor" in str(problem.get("action", "")).lower():
            example = '{"transcription":"(x+2)(x^2+3)","final_answer":"(x+2)(x^2+3)","confidence":"high"}'
            answer_format = "For final_answer, use plain ASCII with x, parentheses, ^ powers, and optional * signs; do not use LaTeX. "
        else:
            example = '{"transcription":"log_2(32) = 5","final_answer":"5","confidence":"high"}'
            answer_format = ""
        return (
            "The assigned math problem is "
            f"{problem.get('action', 'Solve')}: {problem.get('expression', '')}. "
            "Transcribe the handwritten equations in reading order and extract the student's "
            "last clearly written final answer. If no final answer is visible, use an empty string. "
            f"{answer_format}"
            "Return exactly one JSON object with string fields transcription, final_answer, and "
            "confidence. Confidence must be high, medium, or low. Example: "
            f"{example}"
        )

    def _validate_local_endpoint(self):
        parsed = urlparse(self.endpoint)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("CODEX_OCR_ENDPOINT must use a local HTTP loopback address.")

    def _validate_image(self, data_url):
        if not isinstance(data_url, str):
            raise HandwritingOcrError("Choose or paste an image first.")
        match = re.fullmatch(r"data:([^;,]+);base64,(.+)", data_url, flags=re.DOTALL)
        if not match or match.group(1).lower() not in ALLOWED_IMAGE_TYPES:
            raise HandwritingOcrError("Use a JPEG, PNG, or WebP image.")
        try:
            image_bytes = base64.b64decode(match.group(2), validate=True)
        except (ValueError, TypeError) as exc:
            raise HandwritingOcrError("The image data could not be read.") from exc
        if not image_bytes:
            raise HandwritingOcrError("The selected image is empty.")
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HandwritingOcrError("The image is too large. Crop it to the written work and try again.")

    def _discover_model(self):
        parsed = urlparse(self.endpoint)
        models_url = f"{parsed.scheme}://{parsed.netloc}/v1/models"
        data = self._request_json(models_url)
        models = [str(item.get("id", "")).strip() for item in data.get("data", [])]
        models = [model for model in models if model]
        if not models:
            raise HandwritingOcrError(
                "LM Studio is reachable, but no model is loaded. Load a vision model and try again."
            )
        preferred = [
            model
            for model in models
            if any(hint in model.lower() for hint in VISION_MODEL_HINTS)
        ]
        if preferred:
            return preferred[0]
        if len(models) == 1:
            return models[0]
        raise HandwritingOcrError(
            "More than one LM Studio model is loaded and no vision model is obvious. "
            "Set CODEX_OCR_MODEL before starting the Study Hub."
        )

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
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise HandwritingOcrError(
                f"LM Studio rejected the handwriting request ({exc.code}). {detail}"
            ) from exc
        except URLError as exc:
            raise HandwritingOcrError(
                "LM Studio is not reachable. Start its local server on port 1234 and load a vision model."
            ) from exc
        except (json.JSONDecodeError, TimeoutError) as exc:
            raise HandwritingOcrError("LM Studio returned an unreadable or timed-out response.") from exc

    @staticmethod
    def _response_text(data):
        choices = data.get("choices") or []
        if not choices:
            raise HandwritingOcrError("LM Studio returned no transcription.")
        content = choices[0].get("message", {}).get("content", "")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            return "\n".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict) and part.get("text")
            ).strip()
        raise HandwritingOcrError("LM Studio returned an unsupported transcription format.")

    @staticmethod
    def _parse_result(raw_text):
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise HandwritingOcrError("The vision model did not return structured handwriting text.")
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise HandwritingOcrError("The vision model returned malformed handwriting text.") from exc

        transcription = str(parsed.get("transcription", "")).strip()[:5000]
        final_answer = str(parsed.get("final_answer", "")).strip()[:200]
        confidence = str(parsed.get("confidence", "low")).strip().lower()
        if confidence not in {"high", "medium", "low"}:
            confidence = "low"
        return {
            "transcription": transcription,
            "final_answer": final_answer,
            "confidence": confidence,
        }
