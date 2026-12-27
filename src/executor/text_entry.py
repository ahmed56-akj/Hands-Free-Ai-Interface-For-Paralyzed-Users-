import ctypes
from ctypes import wintypes
from enum import Enum
import os
import re
import sys
import time
from typing import Optional, Tuple
import pyautogui
import pyperclip

from src.executor import apps
from src.executor import windows_ops

IS_WINDOWS = sys.platform.startswith("win")
pyautogui.PAUSE = 0.0
pyautogui.FAILSAFE = False


class TargetType(str, Enum):
    CURRENT_CURSOR = "current_cursor"
    WORD_DOCUMENT = "word_document"
    NOTEPAD = "notepad"
    EXCEL_CELL = "excel_cell"
    POWERPOINT_TITLE = "powerpoint_title"
    BROWSER_SEARCH = "browser_search"
    ADDRESS_BAR = "address_bar"
    FILE_NAME_FIELD = "file_name_field"
    GENERIC_EDITOR = "generic_editor"


def resolve_input_target(hint: Optional[str]) -> Tuple[bool, TargetType, str]:
    """Resolves target string hint into a known TargetType.
    Returns (is_explicit, TargetType, canonical_target_name)."""
    if not hint:
        return False, TargetType.CURRENT_CURSOR, "current_cursor"

    h = str(hint).strip().lower()
    h = re.sub(r"[^\w ]", "", h).strip()

    # Word / Word Document / WPS Writer / WordPad
    if any(k in h for k in [
        "word", "words file", "word file", "winword", "doc", "docx",
        "wps writer", "wpsdocs", "wordpad", "ورڈ", "وورد"
    ]):
        return True, TargetType.WORD_DOCUMENT, "word"

    # Notepad / Text File
    if any(k in h for k in [
        "notepad", "txt file", "txt", "text file", "textfile", "note pad",
        "نوٹ پیڈ", "المفكرة", "记事本"
    ]):
        return True, TargetType.NOTEPAD, "notepad"

    # Excel / Spreadsheet
    if any(k in h for k in [
        "excel", "sheet", "sheets", "spreadsheet", "cell", "ایکسل"
    ]):
        return True, TargetType.EXCEL_CELL, "excel"

    # PowerPoint / Presentation
    if any(k in h for k in [
        "powerpoint", "powerpnt", "ppt", "slide", "slides", "presentation", "پاور پوائنٹ"
    ]):
        return True, TargetType.POWERPOINT_TITLE, "powerpoint"

    # Browser Search Box
    if any(k in h for k in [
        "search box", "search bar", "search field", "google search", "youtube search"
    ]):
        return True, TargetType.BROWSER_SEARCH, "search_box"

    # Address Bar
    if any(k in h for k in [
        "address bar", "url bar", "url", "address"
    ]):
        return True, TargetType.ADDRESS_BAR, "address_bar"

    # File Name Field
    if any(k in h for k in [
        "file name", "filename", "save as"
    ]):
        return True, TargetType.FILE_NAME_FIELD, "file_name"

    # Current Cursor
    if h in ("current_cursor", "cursor", "here", "current", "this"):
        return False, TargetType.CURRENT_CURSOR, "current_cursor"

    return False, TargetType.CURRENT_CURSOR, h


def _wait_for_window_and_focus(keywords: list, max_wait_sec: float = 3.0) -> int:
    """Polls until a window matching any keyword is visible and brings it to the foreground."""
    if not IS_WINDOWS:
        return 0
    t_end = time.time() + max_wait_sec
    while time.time() < t_end:
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if hwnd:
            windows_ops.force_foreground_window(hwnd)
            return hwnd
        time.sleep(0.1)
    return 0


