import ctypes
import sys
import time
from typing import List, Tuple
import pyautogui

IS_WINDOWS = sys.platform.startswith("win")
pyautogui.PAUSE = 0.0
pyautogui.FAILSAFE = False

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


class KeyboardFallback:
    """Sends verbatim keystrokes or hotkeys to the focused Windows control."""

    @staticmethod
    def type_unicode_text(text: str) -> bool:
        """Sends verbatim Unicode characters directly via SendInput. Returns False if blocked."""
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
                    return False
                time.sleep(0.005)
            return True
        except Exception:
            return False

    @staticmethod
    def press_hotkey(hotkey: str) -> bool:
        """Presses hotkey combinations like 'ctrl+n', 'ctrl+g', 'alt+d', 'enter', 'tab'."""
        try:
            parts = [p.strip().lower() for p in hotkey.split("+")]
            if len(parts) == 1:
                pyautogui.press(parts[0])
            else:
                pyautogui.hotkey(*parts)
            time.sleep(0.05)
            return True
        except Exception:
            return False
