import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import windows_ops


class BrowserAdapter:
    """Specialized adapter for Chrome, Edge, Firefox search boxes, address bars, and input fields."""

    @classmethod
    def insert_text(
        cls,
        text: str,
        target_role: str = "SEARCH_FIELD",
        submit: bool = False,
    ) -> Tuple[bool, str, str]:
        keywords = ["chrome", "edge", "firefox", "brave", "opera", "chromium"]
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("chrome")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate or launch Web Browser", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # 1. Address bar
        if target_role == "ADDRESS_BAR":
            KeyboardFallback.press_hotkey("alt+d")
            time.sleep(0.08)
            ok_paste, msg_paste = ClipboardInput.paste_text(text)
            if submit:
                KeyboardFallback.press_hotkey("enter")
            return ok_paste, f"Browser Address Bar: {msg_paste}", "clipboard"

        # 2. Search box (Google / YouTube / Web page search)
        elif target_role == "SEARCH_FIELD":
            # In YouTube / Google pressing '/' or 'Ctrl+E' focuses the search input
            KeyboardFallback.press_hotkey("/")
            time.sleep(0.06)
            focused = UIAutomationHelper.get_focused_control()
            if not focused or not UIAutomationHelper.is_control_writable(focused):
                # Fallback to browser omnibox search
                KeyboardFallback.press_hotkey("ctrl+e")
                time.sleep(0.06)

            ok_paste, msg_paste = ClipboardInput.paste_text(text)
            if submit:
                KeyboardFallback.press_hotkey("enter")
            return ok_paste, f"Browser Search: {msg_paste}", "clipboard"

        # 3. Form input / text field
        else:
            ok_paste, msg_paste = ClipboardInput.paste_text(text)
            return ok_paste, f"Browser Input: {msg_paste}", "clipboard"
