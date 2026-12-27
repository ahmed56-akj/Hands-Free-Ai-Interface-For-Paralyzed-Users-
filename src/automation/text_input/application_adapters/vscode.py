import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import windows_ops


class VSCodeAdapter:
    """Specialized adapter for Visual Studio Code editor surface with wrong-panel protection."""

    @classmethod
    def insert_text(cls, text: str) -> Tuple[bool, str, str]:
        keywords = ["visual studio code", "code - oss", "code"]
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("code")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate or launch VS Code", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # Inspect current focused control to verify we don't type into terminal or command palette
        focused = UIAutomationHelper.get_focused_control()
        if focused:
            f_name = (focused.Name or "").lower()
            # Wrong-target protection inside VS Code: avoid terminal or search
            if "terminal" in f_name or "command palette" in f_name or "find" in f_name:
                from src.automation.text_input.keyboard_fallback import KeyboardFallback
                # Press Ctrl+1 to focus first editor group
                KeyboardFallback.press_hotkey("ctrl+1")
                time.sleep(0.1)

        # Insert text via Clipboard paste
        ok_paste, msg_paste = ClipboardInput.paste_text(text)
        return ok_paste, f"VS Code Editor: {msg_paste}", "clipboard"
