import time
from typing import Optional, Tuple, Dict, Any

from src.automation.text_input.target_resolver import UniversalTextTargetResolver, TextTargetDescriptor, TargetRole
from src.automation.text_input.focus_manager import FocusManager
from src.automation.text_input.insertion_engine import TextInsertionEngine
from src.automation.text_input.verification import VerificationEngine


class UniversalTextEngine:
    """The central Universal Text Entry Engine. Executes the complete 11-step pipeline:
    validates text -> resolves target role -> activates application -> focuses editable control
    -> enforces wrong-target protection -> inserts exact text -> verifies insertion -> reports result."""

    def __init__(self):
        self.resolver = UniversalTextTargetResolver()

    def insert_text(
        self,
        text: str,
        target: Optional[str] = None,
        cell: Optional[str] = None,
        file_path: Optional[str] = None,
        mode: str = "auto",
        save_file: bool = False,
    ) -> Tuple[bool, str]:
        # 1. Exact text validation (must not be empty, preserve exact Unicode)
        raw_text = str(text) if text is not None else ""
        if not raw_text.strip():
            return False, "NO_TEXT: Text provided for insertion was empty"

        # 2. Understand target & resolve application
        target_desc: TextTargetDescriptor = self.resolver.resolve_target(
            target_hint=target,
            text=raw_text,
            cell=cell,
            file_path=file_path,
        )

        # 3. Activate application, locate control, and confirm focus
        focus_ok, focus_msg, target_ctrl = FocusManager.activate_and_focus(target_desc)
        if not focus_ok:
            return False, f"FOCUS_FAILED: {focus_msg}"

        # 4. Insert text via layered insertion engine
        insert_ok, insert_msg, telemetry = TextInsertionEngine.insert(
            raw_text,
            target_desc,
            control=target_ctrl,
            save_file=save_file,
        )
        if not insert_ok:
            return False, f"INSERT_FAILED: {insert_msg}"

        # 5. Verify that the text was ACTUALLY inserted into the target
        verify_ok, verify_msg = VerificationEngine.verify(
            target_desc,
            raw_text,
            control=target_ctrl,
            file_path=target_desc.file_path,
        )

        if not verify_ok:
            return False, f"VERIFICATION_FAILED: Text insertion was attempted but could not be verified in target: {verify_msg}"

        preview = raw_text.strip()[:40] + ("..." if len(raw_text.strip()) > 40 else "")
        target_label = target_desc.target_name or target_desc.application_name
        return True, f"SUCCESS: Inserted and verified text in {target_label}: '{preview}'"


# Global singleton instance for high performance and zero reload overhead
_engine_instance = None


def get_universal_text_engine() -> UniversalTextEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = UniversalTextEngine()
    return _engine_instance
