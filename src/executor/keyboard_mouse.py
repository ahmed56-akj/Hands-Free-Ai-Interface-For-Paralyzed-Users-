import ctypes
import sys
import time
from typing import List, Tuple
import pyautogui
import pyperclip

from src.executor.windows_ops import active_window_title, focus_window_by_keyword

IS_WINDOWS = sys.platform.startswith("win")
pyautogui.PAUSE = 0.0
pyautogui.FAILSAFE = False

# Windows SendInput ctypes Structures
_KEYUP = 0x0002
_UNICODE = 0x0004
_INPUT_TYPES = {}


def _get_input_structs():
    if not _INPUT_TYPES:
        WORD = ctypes.c_uint16
        DWORD = ctypes.c_uint32
        LONG = ctypes.c_int32
        PTR = ctypes.c_size_t

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", WORD),
                ("wScan", WORD),
                ("dwFlags", DWORD),
                ("time", DWORD),
                ("dwExtraInfo", PTR),
            ]

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", LONG),
                ("dy", LONG),
                ("mouseData", DWORD),
                ("dwFlags", DWORD),
                ("time", DWORD),
                ("dwExtraInfo", PTR),
            ]

        class HARDWAREINPUT(ctypes.Structure):
            _fields_ = [
                ("uMsg", DWORD),
                ("wParamL", WORD),
                ("wParamH", WORD),
            ]

        class _Union(ctypes.Union):
            _fields_ = [
                ("ki", KEYBDINPUT),
                ("mi", MOUSEINPUT),
                ("hi", HARDWAREINPUT),
            ]

        class INPUT(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [("type", DWORD), ("u", _Union)]

        _INPUT_TYPES["INPUT"] = INPUT
        _INPUT_TYPES["KEYBDINPUT"] = KEYBDINPUT
    return _INPUT_TYPES["INPUT"], _INPUT_TYPES["KEYBDINPUT"]


def _unicode_events(text: str) -> List[Tuple[int, int, int]]:
    """Encodes text as Windows UTF-16 Unicode key events."""
    events = []
    for ch in text.replace("\r\n", "\n"):
        if ch == "\n":
            events += [(0x0D, 0, 0), (0x0D, 0, _KEYUP)]
        elif ch == "\t":
            events += [(0x09, 0, 0), (0x09, 0, _KEYUP)]
        else:
            data = ch.encode("utf-16-le")
            for k in range(0, len(data), 2):
                unit = data[k] | (data[k + 1] << 8)
                events += [(0, unit, _UNICODE), (0, unit, _UNICODE | _KEYUP)]
    return events


def type_unicode_text(text: str) -> bool:
    """Sends verbatim Unicode characters directly to the focused Windows control. Returns False if blocked."""
    if not IS_WINDOWS:
        return False
    try:
        events = _unicode_events(text)
        INPUT, KEYBDINPUT = _get_input_structs()
        user32 = ctypes.windll.user32
        user32.SendInput.argtypes = (ctypes.c_uint32, ctypes.POINTER(INPUT), ctypes.c_int)
        user32.SendInput.restype = ctypes.c_uint32

        for start in range(0, len(events), 300):
            chunk = events[start : start + 300]
            arr = (INPUT * len(chunk))()
            for n, (vk, scan, flags) in enumerate(chunk):
                arr[n].type = 1  # INPUT_KEYBOARD
                arr[n].ki = KEYBDINPUT(vk, scan, flags, 0, 0)
            ret = user32.SendInput(len(chunk), arr, ctypes.sizeof(INPUT))
            if ret == 0:
                # SendInput was rejected (e.g. ERROR_ACCESS_DENIED / UIPI)
                return False
            time.sleep(0.005)
        return True
    except Exception:
        return False


def type_text(
    text: str,
    target: str = None,
    param: str = None,
    append_space: bool = False,
) -> Tuple[bool, str]:
    """Universal Voice Text Entry: types exact verbatim text into the requested target."""
    from src.executor import text_entry
    return text_entry.insert_text_at_target(text, target_hint=target, param=param, append_space=append_space)


def press_hotkey(spec: str) -> Tuple[bool, str]:
    """Presses a combination of keys (e.g. 'ctrl+c', 'alt+tab', 'win+shift+s')."""
    keys = [k.strip().lower() for k in spec.split("+")]
    if not keys or len(keys) > 4:
        return False, f"Invalid hotkey spec: {spec}"
    try:
        pyautogui.hotkey(*keys)
        return True, f"Pressed hotkey: {'+'.join(keys)}"
    except Exception as e:
        return False, f"Hotkey failed ({spec}): {e}"


def mouse_action(action: str) -> Tuple[bool, str]:
    act = action.lower().strip()
    if act in ("click", "left_click"):
        pyautogui.click()
        return True, "Mouse Left Click"
    elif act == "double_click":
        pyautogui.doubleClick()
        return True, "Mouse Double Click"
    elif act in ("right_click", "rightclick"):
        pyautogui.rightClick()
        return True, "Mouse Right Click"
    elif act == "middle_click":
        pyautogui.middleClick()
        return True, "Mouse Middle Click"
    return False, f"Unknown mouse action: {act}"


def scroll_mouse(direction: str = "down", amount: int = 600) -> Tuple[bool, str]:
    amt = max(100, min(2000, amount))
    if direction.lower() in ("down", "neeche", "bas"):
        pyautogui.scroll(-amt)
        return True, f"Scrolled down {amt}"
    else:
        pyautogui.scroll(amt)
        return True, f"Scrolled up {amt}"


def create_document() -> Tuple[bool, str]:
    """Creates a new document or presentation (Ctrl+N)."""
    return press_hotkey("ctrl+n")


def new_slide() -> Tuple[bool, str]:
    """Adds a new slide in PowerPoint (Ctrl+M)."""
    return press_hotkey("ctrl+m")


def save_document() -> Tuple[bool, str]:
    """Saves the current document (Ctrl+S)."""
    return press_hotkey("ctrl+s")


def save_document_as(filename: str = "") -> Tuple[bool, str]:
    """Invokes Save As dialog (F12) and optionally inputs the filename."""
    ok, msg = press_hotkey("f12")
    if not ok:
        ok, msg = press_hotkey("ctrl+shift+s")
    if filename:
        time.sleep(0.4)
        type_text(filename)
        time.sleep(0.2)
        press_hotkey("enter")
        return True, f"Saved document as: {filename}"
    return ok, "Opened Save As dialog"
