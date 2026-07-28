import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from handwriting_ocr import HandwritingOcr, HandwritingOcrError


PNG_DATA_URL = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class FakeVisionHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_payload({"data": [{"id": "tiny-vision-model"}]})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        request = json.loads(self.rfile.read(length).decode("utf-8"))
        assert request["model"] == "tiny-vision-model"
        self.send_payload(
            {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '```json\n{"transcription":"x = 3/2",'
                                '"final_answer":"3/2","confidence":"high"}\n```'
                            )
                        }
                    }
                ]
            }
        )

    def send_payload(self, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        return


class HandwritingOcrTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeVisionHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_discovers_local_vision_model_and_parses_result(self):
        port = self.server.server_address[1]
        service = HandwritingOcr(
            endpoint=f"http://127.0.0.1:{port}/v1/chat/completions",
            model="",
            timeout=2,
        )
        result = service.recognize(
            PNG_DATA_URL,
            {"action": "Simplify", "expression": "log_4(8)"},
        )
        self.assertEqual(result["transcription"], "x = 3/2")
        self.assertEqual(result["final_answer"], "3/2")
        self.assertEqual(result["confidence"], "high")
        self.assertEqual(result["model"], "tiny-vision-model")

    def test_rejects_non_image_data(self):
        service = HandwritingOcr(model="tiny-vision-model")
        with self.assertRaises(HandwritingOcrError):
            service.recognize(
                "data:text/plain;base64,SGVsbG8=",
                {"action": "Solve", "expression": "log_2(x) = 3"},
            )

    def test_factorization_prompt_requests_plain_ascii_answer(self):
        service = HandwritingOcr(model="tiny-vision-model")
        instruction = service._instruction(
            {"action": "Factor completely", "expression": "x^3 + 2x^2 + 3x + 6"}
        )
        self.assertIn("plain ASCII", instruction)
        self.assertIn("(x+2)(x^2+3)", instruction)


if __name__ == "__main__":
    unittest.main()
