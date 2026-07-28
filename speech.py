import platform
import re
import subprocess
import threading

from settings import ENABLE_WORD_SPEECH, SPEECH_RATE, SPEECH_VOLUME


class SpeechManager:
    def __init__(self):
        self.enabled = ENABLE_WORD_SPEECH and platform.system() == "Windows"
        self.last_word = ""
        self._lock = threading.Lock()

    def speak_word(self, word: str) -> None:
        if not self.enabled:
            return
        clean = self.clean_word(word)
        if not clean:
            return
        with self._lock:
            self.last_word = clean
        thread = threading.Thread(target=self._speak_windows, args=(clean,), daemon=True)
        thread.start()

    def clean_word(self, word: str) -> str:
        return re.sub(r"[^A-Za-z '\\-]", "", word).strip()

    def _speak_windows(self, word: str) -> None:
        safe_word = word.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$speaker.Rate = {int(SPEECH_RATE)}; "
            f"$speaker.Volume = {int(SPEECH_VOLUME)}; "
            f"$speaker.Speak('{safe_word}');"
        )
        startupinfo = None
        creationflags = 0
        if hasattr(subprocess, "STARTUPINFO"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                startupinfo=startupinfo,
                creationflags=creationflags,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            self.enabled = False
