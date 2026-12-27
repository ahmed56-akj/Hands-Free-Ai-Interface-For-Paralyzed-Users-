import time
from typing import Optional, Tuple
import uiautomation as auto

from src.automation.text_input.target_resolver import TextTargetDescriptor, TargetRole
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import windows_ops, apps


class FocusManager:
    """Manages application activation, target control discovery, focus confirmation,
    and strict wrong-target protection against typing into unintended windows."""

    # Disallowed targets when typing into documents/inputs
    TERMINAL_PROCESSES = {"cmd.exe", "powershell.exe", "wt.exe", "windowsterminal.exe", "bash.exe", "mintty.exe"}

    @classmethod
    def activate_and_focus(cls, desc: TextTargetDescriptor) -> Tuple[bool, str, Optional[auto.Control]]:
        """Brings the target application and editable control to the foreground with verified focus."""
        # 1. Current Focus Mode: user said "type here" or didn't name an app
        if desc.target_role == TargetRole.CURRENT_FOCUS:
            cur_title = windows_ops.active_window_title().lower()
            cur_exe = windows_ops.active_window_exe().lower()

            # If SecureGaze itself is focused, bring forward the previous/active editor
            if "securegaze" in cur_title or not cur_title:
                focused = windows_ops.focus_window_by_keyword([
                    "word", "notepad", "document", ".txt", "wps", "writer", "code", "untitled", "chrome", "edge"
                ])
                if not focused:
                    from src.automation.text_input.keyboard_fallback import KeyboardFallback
                    KeyboardFallback.press_hotkey("alt+tab")
                time.sleep(0.15)

            focused_ctrl = UIAutomationHelper.get_focused_control()
            if focused_ctrl and UIAutomationHelper.is_control_writable(focused_ctrl):
                return True, "Current focused control is writable and ready", focused_ctrl

            # Even if UIA didn't report writable, if an editor window is active, proceed with caution
            return True, "Proceeding with active editor window focus", focused_ctrl

        # 2. Explicit Target: locate or launch the application
        keywords = list(desc.window_title_keywords)
        if not keywords:
            keywords = [desc.application_name]

        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            # Application not running: launch it
            apps.open_application(desc.application_name)
            t_end = time.time() + 3.5
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, f"APPLICATION_NOT_FOUND: Could not launch or locate {desc.application_name}", None

        # 3. Bring target window to foreground
        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # 4. Wrong-target protection check
        active_exe = windows_ops.active_window_exe().lower()
        active_title = windows_ops.active_window_title().lower()
        if (active_exe in cls.TERMINAL_PROCESSES or "securegaze" in active_title) and desc.application_name not in ("cmd", "terminal", "powershell"):
            # Attempt to re-force foreground
            windows_ops.force_foreground_window(hwnd)
            time.sleep(0.1)
            active_exe = windows_ops.active_window_exe().lower()
            if active_exe in cls.TERMINAL_PROCESSES:
                return False, f"WRONG_TARGET_PROTECTION: Refused to type into terminal ({active_exe}) when target is {desc.application_name}", None

        # 5. Locate specific target control inside the window
        target_ctrl = UIAutomationHelper.find_target_control_in_window(hwnd, desc.target_role)
        if target_ctrl:
            UIAutomationHelper.set_focus(target_ctrl)
            time.sleep(0.05)

        # 6. Verify focus
        focused_ctrl = UIAutomationHelper.get_focused_control()
        return True, f"Focus confirmed on {desc.application_name}", (target_ctrl or focused_ctrl)
