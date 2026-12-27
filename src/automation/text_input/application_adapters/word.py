import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import windows_ops


class WordAdapter:
    """Specialized adapter for Microsoft Word, WPS Writer, and WordPad document bodies."""

    @staticmethod
    def is_word_com_available() -> bool:
        try:
            import win32com.client
            try:
                win32com.client.GetActiveObject("Word.Application")
                return True
            except Exception:
                pass
            app = win32com.client.Dispatch("Word.Application")
            return app is not None
        except Exception:
            return False

    @classmethod
    def insert_text(cls, text: str) -> Tuple[bool, str, str]:
        """Inserts text into Word document body and verifies presence."""
        # 1. Try Microsoft Word COM Automation
        try:
            import win32com.client
            word = None
            try:
                word = win32com.client.GetActiveObject("Word.Application")
            except Exception:
                try:
                    word = win32com.client.Dispatch("Word.Application")
                except Exception:
                    word = None

            if word:
                word.Visible = True
                if word.Documents.Count == 0:
                    word.Documents.Add()
                doc = word.ActiveDocument

                # Ensure document window is active
                try:
                    doc.ActiveWindow.Activate()
                except Exception:
                    pass

                # Insert text into selection/document
                word.Selection.TypeText(text)
                time.sleep(0.05)

                # Verify text exists in document content
                doc_text = doc.Content.Text
                if text.strip() in doc_text:
                    return True, "Word COM: Successfully inserted and verified text in document body", "com"
        except Exception:
            pass

        # 2. UI Automation / WPS Writer / WordPad Fallback
        keywords = ["word", "wps", "document", "writer", "wordpad"]
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("word")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate Word/WPS Writer window", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # Focus document canvas (_WwG in Word/WPS) or DocumentControl
        canvas_hwnd = windows_ops.find_child_window_by_class(hwnd, "_WwG")
        if canvas_hwnd:
            import ctypes
            ctypes.windll.user32.SetFocus(canvas_hwnd)
        else:
            doc_ctrl = UIAutomationHelper.find_target_control_in_window(hwnd, "DOCUMENT_EDITOR")
            if doc_ctrl:
                UIAutomationHelper.set_focus(doc_ctrl)

        time.sleep(0.05)
        # Paste text
        ok_paste, msg_paste = ClipboardInput.paste_text(text)
        time.sleep(0.08)

        # Verification: Read via UIA or selection copy
        focused = UIAutomationHelper.get_focused_control()
        content = UIAutomationHelper.read_control_text(focused) if focused else None
        if content and text.strip() in content:
            return True, "Word UIA: Inserted and verified text in document", "uia"

        return ok_paste, f"Word Paste: {msg_paste}", "clipboard"
