import time
from typing import Optional, Tuple, Dict, Any
import uiautomation as auto

from src.automation.text_input.target_resolver import TextTargetDescriptor, TargetRole
from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.automation.text_input.application_adapters import (
    WordAdapter,
    ExcelAdapter,
    PowerPointAdapter,
    NotepadAdapter,
    VSCodeAdapter,
    BrowserAdapter,
)


class TextInsertionEngine:
    """Executes the safest and most reliable text insertion strategy for the resolved target."""

    @classmethod
    def insert(
        cls,
        text: str,
        desc: TextTargetDescriptor,
        control: Optional[auto.Control] = None,
        save_file: bool = False,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        telemetry = {
            "requested_text": text[:30] + ("..." if len(text) > 30 else ""),
            "target_role": desc.target_role.value,
            "application": desc.application_name,
            "method": "unknown",
            "inserted": False,
        }

        # -------------------------------------------------------------
        # Layer 1: Dedicated Application Adapters
        # -------------------------------------------------------------
        if desc.application_name == "word":
            telemetry["method"] = "word_adapter"
            ok, msg, method = WordAdapter.insert_text(text)
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        elif desc.application_name == "excel":
            telemetry["method"] = "excel_adapter"
            ok, msg, method = ExcelAdapter.insert_text(text, cell=desc.cell)
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        elif desc.application_name == "powerpoint":
            telemetry["method"] = "powerpoint_adapter"
            ok, msg, method = PowerPointAdapter.insert_text(text, is_title=(desc.target_role == TargetRole.TITLE_FIELD))
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        elif desc.application_name == "notepad" or desc.file_path:
            telemetry["method"] = "notepad_adapter"
            ok, msg, method = NotepadAdapter.insert_text(text, file_path=desc.file_path, save=save_file)
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        elif desc.application_name == "code":
            telemetry["method"] = "vscode_adapter"
            ok, msg, method = VSCodeAdapter.insert_text(text)
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        elif desc.application_name == "browser":
            telemetry["method"] = "browser_adapter"
            submit = (desc.target_role == TargetRole.SEARCH_FIELD)
            ok, msg, method = BrowserAdapter.insert_text(text, target_role=desc.target_role.value, submit=submit)
            telemetry["inserted"] = ok
            telemetry["sub_method"] = method
            return ok, msg, telemetry

        # -------------------------------------------------------------
        # Layer 2: UI Automation Direct ValuePattern
        # -------------------------------------------------------------
        if control and "\n" not in text and desc.target_role in (TargetRole.TEXT_FIELD, TargetRole.SEARCH_FIELD, TargetRole.DIALOG_INPUT):
            telemetry["method"] = "uia_value_pattern"
            if UIAutomationHelper.set_control_text_via_pattern(control, text):
                telemetry["inserted"] = True
                return True, "Inserted text directly via UIA ValuePattern", telemetry

        # -------------------------------------------------------------
        # Layer 3: Verbatim Unicode Clipboard Paste (Ctrl+V)
        # -------------------------------------------------------------
        telemetry["method"] = "clipboard_paste"
        ok_paste, msg_paste = ClipboardInput.paste_text(text)
        if ok_paste:
            telemetry["inserted"] = True
            return True, msg_paste, telemetry

        # -------------------------------------------------------------
        # Layer 4: Keyboard SendInput Fallback
        # -------------------------------------------------------------
        telemetry["method"] = "keyboard_sendinput"
        ok_keys = KeyboardFallback.type_unicode_text(text)
        telemetry["inserted"] = ok_keys
        if ok_keys:
            return True, "Inserted text via Unicode keyboard simulation", telemetry

        return False, "INSERT_FAILED: All insertion layers failed", telemetry
