import re
import time
import zlib
from typing import Tuple
from src.config import STT_MIN_CONFIDENCE, DUPLICATE_WINDOW_SEC

# English speech fillers
FILLERS = {"uh", "um", "ah", "hmm", "mm", "huh", "oh", "eh"}

# English hallucination phrases common to Whisper on low audio/silence
HALLUCINATIONS = {
    "you",
    "thank you",
    "thanks for watching",
    "bye",
    "bye bye",
    "thank you for watching",
    "subtitles by",
    "please subscribe",
    "subscribe",
    "like and subscribe",
    "amara.org",
    "translated by",
    "watching",
    "see you next time",
    "see you soon",
    "thank you very much",
    "thanks",
    "peace",
    "the end",
}


def is_noise_or_hallucination(
    text: str,
    confidence: float,
    spoken_seconds: float,
    min_confidence: float = STT_MIN_CONFIDENCE,
) -> bool:
    """Returns True if the transcribed text is background noise, breath, or hallucination.
    Non-English transcripts containing non-ASCII alphabetic characters are rejected as noise."""
    t = text.strip()
    if not t:
        return True

    # Punctuation or bracket-only noise (e.g. '.', '...', '[music]', '(cough)')
    if re.match(r"^[\s.,!?;:\-_'\"/\\~`^&*()+=\[\]{}<>|]+$", t):
        return True
    if re.match(r"^\[.+\]$|^\(.+\)$|^\*.+\*$", t):
        return True

    # Reject non-English transcripts containing non-ASCII alphabetic characters
    # (e.g. Urdu, Arabic, Chinese, Cyrillic, Hindi, accented characters)
    # Does NOT reject normal English punctuation, numbers, symbols, or valid ASCII commands.
    if any(c.isalpha() and ord(c) > 127 for c in t):
        return True

    plain = re.sub(r"[^\w\s]", "", t.lower()).strip()

    if not plain or plain in FILLERS:
        return True

    if plain in HALLUCINATIONS:
        return True

    # Check for hallucination substrings
    for h in HALLUCINATIONS:
        if len(h) > 5 and h in plain:
            return True

    # Confidence check
    if confidence < min_confidence:
        return True

    toks = plain.split()

    # Looping repeated phrases (e.g. "thank you thank you thank you")
    if len(toks) >= 4 and (len(set(toks)) / len(toks)) < 0.35:
        return True

    # High compression ratio check for repetition loops
    raw = t.encode("utf-8")
    if len(raw) > 35 and len(raw) / max(1, len(zlib.compress(raw))) > 2.5:
        return True

    # Micro noise blip (<0.4s, 1 tiny word)
    if spoken_seconds < 0.4 and len(toks) <= 1 and len(plain) <= 3:
        return True

    return False


# Non-English / Roman Urdu / Hindi markers to reject
ROMAN_URDU_MARKERS = {
    # Roman Urdu verbs
    "kholo", "khol", "kholna", "kholnaa", "kholdo", "kholde",
    "likho", "likh", "likhna", "likhdo", "likhde",
    "banao", "bana", "banaoo", "banaye", "banado", "banade",
    "chalao", "chala", "chalaoo", "chalado", "chalade",
    "dhoondo", "dhoond", "talash", "dhundo", "dhund",
    "hatao", "mitao", "mita", "mitado",
    "barhao", "ghatao", "barha", "ghata",
    "roko", "chhoro", "dabao", "bhejo",
    "karo", "kardo", "karna", "karein", "kijiye", "kar",
    # Pronouns & determiners
    "mera", "meri", "mere", "apna", "apni", "apne",
    "humara", "tumhara", "aapka", "aapki", "aapke",
    "iska", "uski", "unka", "inhe", "unhe", "isay", "usay",
    "yeh", "woh", "ye", "wo",
    # Question words
    "kyun", "kaise", "kahan", "kitna", "kitni",
    # Postpositions, fillers & adverbs
    "mein", "andar", "baad", "pehle",
    "dikhao", "suno", "dekho", "zara", "yaar", "bhai",
    "kariye", "kare", "bolo", "batao",
}

