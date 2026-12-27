import os
import sys
import time
from typing import Tuple, List

# Ensure safe console printing on Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from src.schema import ActionItem, CapabilityType
from src.context import ContextManager
from src.safety import ConfirmationManager, is_destructive_action
from src.executor import apps
from src.executor import windows_ops
from src.executor import filesystem
from src.executor import web_browser
from src.executor import keyboard_mouse
from src.executor import system_power
from src.executor import windows_settings
from src.executor import shell_runner
from src.routing.target_resolver import resolve_app_name


class CapabilityDispatcher:
    """Dispatches capability actions to concrete Windows automation services with safety,
    inter-step context passing, and result verification."""

    def __init__(self, context: ContextManager, confirmation: ConfirmationManager):
        self.context = context
        self.confirmation = confirmation

    def dispatch(self, action: ActionItem) -> Tuple[bool, str]:
        cap = action.capability

        # 1. Safety check: does this capability require user confirmation?
        #    Typing text must never trigger destructive-action prompts
        if cap != CapabilityType.TYPE_TEXT:
            is_danger, danger_label = is_destructive_action(cap, action.to_dict())
            if is_danger:
                def execute_confirmed():
                    return self._execute_direct(action)

                msg = self.confirmation.ask(danger_label, execute_confirmed)
                return True, msg

        return self._execute_direct(action)

    def dispatch_plan(self, actions: List[ActionItem]) -> List[Tuple[bool, str]]:
        """Executes an ordered multi-action plan sequentially, threading context between steps."""
        results = []
        last_created_path = ""
        last_opened_app = ""

        for idx, action in enumerate(actions):
            if action.capability in (CapabilityType.NO_ACTION, CapabilityType.UNKNOWN):
                continue

            # Context threading: if previous step created a folder and this step creates a file without location
            if last_created_path and os.path.isdir(last_created_path):
                if action.capability == CapabilityType.CREATE_FILE and not action.location:
                    action.location = last_created_path
                elif action.capability in (CapabilityType.OPEN_FOLDER, CapabilityType.OPEN_FILE) and not (action.target or action.name):
                    action.target = last_created_path

            # Context threading: if previous step opened an application and this step types text without explicit application target
            if last_opened_app and action.capability == CapabilityType.TYPE_TEXT and (not action.target or action.target == "current_cursor"):
                action.target = last_opened_app
                # Give newly opened app time to initialize window canvas
                time.sleep(0.5)

            ok, msg = self.dispatch(action)
            results.append((ok, msg))

            # Update context if a path was created or application opened
            if action.capability in (CapabilityType.OPEN_APPLICATION, CapabilityType.START_APPLICATION, CapabilityType.OPEN_VSCODE):
                last_opened_app = action.name or action.target or ""

            ref = self.context.get_referenced_target()
            if ref and ref.get("path"):
                last_created_path = ref["path"]

            # If an action failed critically, abort remaining chained actions for safety
            if not ok and action.capability not in (CapabilityType.NO_ACTION, CapabilityType.UNKNOWN):
                break

            time.sleep(0.15)

        return results

    def _execute_direct(self, action: ActionItem) -> Tuple[bool, str]:
        cap = action.capability

        # --- Application Control ---
        if cap in (CapabilityType.OPEN_APPLICATION, CapabilityType.START_APPLICATION, CapabilityType.OPEN_VSCODE):
            raw_target = "code" if cap == CapabilityType.OPEN_VSCODE else (action.name or action.target or "app")
            target = resolve_app_name(raw_target)
            ok, msg = apps.open_application(target)
            if not ok:
                # Try fallback as website
                ok_web, msg_web = web_browser.open_website(target)
                if ok_web:
                    self.context.remember_browser_site(target)
                    return True, msg_web
            return ok, msg

        elif cap == CapabilityType.CLOSE_APPLICATION:
            import subprocess
            app = action.name or action.target or ""
            if app:
                proc_name = app.strip()
                if not proc_name.lower().endswith(".exe"):
                    proc_name = f"{proc_name}.exe"
                res = subprocess.run(["taskkill", "/IM", proc_name, "/T"], capture_output=True, text=True)
                if res.returncode == 0:
                    return True, f"Closed application: {app}"
                stderr = (res.stderr or res.stdout or "").strip()
                return False, f"Failed to close application '{app}': {stderr or 'process not found'}"
            return windows_ops.close_active_window()

        # --- Window Control ---
        elif cap in (CapabilityType.MINIMIZE_WINDOW, CapabilityType.MINIMIZE_APPLICATION):
            return windows_ops.minimize_active_window()
        elif cap in (CapabilityType.MAXIMIZE_WINDOW, CapabilityType.MAXIMIZE_APPLICATION):
            return windows_ops.maximize_active_window()
        elif cap in (CapabilityType.RESTORE_WINDOW, CapabilityType.RESTORE_APPLICATION):
            return windows_ops.restore_active_window()
        elif cap == CapabilityType.CLOSE_WINDOW:
            return windows_ops.close_active_window()
        elif cap == CapabilityType.SNAP_WINDOW_LEFT:
            return windows_ops.snap_window("left")
        elif cap == CapabilityType.SNAP_WINDOW_RIGHT:
            return windows_ops.snap_window("right")
        elif cap == CapabilityType.SWITCH_WINDOW:
            return keyboard_mouse.press_hotkey("alt+tab")
        elif cap == CapabilityType.FULLSCREEN_WINDOW:
            return keyboard_mouse.press_hotkey("f11")

        # --- Document Operations ---
        elif cap == CapabilityType.CREATE_DOCUMENT:
            return keyboard_mouse.create_document()
        elif cap in (CapabilityType.SAVE_DOCUMENT, CapabilityType.SAVE):
            return keyboard_mouse.save_document()
        elif cap == CapabilityType.SAVE_AS:
            return keyboard_mouse.save_document_as(action.name or action.target)
        elif cap in (CapabilityType.NEW_SLIDE, CapabilityType.ADD_SLIDE):
            return keyboard_mouse.new_slide()

        # --- Filesystem & Drives ---
        elif cap == CapabilityType.OPEN_DRIVE:
            drive_target = action.drive or action.target or action.name
            return filesystem.open_drive(drive_target)

        elif cap == CapabilityType.CREATE_FOLDER:
            ok, msg, created_path = filesystem.create_folder(action.name, action.location)
            if ok:
                self.context.remember_created(created_path, "folder", action.name)
            return ok, msg

        elif cap == CapabilityType.CREATE_FILE:
            ok, msg, created_path = filesystem.create_file(action.name, action.location)
            if ok:
                self.context.remember_created(created_path, "file", action.name)
            return ok, msg

        elif cap == CapabilityType.COPY_FILE:
            return filesystem.copy_path(action.target or action.name, action.destination or action.location)

        elif cap == CapabilityType.MOVE_FILE:
            return filesystem.move_path(action.target or action.name, action.destination or action.location)

        elif cap == CapabilityType.RENAME_FILE:
            return filesystem.rename_path(action.target or action.name, action.new_name or action.name)

        elif cap in (CapabilityType.WRITE_FILE, CapabilityType.APPEND_FILE):
            ref = self.context.get_referenced_target()
            file_target = action.target or action.name or (ref.get("path") if ref else "")
            ok, msg, path = filesystem.write_to_file(action.text, file_target, append=(cap == CapabilityType.APPEND_FILE))
            if ok:
                self.context.remember_created(path, "file", file_target)
            return ok, msg

        elif cap == CapabilityType.OPEN_FOLDER:
            target = action.target or action.name
            if not target:
                ref = self.context.get_referenced_target()
                if ref:
                    target = ref.get("path", "")
            if not target:
                return False, "No folder target specified to open"
            return filesystem.open_folder(target)

        elif cap in (CapabilityType.OPEN_FILE, CapabilityType.OPEN_PROJECT_FOLDER):
            target = action.target or action.name
            if not target:
                ref = self.context.get_referenced_target()
                if ref:
                    target = ref.get("path", "")
            if not target and cap == CapabilityType.OPEN_PROJECT_FOLDER:
                target = str(filesystem.Path(__file__).resolve().parent.parent.parent)
            if not target:
                return False, "No target path specified to open"
            return filesystem.open_path(target)

        elif cap in (CapabilityType.DELETE_FILE, CapabilityType.DELETE_FOLDER):
            target = action.target or action.name
            return filesystem.delete_path(target)

        elif cap == CapabilityType.LIST_FILES:
            ok, msg, entries = filesystem.list_files(action.location or action.target)
            return ok, msg

        elif cap == CapabilityType.SEARCH_FILES:
            ok, msg, matches = filesystem.search_files(action.query, action.location or action.target)
            return ok, msg

        # --- Web & Browser ---
        elif cap in (CapabilityType.OPEN_URL, CapabilityType.OPEN_WEBSITE):
            target = action.url or action.target or action.name
            self.context.remember_browser_site(target)
            return web_browser.open_website(target)

        elif cap == CapabilityType.SEARCH:
            target_site = action.target or "google"
            self.context.remember_browser_site(target_site)
            return web_browser.search_web(action.query, target_site)

        elif cap == CapabilityType.NEW_TAB:
            return web_browser.browser_action("new_tab")
        elif cap == CapabilityType.CLOSE_TAB:
            return web_browser.browser_action("close_tab")
        elif cap == CapabilityType.NEXT_TAB:
            return web_browser.browser_action("next_tab")
        elif cap == CapabilityType.PREVIOUS_TAB:
            return web_browser.browser_action("previous_tab")
        elif cap == CapabilityType.REFRESH_PAGE:
            return web_browser.browser_action("refresh")
        elif cap == CapabilityType.GO_BACK:
            return web_browser.browser_action("go_back")
        elif cap == CapabilityType.GO_FORWARD:
            return web_browser.browser_action("go_forward")
        elif cap == CapabilityType.ZOOM_IN:
            return web_browser.browser_action("zoom_in")
        elif cap == CapabilityType.ZOOM_OUT:
            return web_browser.browser_action("zoom_out")
        elif cap == CapabilityType.OPEN_PRIVATE_WINDOW:
            return web_browser.browser_action("private_window")

        # --- Text & Keyboard ---
        elif cap == CapabilityType.TYPE_TEXT:
            try:
                print(f"[DISPATCH] TYPE_TEXT text={action.text!r} target={action.target!r}")
            except Exception:
                pass
            result = keyboard_mouse.type_text(
                action.text,
                target=action.target,
                param=getattr(action, "cell", None),
                append_space=True,
            )
            try:
                print(f"[DISPATCH] type_text returned: {result}")
            except Exception:
                pass
            return result

        elif cap in (CapabilityType.HOTKEY, CapabilityType.PRESS_KEY):
            keys = action.keys or action.target
            return keyboard_mouse.press_hotkey(keys)

        elif cap == CapabilityType.COPY:
            return keyboard_mouse.press_hotkey("ctrl+c")
        elif cap == CapabilityType.PASTE:
            return keyboard_mouse.press_hotkey("ctrl+v")
        elif cap == CapabilityType.CUT:
            return keyboard_mouse.press_hotkey("ctrl+x")
        elif cap == CapabilityType.UNDO:
            return keyboard_mouse.press_hotkey("ctrl+z")
        elif cap == CapabilityType.REDO:
            return keyboard_mouse.press_hotkey("ctrl+y")
        elif cap == CapabilityType.SELECT_ALL:
            return keyboard_mouse.press_hotkey("ctrl+a")
        elif cap == CapabilityType.ENTER:
            return keyboard_mouse.press_hotkey("enter")
        elif cap == CapabilityType.ESCAPE:
            return keyboard_mouse.press_hotkey("esc")
        elif cap == CapabilityType.TAB:
            return keyboard_mouse.press_hotkey("tab")
        elif cap == CapabilityType.SPACE:
            return keyboard_mouse.press_hotkey("space")
        elif cap == CapabilityType.BACKSPACE:
            return keyboard_mouse.press_hotkey("backspace")
        elif cap == CapabilityType.DELETE:
            return keyboard_mouse.press_hotkey("delete")
        elif cap == CapabilityType.ARROW_UP:
            return keyboard_mouse.press_hotkey("up")
        elif cap == CapabilityType.ARROW_DOWN:
            return keyboard_mouse.press_hotkey("down")
        elif cap == CapabilityType.ARROW_LEFT:
            return keyboard_mouse.press_hotkey("left")
        elif cap == CapabilityType.ARROW_RIGHT:
            return keyboard_mouse.press_hotkey("right")

        # --- Mouse ---
        elif cap == CapabilityType.CLICK:
            return keyboard_mouse.mouse_action("click")
        elif cap == CapabilityType.DOUBLE_CLICK:
            return keyboard_mouse.mouse_action("double_click")
        elif cap == CapabilityType.RIGHT_CLICK:
            return keyboard_mouse.mouse_action("right_click")
        elif cap == CapabilityType.MIDDLE_CLICK:
            return keyboard_mouse.mouse_action("middle_click")
        elif cap == CapabilityType.SCROLL_DOWN:
            return keyboard_mouse.scroll_mouse("down", action.amount or 600)
        elif cap == CapabilityType.SCROLL_UP:
            return keyboard_mouse.scroll_mouse("up", action.amount or 600)

        # --- System Power & Audio ---
        elif cap == CapabilityType.LOCK_SCREEN:
            return system_power.lock_screen()
        elif cap == CapabilityType.SHUTDOWN:
            return system_power.shutdown_computer()
        elif cap == CapabilityType.RESTART:
            return system_power.restart_computer()
        elif cap == CapabilityType.SLEEP:
            return system_power.sleep_computer()
        elif cap == CapabilityType.SIGN_OUT:
            return system_power.sign_out_computer()

        elif cap == CapabilityType.VOLUME_UP:
            return keyboard_mouse.press_hotkey("volumeup")
        elif cap == CapabilityType.VOLUME_DOWN:
            return keyboard_mouse.press_hotkey("volumedown")
        elif cap in (CapabilityType.MUTE, CapabilityType.UNMUTE):
            return keyboard_mouse.press_hotkey("volumemute")
        elif cap in (CapabilityType.PLAY, CapabilityType.PAUSE):
            return keyboard_mouse.press_hotkey("playpause")
        elif cap == CapabilityType.NEXT_TRACK:
            return keyboard_mouse.press_hotkey("nexttrack")
        elif cap == CapabilityType.PREVIOUS_TRACK:
            return keyboard_mouse.press_hotkey("prevtrack")
        elif cap == CapabilityType.SCREENSHOT:
            return keyboard_mouse.press_hotkey("win+shift+s")

        # --- Settings & Windows Utilities ---
        elif cap == CapabilityType.OPEN_SETTINGS:
            return windows_settings.open_settings_page(action.target or "settings")
        elif cap == CapabilityType.OPEN_WIFI_SETTINGS:
            return windows_settings.open_settings_page("wifi")
        elif cap == CapabilityType.OPEN_BLUETOOTH_SETTINGS:
            return windows_settings.open_settings_page("bluetooth")
        elif cap == CapabilityType.OPEN_NETWORK_SETTINGS:
            return windows_settings.open_settings_page("network")
        elif cap == CapabilityType.OPEN_DISPLAY_SETTINGS:
            return windows_settings.open_settings_page("display")
        elif cap == CapabilityType.OPEN_SOUND_SETTINGS:
            return windows_settings.open_settings_page("sound")
        elif cap == CapabilityType.OPEN_APPS_SETTINGS:
            return windows_settings.open_settings_page("apps")
        elif cap == CapabilityType.OPEN_STORAGE_SETTINGS:
            return windows_settings.open_settings_page("storage")
        elif cap == CapabilityType.OPEN_TASK_MANAGER:
            return apps.open_application("taskmgr")
        elif cap == CapabilityType.OPEN_DEVICE_MANAGER:
            return apps.open_application("devmgmt.msc")
        elif cap == CapabilityType.OPEN_CONTROL_PANEL:
            return apps.open_application("control")
        elif cap == CapabilityType.OPEN_FILE_EXPLORER:
            return apps.open_application("explorer")
        elif cap in (CapabilityType.OPEN_COMMAND_PROMPT, CapabilityType.OPEN_POWERSHELL, CapabilityType.OPEN_TERMINAL):
            return apps.open_application("wt" if cap == CapabilityType.OPEN_TERMINAL else ("powershell" if cap == CapabilityType.OPEN_POWERSHELL else "cmd"))
        elif cap == CapabilityType.OPEN_REGISTRY_EDITOR:
            return apps.open_application("regedit")
        elif cap == CapabilityType.OPEN_SERVICES:
            return apps.open_application("services.msc")
        elif cap == CapabilityType.OPEN_EVENT_VIEWER:
            return apps.open_application("eventvwr.msc")

        # --- Shell & Developer ---
        elif cap == CapabilityType.RUN_SAFE_COMMAND:
            return shell_runner.run_safe_command(action.command or action.target)
        elif cap == CapabilityType.RUN_COMMAND:
            return shell_runner.run_shell_command(action.command or action.target)

        elif cap in (CapabilityType.NO_ACTION, CapabilityType.UNKNOWN):
            return True, "No action required"

        return False, f"Capability '{cap.value}' is not implemented"
