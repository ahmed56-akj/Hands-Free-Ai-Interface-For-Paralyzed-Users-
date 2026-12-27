import ctypes
import subprocess
import sys
from typing import Tuple

IS_WINDOWS = sys.platform.startswith("win")


def lock_screen() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    try:
        ctypes.windll.user32.LockWorkStation()
        return True, "Screen locked"
    except Exception as e:
        return False, f"Failed to lock screen: {e}"


def shutdown_computer() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    try:
        subprocess.run(["shutdown", "/s", "/t", "10"], capture_output=True)
        return True, "Computer shutting down in 10s (run 'shutdown /a' in CMD to cancel)"
    except Exception as e:
        return False, f"Shutdown command failed: {e}"


def restart_computer() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    try:
        subprocess.run(["shutdown", "/r", "/t", "10"], capture_output=True)
        return True, "Computer restarting in 10s (run 'shutdown /a' in CMD to cancel)"
    except Exception as e:
        return False, f"Restart command failed: {e}"


def sleep_computer() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    try:
        subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], capture_output=True)
        return True, "System entering sleep mode"
    except Exception as e:
        return False, f"Failed to sleep computer: {e}"


def sign_out_computer() -> Tuple[bool, str]:
    if not IS_WINDOWS:
        return False, "Windows only"
    try:
        subprocess.run(["shutdown", "/l"], capture_output=True)
        return True, "Signing out user"
    except Exception as e:
        return False, f"Failed to sign out: {e}"