ROMAN_URDU_PHRASES = [
    "band karo", "band kar", "band kar do", "band kr", "band kardo",
    "khol do", "khol de", "khol kar",
    "likh do", "likh de", "likh kar",
    "bana do", "bana de", "bana kar",
    "chala do", "chala de",
    "talash karo", "dhoond do", "dhund do",
    "kam karo", "kam kar",
    "barha do", "hata do", "mita do",
    "aur phir", "uske baad", "is ke baad",
    "theek hai", "kya haal", "kaise ho",
    "open karo", "open kar do", "open kardo",
    "close karo", "close kar do", "close kardo",
]

ENGLISH_ACTION_KEYWORDS = {
    "open", "launch", "start", "run", "close", "quit", "exit", "kill", "shut",
    "shutdown", "restart", "reboot", "lock", "sleep", "sign out", "logout",
    "create", "make", "new", "delete", "remove", "erase", "search", "find",
    "google", "youtube", "type", "write", "insert", "press", "click", "hit", "scroll",
    "select", "copy", "paste", "cut", "undo", "redo", "minimize", "maximize",
    "restore", "switch", "mute", "unmute", "volume", "increase", "decrease",
    "up", "down", "save", "next", "previous", "screenshot", "zoom", "freeze",
    "resume", "back", "forward", "refresh", "reload", "enter", "escape", "tab",
    "space", "folder", "drive", "file", "window", "tabs", "app", "application"
}


def validate_english_command(text: str) -> Tuple[bool, str]:
    """Validates that spoken speech is an actionable English command.
    Enforces English-only: rejects Roman Urdu, non-ASCII scripts, and conversational chatter."""
    raw = text.strip()
    if not raw:
        return False, "Empty transcript"

    # Non-ASCII alphabetic character check (rejects non-English scripts)
    if any(c.isalpha() and ord(c) > 127 for c in raw):
        return False, "Non-English command rejected: non-ASCII characters detected"

    # Tokenize words
    words = re.findall(r"\b[a-zA-Z]+\b", raw.lower())
    if not words:
        return False, "No English words found in speech"

    # Check for Roman Urdu / Hindi markers
    for w in words:
        if w in ROMAN_URDU_MARKERS:
            return False, f"Non-English command rejected: Roman Urdu/Hindi word '{w}' detected"

    raw_lower = raw.lower()
    for phrase in ROMAN_URDU_PHRASES:
        if phrase in raw_lower:
            return False, f"Non-English command rejected: Roman Urdu phrase '{phrase}' detected"

    # Check for actionable English structure
    has_action = any(w in ENGLISH_ACTION_KEYWORDS for w in words)
    if not has_action:
        if not re.search(r"\b(?:open|close|minimize|maximize|scroll|press|click|go|refresh|write|type|search|save|lock|sleep|volume)\b", raw_lower):
            return False, "Casual conversation or no actionable English command detected"

    return True, "Valid English command"


class DuplicateDetector:
    """Ensures each unique speech segment executes at most once and prevents repeats."""

    def __init__(self, window_sec: float = DUPLICATE_WINDOW_SEC):
        self.window_sec = window_sec
        self.last_text: str = ""
        self.last_time: float = 0.0
        self.segment_id: int = 0
        self.executed_commands: dict = {}

    def next_segment_id(self) -> int:
        self.segment_id += 1
        return self.segment_id

    def is_duplicate(self, text: str) -> bool:
        key = re.sub(r"[^\w\s]", "", text.lower()).strip()
        now = time.time()
        if not key:
            return True

        if key == self.last_text and (now - self.last_time < self.window_sec):
            return True

        if key in self.executed_commands:
            last_exec = self.executed_commands[key]
            if now - last_exec < self.window_sec:
                return True

        self.last_text = key
        self.last_time = now
        return False

    def mark_executed(self, text: str) -> None:
        key = re.sub(r"[^\w\s]", "", text.lower()).strip()
        if key:
            self.executed_commands[key] = time.time()
            self.last_text = key
            self.last_time = time.time()

    def reset(self) -> None:
        self.last_text = ""
        self.last_time = 0.0
        self.executed_commands.clear()
