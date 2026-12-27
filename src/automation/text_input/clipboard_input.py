import time
from typing import Optional, Tuple
import pyautogui
import pyperclip

pyautogui.PAUSE = 0.0
pyautogui.FAILSAFE = False


class ClipboardInput:
    """Handles verbatim Unicode clipboard injection with key hold timing and clipboard state management."""

    @staticmethod
    def paste_text(text: str, restore_clipboard: bool = True) -> Tuple[bool, str]:
        """Places text on clipboard and injects via timed Ctrl+V key sequence."""
        if not text:
            return False, "Empty text provided"

        old_clipboard = None
        if restore_clipboard:
            try:
                old_clipboard = pyperclip.paste()
            except Exception:
                old_clipboard = None

        try:
            # 1. Copy exact verbatim text
            pyperclip.copy(text)
            time.sleep(0.04)

            # 2. Inject Ctrl+V with explicit key-down, hold, and key-up timings
            pyautogui.keyDown("ctrl")
            time.sleep(0.04)
            pyautogui.press("v")
            time.sleep(0.04)
            pyautogui.keyUp("ctrl")
            time.sleep(0.06)

            return True, f"Pasted text via clipboard ({len(text)} chars)"
        except Exception as e:
            return False, f"Clipboard paste failed: {e}"
        finally:
            if restore_clipboard and old_clipboard is not None:
                try:
                    time.sleep(0.2)
                    pyperclip.copy(old_clipboard)
                except Exception:
                    pass
