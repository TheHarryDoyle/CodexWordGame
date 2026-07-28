import json
import unittest

from shared_chat import ChatGPTShareImporter, SharedChatImportError


class SharedChatImporterTests(unittest.TestCase):
    def test_only_public_chatgpt_share_urls_are_accepted(self):
        valid = "https://chatgpt.com/share/12345678-abcd-efgh"
        self.assertEqual(ChatGPTShareImporter.validate_url(valid), valid)
        for invalid in (
            "http://chatgpt.com/share/12345678-abcd",
            "https://example.com/share/12345678-abcd",
            "https://chatgpt.com/c/12345678-abcd",
            "https://chatgpt.com/share/short",
        ):
            with self.subTest(url=invalid):
                with self.assertRaises(SharedChatImportError):
                    ChatGPTShareImporter.validate_url(invalid)

    def test_extracts_server_rendered_messages(self):
        page = """
        <html><body>
          <div data-message-author-role="user"><p>Why does f(3x)<br>compress?</p></div>
          <div data-message-author-role="assistant"><p>Inputs reach the same output sooner.</p></div>
        </body></html>
        """
        transcript = ChatGPTShareImporter.extract(page)
        self.assertIn("User: Why does f(3x) compress?", transcript)
        self.assertIn("Assistant: Inputs reach the same output sooner.", transcript)

    def test_extracts_messages_from_embedded_json(self):
        payload = {
            "mapping": {
                "one": {
                    "message": {
                        "author": {"role": "user"},
                        "content": {"parts": ["Explain radix sort."]},
                    }
                },
                "two": {
                    "message": {
                        "author": {"role": "assistant"},
                        "content": {"parts": ["It groups keys by digit position."]},
                    }
                },
            }
        }
        page = f"<html><script type='application/json'>{json.dumps(payload)}</script></html>"
        transcript = ChatGPTShareImporter.extract(page)
        self.assertIn("User: Explain radix sort.", transcript)
        self.assertIn("Assistant: It groups keys by digit position.", transcript)

    def test_rejects_empty_or_login_only_pages(self):
        with self.assertRaises(SharedChatImportError):
            ChatGPTShareImporter.extract("<html><body>ChatGPT Log in Sign up</body></html>")

    def test_rejects_logged_out_navigation_shell(self):
        page = """
        <html><body>
        ChatGPT Graphing Square Root Functions Skip to content New chat Search chats
        Images Apps Deep research See plans and pricing Settings Help
        Get responses tailored to you Log in to get answers based on saved chats,
        plus create images and upload files. Sign up for free
        ChatGPT is AI. By using it, you agree to our Terms.
        </body></html>
        """
        with self.assertRaises(SharedChatImportError):
            ChatGPTShareImporter.extract(page)


if __name__ == "__main__":
    unittest.main()
