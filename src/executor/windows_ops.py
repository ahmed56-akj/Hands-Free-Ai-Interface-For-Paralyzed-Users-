import ctypes
from ctypes import wintypes
import os
import sys
from typing import Tuple

IS_WINDOWS = sys.platform.startswith("win")

# Win32 Constants
SW_HIDE = 0
SW_NORMAL = 1
SW_SHOWMINIMIZED = 2
SW_MAXIMIZE = 3
SW_SHOWNOACTIVATE = 4
SW_SHOW = 5
SW_MINIMIZE = 6
SW_RESTORE = 9
WM_CLOSE = 0x0010


def get_foreground_hwnd() -> int:
    if not IS_WINDOWS:
        return 0
    return ctypes.windll.user32.GetForegroundWindow()


def force_foreground_window(hwnd: int) -> bool:
    """Forces target window to the foreground reliably from any thread using Win32 API."""
    if not IS_WINDOWS or not hwnd:
        return False
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    fg_hwnd = user32.GetForegroundWindow()
    if fg_hwnd == hwnd:
        return True

    # Check if window is minimized and restore it
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, SW_SHOW)

    # Attach current thread input to foreground thread to bypass Windows UI foreground lock
    fg_pid = wintypes.DWORD()
    fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(fg_pid)) if fg_hwnd else 0
    cur_tid = kernel32.GetCurrentThreadId()

    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))

    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.SetFocus(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, fg_tid, False)

    # Secondary check: if still not active, send Alt key pulse to unlock foreground lock timeout
    if user32.GetForegroundWindow() != hwnd:
        user32.keybd_event(0x12, 0, 0, 0)  # VK_MENU down
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.keybd_event(0x12, 0, 2, 0)  # VK_MENU up
        user32.SetFocus(hwnd)

    return user32.GetForegroundWindow() == hwnd


def find_window_by_keyword(keywords: list) -> int:
    """Finds an open window matching any keyword (e.g. 'Word', 'Notepad', '.txt') and returns its HWND."""
    if not IS_WINDOWS:
        return 0
    user32 = ctypes.windll.user32
    target_hwnd = 0

    def enum_proc(hwnd, lParam):
        nonlocal target_hwnd
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value.lower()
                for kw in keywords:
                    if kw.lower() in title and "securegaze" not in title:
                        target_hwnd = hwnd
                        return False
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
    return target_hwnd


def find_child_window_by_class(parent_hwnd: int, class_name: str) -> int:
    """Recursively searches for a child window with a specific window class (e.g. '_WwG' or 'Edit')."""
    if not IS_WINDOWS or not parent_hwnd:
        return 0
    user32 = ctypes.windll.user32
    matched_hwnd = 0
    target_class = class_name.lower()

    def enum_child_proc(hwnd, lParam):
        nonlocal matched_hwnd
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        if buf.value.lower() == target_class:
            matched_hwnd = hwnd
            return False
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    user32.EnumChildWindows(parent_hwnd, WNDENUMPROC(enum_child_proc), 0)
    return matched_hwnd


def focus_window_by_keyword(keywords: list) -> bool:
    """Finds an open window matching any keyword (e.g. 'Word', 'Notepad', '.txt') and brings it to the foreground."""
    hwnd = find_window_by_keyword(keywords)
    if hwnd:
        return force_foreground_window(hwnd)
    return False


def active_window_title() -> str:
    """Returns the title of the front window."""
    if not IS_WINDOWS:
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value
    except Exception:
        return ""


def active_window_exe() -> str:
    """Returns the process image name of the front window (e.g. 'chrome.exe', 'code.exe')."""
    if not IS_WINDOWS:
        return ""
    try:
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        hwnd = user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ""
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
        kernel32.CloseHandle(handle)
        return os.path.basename(buf.value).lower()
    except Exception:
        return ""


def minimize_active_window() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False, "No active window"
    ctypes.windll.user32.ShowWindow(hwnd, SW_MINIMIZE)
    return True, "Minimized active window"


def maximize_active_window() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False, "No active window"
    ctypes.windll.user32.ShowWindow(hwnd, SW_MAXIMIZE)
    return True, "Maximized active window"


def restore_active_window() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False, "No active window"
    ctypes.windll.user32.ShowWindow(hwnd, SW_RESTORE)
    return True, "Restored active window"


def close_active_window() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False, "No active window"
    ctypes.windll.user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return True, "Closed active window"


def snap_window(direction: str) -> Tuple[bool, str]:
    """Snaps the active window to the left or right half of the primary monitor."""
    if not IS_WINDOWS:
        return False, "Windows only"
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False, "No active window"

    user32 = ctypes.windll.user32
    screen_w = user32.GetSystemMetrics(0)  # SM_CXSCREEN
    screen_h = user32.GetSystemMetrics(1)  # SM_CYSCREEN

    # Restore first in case maximized
    user32.ShowWindow(hwnd, SW_RESTORE)

    half_w = screen_w // 2
    if direction.lower() == "left":
        user32.MoveWindow(hwnd, 0, 0, half_w, screen_h, True)
        return True, "Snapped window left"
    elif direction.lower() == "right":
        user32.MoveWindow(hwnd, half_w, 0, half_w, screen_h, True)
        return True, "Snapped window right"
    return False, f"Unknown snap direction: {direction}"
