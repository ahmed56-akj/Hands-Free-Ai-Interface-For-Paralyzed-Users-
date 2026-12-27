import re
import time
from typing import Callable, Optional, Tuple, Any
from src.schema import CapabilityType
from src.config import CONFIRMATION_TIMEOUT_SEC

# Dangerous shell commands that require confirmation or rejection.
# Harmless commands like 'Format-Table' or 'Get-Process | Format-Table' must NOT be blocked.
DANGEROUS_SHELL_PATTERNS = [
    r"(?:^|[;&|]\s*)format(?:\.com)?\s+[a-zA-Z]:",
    r"\bdiskpart\b",
    r"\breg\s+delete\b",
    r"\brmdir\s+/[sS]\b",
    r"\brd\s+/[sS]\b",
    r"\bdel\s+/[fFqQsS]\b",
    r"\brm\s+-[rRfF]{1,3}\b",
    r"\btaskkill\s+/[fF]\b",
    r"\bStop-Process\b.*-Force",
    r"\bRemove-Item\b.*-Recurse",
    r"\bnet\s+user\b",
    r"\bvssadmin\s+delete\b",
    r"\bbcdedit\b",
]

# Approved English confirmation vocabulary (strict English only).
YES_WORDS = {
    "yes", "yeah", "yep", "confirm", "ok", "okay", "sure", "do it",
}

# Approved English cancellation vocabulary.
NO_WORDS = {
    "no", "nope", "cancel", "stop", "abort", "don't", "dont",
}


def is_destructive_action(capability: CapabilityType, params: dict) -> Tuple[bool, str]:
    """Returns (True, reason) if this action requires explicit user confirmation.

    RUN_COMMAND always requires confirmation, regardless of whether a blacklist matches.
    Administrative utilities (regedit, services, local security policy) also require confirmation.
    """
    if capability in (CapabilityType.DELETE_FILE, CapabilityType.DELETE_FOLDER):
        target = params.get("name") or params.get("target") or "file/folder"
        return True, f"delete {target}"

    if capability in (CapabilityType.SHUTDOWN, CapabilityType.RESTART):
        return True, f"{capability.value.lower()} the computer"

    if capability == CapabilityType.CLOSE_APPLICATION:
        app = params.get("name") or params.get("target") or "the application"
        return True, f"close {app}"

    # RUN_COMMAND must ALWAYS require confirmation, not only when a pattern matches.
    if capability == CapabilityType.RUN_COMMAND:
        cmd = str(params.get("command", "") or params.get("target", "")).strip()
        return True, f"execute command: {cmd[:40]}" if cmd else "execute command"

    # Administrative utilities require explicit confirmation.
    if capability in (CapabilityType.OPEN_REGISTRY_EDITOR, CapabilityType.OPEN_SERVICES):
        return True, f"open {capability.value.lower().replace('_', ' ')}"

    if capability in (CapabilityType.OPEN_APPLICATION, CapabilityType.START_APPLICATION):
        app = str(params.get("name") or params.get("target") or "").lower().strip()
        for sens_name, sens_label in [
            ("regedit", "registry editor"),
            ("registry editor", "registry editor"),
            ("services", "services"),
            ("services.msc", "services"),
            ("secpol.msc", "local security policy"),
            ("local security policy", "local security policy"),
        ]:
            if sens_name == app or (len(sens_name) > 3 and sens_name in app):
                return True, f"open {sens_label}"

    return False, ""


class ConfirmationManager:
    """Safely queues and manages high-impact or destructive actions requiring user confirmation."""

    def __init__(self, timeout_sec: float = CONFIRMATION_TIMEOUT_SEC):
        self.timeout_sec = timeout_sec
        self.pending_callback: Optional[Callable[[], Any]] = None
        self.pending_label: str = ""
        self.pending_time: float = 0.0

    def ask(self, label: str, callback: Callable[[], Any]) -> str:
        self.pending_label = label
        self.pending_callback = callback
        self.pending_time = time.time()
        return f"CONFIRM: Do you want to {label}? Say 'yes' or 'no' within {int(self.timeout_sec)}s."

    def has_pending(self) -> bool:
        if not self.pending_callback:
            return False
        if time.time() - self.pending_time > self.timeout_sec:
            self.clear()
            return False
        return True

    def clear(self) -> None:
        self.pending_callback = None
        self.pending_label = ""
        self.pending_time = 0.0

    def handle_reply(self, text: str) -> Optional[Tuple[bool, str]]:
        """Handles a spoken reply if confirmation is pending.

        Returns:
            (True, message)  if confirmed
            (False, message) if rejected/cancelled
            None             if no confirmation was pending or the reply wasn't recognized.

        Rules:
        - If ANY NO word appears in the reply, treat the response as NO (NO takes priority).
        - A response confirms ONLY if the whole cleaned reply is a YES phrase or at most 2 words, all YES words.
        - Sentences with extra/unrelated words (e.g. 'ok let me save first') must NOT confirm.
        - 'don't' is normalized before punctuation stripping so it matches accurately.
        """
        if not self.has_pending():
            return None

        raw = text.strip()
        if not raw:
            return None

        # Normalize "don't" BEFORE stripping punctuation so it matches "dont".
        norm = re.sub(r"\bdon't\b", "dont", raw, flags=re.I)
        clean = re.sub(r"[^\w\s]", " ", norm.lower()).strip()
        words = clean.split()

        if not words:
            return None

        cb = self.pending_callback
        label = self.pending_label

        # 1. NO rule: If ANY word is a NO word, cancel immediately.
        if any(w in NO_WORDS for w in words):
            self.clear()
            return False, f"Action cancelled: {label}"

        # 2. YES rule: The entire response must be an approved YES phrase,
        #    or at most 2 words where every word is an approved YES word.
        clean_phrase = " ".join(words)
        is_yes = False
        if clean_phrase in YES_WORDS:
            is_yes = True
        elif len(words) <= 2 and all(w in YES_WORDS for w in words):
            is_yes = True

        if is_yes:
            self.clear()
            try:
                result = cb() if cb else None
                return True, f"Confirmed and executed: {label} ({result or 'OK'})"
            except Exception as e:
                return False, f"Confirmed, but execution failed: {e}"

        return None