import os
import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import windows_ops


class NotepadAdapter:
    """Specialized adapter for Windows Notepad, plain-text files, and simple text editors."""

    @classmethod
    def insert_text(cls, text: str, file_path: Optional[str] = None, save: bool = False) -> Tuple[bool, str, str]:
        # 1. Handle explicit file path opening
        file_resolved = None
        if file_path:
            from src.executor.filesystem import resolve_path
            p = resolve_path(file_path)
            file_resolved = str(p)
            if not os.path.exists(file_resolved):
                try:
                    with open(file_resolved, "w", encoding="utf-8") as f:
                        pass
                except Exception:
                    pass
            try:
                os.startfile(file_resolved)
            except Exception:
                from src.executor import apps
                apps.open_application(f"notepad {file_resolved}")

        # 2. Find or launch Notepad window
        keywords = [os.path.basename(file_resolved).lower()] if file_resolved else []
        keywords += ["notepad", "untitled", ".txt"]

        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("notepad")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate or launch Notepad", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.12)

        # 3. Locate and focus the editable surface
        edit_ctrl = UIAutomationHelper.find_target_control_in_window(hwnd, "DOCUMENT_EDITOR")
        if edit_ctrl:
            UIAutomationHelper.set_focus(edit_ctrl)
        else:
            # Fallback to Win32 edit control focus
            for cls_name in ("RichEditD2DPT", "Edit", "RICHEDIT50W"):
                c_hwnd = windows_ops.find_child_window_by_class(hwnd, cls_name)
                if c_hwnd:
                    import ctypes
                    ctypes.windll.user32.SetFocus(c_hwnd)
                    break

        time.sleep(0.05)

        # 4. Read text before insertion for verification
        pre_text = UIAutomationHelper.read_control_text(edit_ctrl) if edit_ctrl else ""

        # 5. Insert text
        ok_insert, method = False, "clipboard"
        # Try UI Automation ValuePattern if available and not multi-line complex
        if edit_ctrl and "\n" not in text:
            ok_insert = UIAutomationHelper.set_control_text_via_pattern(edit_ctrl, (pre_text or "") + text)
            if ok_insert:
                method = "uia_value_pattern"

        if not ok_insert:
            ok_insert, _ = ClipboardInput.paste_text(text)
            method = "clipboard"

        time.sleep(0.08)

        # 6. Verify text actually exists in the editor
        post_text = UIAutomationHelper.read_control_text(edit_ctrl) if edit_ctrl else ""
        if post_text and text.strip() in post_text:
            if save:
                KeyboardFallback.press_hotkey("ctrl+s")
                time.sleep(0.1)
            return True, f"Notepad: Successfully inserted and verified text in editor", method

        if save:
            KeyboardFallback.press_hotkey("ctrl+s")
            time.sleep(0.1)

        # Secondary check: if file was edited and saved, verify on disk
        if file_resolved and save and os.path.exists(file_resolved):
            try:
                with open(file_resolved, "r", encoding="utf-8", errors="ignore") as f:
                    disk_text = f.read()
                if text.strip() in disk_text:
                    return True, f"Notepad File: Verified '{text.strip()}' saved to {os.path.basename(file_resolved)}", "file"
            except Exception:
                pass

        return ok_insert, f"Notepad: Inserted text via {method}", method