def ensure_target_ready_and_focused(target_type: TargetType, param: Optional[str] = None) -> bool:
    """Ensures that the requested input target application is running, brought to foreground,
    and has its active text editing surface focused ready for keystrokes."""
    if not IS_WINDOWS:
        return True

    if target_type == TargetType.WORD_DOCUMENT:
        # Check if Word / WPS / WordPad is already open
        word_keywords = ["word", "wps", "document", "writer", "wordpad"]
        hwnd = windows_ops.find_window_by_keyword(word_keywords)
        is_fresh_launch = False
        if not hwnd:
            # Not running: launch Word (or WPS Office / WordPad fallback)
            ok, _ = apps.open_application("word")
            if not ok:
                apps.open_application("wps office")
            hwnd = _wait_for_window_and_focus(word_keywords, max_wait_sec=3.5)
            is_fresh_launch = True
        else:
            windows_ops.force_foreground_window(hwnd)

        if not hwnd:
            return False

        time.sleep(0.15)
        # Check for Word document canvas class _WwG
        canvas_hwnd = windows_ops.find_child_window_by_class(hwnd, "_WwG")
        if canvas_hwnd:
            ctypes.windll.user32.SetFocus(canvas_hwnd)
        elif is_fresh_launch:
            # Fresh launch might show template gallery or start screen; send Ctrl+N for blank document
            time.sleep(0.3)
            pyautogui.hotkey("ctrl", "n")
            time.sleep(0.2)
        return True

    elif target_type == TargetType.NOTEPAD:
        notepad_keywords = ["notepad", "untitled", ".txt"]
        hwnd = windows_ops.find_window_by_keyword(notepad_keywords)
        if not hwnd:
            apps.open_application("notepad")
            hwnd = _wait_for_window_and_focus(notepad_keywords, max_wait_sec=2.5)
        else:
            windows_ops.force_foreground_window(hwnd)

        if not hwnd:
            return False

        time.sleep(0.1)
        # Focus Edit or RichEdit control if found
        for cls in ("Edit", "RichEditD2DPT", "RICHEDIT50W"):
            edit_hwnd = windows_ops.find_child_window_by_class(hwnd, cls)
            if edit_hwnd:
                ctypes.windll.user32.SetFocus(edit_hwnd)
                break
        return True

    elif target_type == TargetType.EXCEL_CELL:
        excel_keywords = ["excel", "wps sheets", "spreadsheet"]
        hwnd = windows_ops.find_window_by_keyword(excel_keywords)
        if not hwnd:
            apps.open_application("excel")
            hwnd = _wait_for_window_and_focus(excel_keywords, max_wait_sec=3.5)
        else:
            windows_ops.force_foreground_window(hwnd)

        if not hwnd:
            return False

        time.sleep(0.15)
        # If specific cell requested (e.g. 'A1'), press Ctrl+G, type cell, press enter
        if param:
            pyautogui.hotkey("ctrl", "g")
            time.sleep(0.1)
            pyperclip.copy(param)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.05)
            pyautogui.press("enter")
            time.sleep(0.1)
        return True

    elif target_type == TargetType.POWERPOINT_TITLE:
        ppt_keywords = ["powerpoint", "wps slides", "presentation"]
        hwnd = windows_ops.find_window_by_keyword(ppt_keywords)
        if not hwnd:
            apps.open_application("powerpoint")
            hwnd = _wait_for_window_and_focus(ppt_keywords, max_wait_sec=3.5)
        else:
            windows_ops.force_foreground_window(hwnd)

        if not hwnd:
            return False

        time.sleep(0.15)
        # Select title placeholder on slide
        pyautogui.press("esc")
        pyautogui.press("tab")
        time.sleep(0.05)
        return True

    elif target_type == TargetType.BROWSER_SEARCH:
        browser_keywords = ["chrome", "edge", "firefox", "brave", "opera"]
        hwnd = windows_ops.find_window_by_keyword(browser_keywords)
        if hwnd:
            windows_ops.force_foreground_window(hwnd)
            time.sleep(0.1)
        pyautogui.press("/")
        return True

    elif target_type == TargetType.ADDRESS_BAR:
        pyautogui.hotkey("alt", "d")
        time.sleep(0.05)
        return True

    elif target_type == TargetType.FILE_NAME_FIELD:
        pyautogui.hotkey("alt", "n")
        time.sleep(0.05)
        return True

    elif target_type == TargetType.CURRENT_CURSOR:
        # If SecureGaze AI interface or empty title is active, switch to target editor
        cur_title = windows_ops.active_window_title().lower()
        if "securegaze" in cur_title or not cur_title:
            focused = windows_ops.focus_window_by_keyword([
                "word", "notepad", "document", ".txt", "wps", "writer", "code", "untitled", "chrome", "edge"
            ])
            if not focused:
                pyautogui.hotkey("alt", "tab")
            time.sleep(0.15)
        return True

    return True


def insert_text_at_target(
    text: str,
    target_hint: Optional[str] = None,
    param: Optional[str] = None,
    append_space: bool = False,
) -> Tuple[bool, str]:
    """Universal Voice Text Entry: inserts exact verbatim text into the requested target using UniversalTextEngine."""
    raw_text = str(text).strip()
    if not raw_text:
        return False, "No text provided to insert"

    out_text = (text + " ") if append_space else text
    from src.automation.text_input.universal_text_engine import get_universal_text_engine
    engine = get_universal_text_engine()
    ok, msg = engine.insert_text(out_text, target=target_hint, cell=param)
    return ok, msg
