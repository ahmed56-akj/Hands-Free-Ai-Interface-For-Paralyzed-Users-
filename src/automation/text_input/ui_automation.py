import ctypes
from ctypes import wintypes
import time
from typing import Optional, List, Tuple
import uiautomation as auto

from src.automation.text_input.target_resolver import TargetRole

IS_WINDOWS = ctypes.sizeof(ctypes.c_void_p) == 8 or hasattr(ctypes, "windll")


class UIAutomationHelper:
    """Encapsulates Windows UI Automation (UIA) queries, inspection, focus, and value patterns."""

    @staticmethod
    def get_focused_control() -> Optional[auto.Control]:
        """Returns the currently focused UI Automation control."""
        try:
            return auto.GetFocusedControl()
        except Exception:
            return None

    @staticmethod
    def is_control_writable(control: auto.Control) -> bool:
        """Determines whether a control accepts text input."""
        if not control:
            return False
        try:
            if not control.IsEnabled:
                return False

            type_name = control.ControlTypeName
            # Standard editable control types
            if type_name in ("EditControl", "DocumentControl"):
                val_pat = control.GetValuePattern()
                if val_pat and getattr(val_pat, "IsReadOnly", False):
                    return False
                return True

            # Check if ValuePattern exists and is not read-only
            val_pat = control.GetValuePattern()
            if val_pat and not getattr(val_pat, "IsReadOnly", False):
                return True

            # Check if TextPattern exists
            text_pat = control.GetPattern(auto.PatternId.TextPattern)
            if text_pat:
                return True

            # If it's a CustomControl or PaneControl in known editors (VS Code Monaco, Word body, WPS)
            class_name = control.ClassName
            if any(cn in class_name for cn in ["_WwG", "RichEdit", "Edit", "Scintilla"]):
                return True

        except Exception:
            pass
        return False

    @staticmethod
    def read_control_text(control: auto.Control) -> Optional[str]:
        """Reads text/value from a control using ValuePattern, TextPattern, or Win32 WM_GETTEXT."""
        if not control:
            return None
        # 1. Try ValuePattern
        try:
            val_pat = control.GetValuePattern()
            if val_pat and val_pat.Value is not None:
                return str(val_pat.Value)
        except Exception:
            pass

        # 2. Try TextPattern (documents, word processors)
        try:
            text_pat = control.GetPattern(auto.PatternId.TextPattern)
            if text_pat:
                doc_range = text_pat.DocumentRange
                if doc_range:
                    return doc_range.GetText(-1)
        except Exception:
            pass

        # 3. Try LegacyIAccessiblePattern
        try:
            leg_pat = control.GetLegacyIAccessiblePattern()
            if leg_pat and leg_pat.Value is not None:
                return str(leg_pat.Value)
        except Exception:
            pass

        # 4. Try Win32 WM_GETTEXT via native handle
        hwnd = getattr(control, "NativeWindowHandle", 0)
        if hwnd and IS_WINDOWS:
            try:
                user32 = ctypes.windll.user32
                length = user32.SendMessageW(hwnd, 0x000E, 0, 0)  # WM_GETTEXTLENGTH
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.SendMessageW(hwnd, 0x000D, length + 1, buf)  # WM_GETTEXT
                    return buf.value
            except Exception:
                pass

        return None

    @staticmethod
    def set_control_text_via_pattern(control: auto.Control, text: str) -> bool:
        """Sets the control text directly using UIA ValuePattern if supported."""
        if not control:
            return False
        try:
            val_pat = control.GetValuePattern()
            if val_pat and not getattr(val_pat, "IsReadOnly", False):
                val_pat.SetValue(text)
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def find_target_control_in_window(hwnd: int, role: TargetRole) -> Optional[auto.Control]:
        """Locates the editable control inside a target window matching the requested role."""
        if not hwnd:
            return None
        try:
            window_ctrl = auto.ControlFromHandle(hwnd)
            if not window_ctrl:
                return None

            # 1. Document Editor (Word, WPS Writer, WordPad)
            if role == TargetRole.DOCUMENT_EDITOR:
                # Search for DocumentControl first
                doc = window_ctrl.DocumentControl()
                if doc.Exists(maxSearchSeconds=0.5):
                    return doc
                # Search for EditControl (Notepad, WordPad)
                edit = window_ctrl.EditControl()
                if edit.Exists(maxSearchSeconds=0.5):
                    return edit
                # Check for child window class _WwG (Word document canvas)
                for child in window_ctrl.GetChildren():
                    if "_WwG" in child.ClassName:
                        return child

            # 2. Code Editor (VS Code)
            elif role == TargetRole.CODE_EDITOR:
                doc = window_ctrl.DocumentControl()
                if doc.Exists(maxSearchSeconds=0.5):
                    return doc
                edit = window_ctrl.EditControl()
                if edit.Exists(maxSearchSeconds=0.5):
                    return edit

            # 3. Search Box / Address Bar
            elif role in (TargetRole.SEARCH_FIELD, TargetRole.ADDRESS_BAR):
                edits = window_ctrl.GetChildren()
                for c in edits:
                    if c.ControlTypeName == "EditControl":
                        return c

            # 4. General Edit Control
            else:
                edit = window_ctrl.EditControl()
                if edit.Exists(maxSearchSeconds=0.5):
                    return edit

        except Exception:
            pass
        return None

    @staticmethod
    def set_focus(control: auto.Control) -> bool:
        """Sets focus to the control via UIA and confirms."""
        if not control:
            return False
        try:
            control.SetFocus()
            time.sleep(0.05)
            return True
        except Exception:
            hwnd = getattr(control, "NativeWindowHandle", 0)
            if hwnd and IS_WINDOWS:
                try:
                    ctypes.windll.user32.SetFocus(hwnd)
                    return True
                except Exception:
                    pass
        return False
