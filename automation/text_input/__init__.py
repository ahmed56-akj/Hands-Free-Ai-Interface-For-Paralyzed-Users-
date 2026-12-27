from src.automation.text_input.universal_text_engine import UniversalTextEngine, get_universal_text_engine
from src.automation.text_input.target_resolver import UniversalTextTargetResolver, TextTargetDescriptor, TargetRole
from src.automation.text_input.focus_manager import FocusManager
from src.automation.text_input.insertion_engine import TextInsertionEngine
from src.automation.text_input.verification import VerificationEngine
from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper

__all__ = [
    "UniversalTextEngine",
    "get_universal_text_engine",
    "UniversalTextTargetResolver",
    "TextTargetDescriptor",
    "TargetRole",
    "FocusManager",
    "TextInsertionEngine",
    "VerificationEngine",
    "ClipboardInput",
    "KeyboardFallback",
    "UIAutomationHelper",
]
