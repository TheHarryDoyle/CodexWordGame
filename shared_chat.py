import html
import json
import re
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_SHARED_PAGE_BYTES = 6 * 1024 * 1024
MAX_TRANSCRIPT_CHARS = 120000
ALLOWED_HOSTS = {"chatgpt.com", "www.chatgpt.com", "chat.openai.com"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class SharedChatImportError(RuntimeError):
    pass


class _SharedPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts = []
        self.visible = []
        self.messages = []
        self._script_depth = 0
        self._hidden_depth = 0
        self._role_stack = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script":
            self._script_depth += 1
        if tag in {"style", "svg", "noscript"}:
            self._hidden_depth += 1
        role = attributes.get("data-message-author-role", "").strip().lower()
        if role in {"user", "assistant", "system"}:
            self._role_stack.append({"tag": tag, "role": role, "depth": 1, "parts": []})
        elif self._role_stack and tag not in VOID_TAGS:
            self._role_stack[-1]["depth"] += 1

    def handle_endtag(self, tag):
        if self._role_stack:
            self._role_stack[-1]["depth"] -= 1
            if self._role_stack[-1]["depth"] <= 0:
                message = self._role_stack.pop()
                text = _clean_text(" ".join(message["parts"]))
                if text:
                    self.messages.append((message["role"], text))
        if tag == "script" and self._script_depth:
            self._script_depth -= 1
        if tag in {"style", "svg", "noscript"} and self._hidden_depth:
            self._hidden_depth -= 1

    def handle_data(self, data):
        if self._script_depth:
            self.scripts.append(data)
            return
        if self._hidden_depth:
            return
        text = str(data or "").strip()
        if not text:
            return
        self.visible.append(text)
        if self._role_stack:
            self._role_stack[-1]["parts"].append(text)


class _SafeChatRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        ChatGPTShareImporter.validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class ChatGPTShareImporter:
    """Imports text from a public ChatGPT shared-conversation page."""

    @staticmethod
    def validate_url(url):
        value = str(url or "").strip()
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in ALLOWED_HOSTS:
            raise SharedChatImportError("Use a public https://chatgpt.com/share/... link.")
        if not parsed.path.startswith("/share/"):
            raise SharedChatImportError("That is not a ChatGPT shared-conversation link.")
        share_id = parsed.path.split("/share/", 1)[1].strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", share_id):
            raise SharedChatImportError("The ChatGPT share identifier is invalid.")
        return value

    def fetch(self, url, timeout=25):
        safe_url = self.validate_url(url)
        request = Request(
            safe_url,
            headers={
                "Accept": "text/html,application/xhtml+xml",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0 Safari/537.36 CodexStudyHub/1.0"
                ),
            },
        )
        try:
            with build_opener(_SafeChatRedirectHandler()).open(request, timeout=timeout) as response:
                content_type = str(response.headers.get("Content-Type", "")).lower()
                if "text/html" not in content_type:
                    raise SharedChatImportError("The shared link did not return a readable web page.")
                raw = response.read(MAX_SHARED_PAGE_BYTES + 1)
        except HTTPError as exc:
            raise SharedChatImportError(
                f"ChatGPT shared-link import failed with HTTP {exc.code}. Confirm the link is still public."
            ) from exc
        except URLError as exc:
            raise SharedChatImportError(
                "The Hub computer could not reach the ChatGPT shared link. Check its internet connection."
            ) from exc
        if len(raw) > MAX_SHARED_PAGE_BYTES:
            raise SharedChatImportError("That shared conversation is too large to import safely.")
        try:
            page = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SharedChatImportError("The shared conversation used an unreadable encoding.") from exc
        return self.extract(page)

    @classmethod
    def extract(cls, page):
        parser = _SharedPageParser()
        parser.feed(str(page or ""))
        messages = list(parser.messages)
        for script in parser.scripts:
            messages.extend(cls._messages_from_script(script))
        messages = cls._deduplicate_messages(messages)
        if messages:
            transcript = "\n\n".join(
                f"{role.capitalize()}: {content}" for role, content in messages
            )
            return transcript[:MAX_TRANSCRIPT_CHARS]

        visible = cls._clean_visible_text(parser.visible)
        if cls._looks_like_login_shell(visible):
            raise SharedChatImportError(
                "ChatGPT returned a login/navigation page instead of the shared conversation. "
                "Open the share link in an incognito window to confirm it is public, or paste the "
                "conversation text into Study notes."
            )
        if len(visible) < 120:
            raise SharedChatImportError(
                "The shared page opened, but its conversation text could not be extracted. "
                "Open the link in a browser to confirm it is public."
            )
        return visible[:MAX_TRANSCRIPT_CHARS]

    @staticmethod
    def _looks_like_login_shell(text):
        lowered = str(text or "").lower()
        shell_markers = (
            "get responses tailored to you",
            "log in to get answers based on saved chats",
            "sign up for free",
            "new chat search chats images apps deep research",
        )
        has_shell = any(marker in lowered for marker in shell_markers)
        has_conversation_marker = "user:" in lowered or "assistant:" in lowered
        return has_shell and not has_conversation_marker

    @classmethod
    def _messages_from_script(cls, script):
        candidates = []
        stripped = str(script or "").strip()
        if stripped:
            try:
                candidates.append(json.loads(stripped))
            except json.JSONDecodeError:
                pass
        for match in re.finditer(
            r"self\.__next_f\.push\(\[\d+,(\"(?:\\.|[^\"\\])*\")\]\)",
            stripped,
        ):
            try:
                decoded = json.loads(match.group(1))
                candidates.append(json.loads(decoded))
            except (json.JSONDecodeError, TypeError):
                continue
        messages = []
        for candidate in candidates:
            cls._walk_json(candidate, messages)
        return messages

    @classmethod
    def _walk_json(cls, value, messages):
        if isinstance(value, dict):
            role = ""
            author = value.get("author")
            if isinstance(author, dict):
                role = str(author.get("role", "")).lower()
            role = str(value.get("role", role)).lower()
            content = value.get("content")
            text = cls._content_text(content)
            if role in {"user", "assistant", "system"} and text:
                messages.append((role, text))
                return
            for nested in value.values():
                cls._walk_json(nested, messages)
        elif isinstance(value, list):
            for nested in value:
                cls._walk_json(nested, messages)

    @staticmethod
    def _content_text(content):
        if isinstance(content, str):
            return _clean_text(content)
        if isinstance(content, list):
            return _clean_text("\n".join(str(part) for part in content if isinstance(part, str)))
        if not isinstance(content, dict):
            return ""
        parts = content.get("parts")
        if isinstance(parts, list):
            return _clean_text("\n".join(str(part) for part in parts if isinstance(part, str)))
        text = content.get("text")
        return _clean_text(text) if isinstance(text, str) else ""

    @staticmethod
    def _deduplicate_messages(messages):
        result = []
        seen = set()
        for role, content in messages:
            clean = _clean_text(content)
            key = (role, clean)
            if not clean or key in seen:
                continue
            seen.add(key)
            result.append((role, clean))
        return result

    @staticmethod
    def _clean_visible_text(parts):
        ignored = {
            "chatgpt",
            "log in",
            "sign up",
            "report content",
            "terms of use",
            "privacy policy",
        }
        cleaned = []
        for part in parts:
            text = _clean_text(part)
            if not text or text.lower() in ignored:
                continue
            cleaned.append(text)
        return "\n".join(cleaned)


def _clean_text(value):
    text = html.unescape(str(value or ""))
    text = re.sub(r"[\t\r ]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
