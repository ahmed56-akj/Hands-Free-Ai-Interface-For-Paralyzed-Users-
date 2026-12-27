from typing import List
from src.schema import CapabilityType

# Single source of truth for capabilities the LLM is permitted to output.
# RUN_COMMAND and RUN_SAFE_COMMAND are strictly excluded so the LLM cannot execute arbitrary shell commands.
ALLOWED_LLM_CAPABILITIES: List[str] = [
    # Meta / Orchestration
    CapabilityType.MULTI_ACTION.value,
    CapabilityType.NO_ACTION.value,
    CapabilityType.UNKNOWN.value,
    CapabilityType.CLARIFICATION_REQUIRED.value,

    # Application & Document Operations
    CapabilityType.OPEN_APPLICATION.value,
    CapabilityType.CLOSE_APPLICATION.value,
    CapabilityType.MINIMIZE_WINDOW.value,
    CapabilityType.MAXIMIZE_WINDOW.value,
    CapabilityType.RESTORE_WINDOW.value,
    CapabilityType.CLOSE_WINDOW.value,
    CapabilityType.SWITCH_WINDOW.value,
    CapabilityType.CREATE_DOCUMENT.value,
    CapabilityType.SAVE_DOCUMENT.value,
    CapabilityType.SAVE.value,
    CapabilityType.SAVE_AS.value,
    CapabilityType.NEW_SLIDE.value,

    # Web & Browser
    CapabilityType.OPEN_URL.value,
    CapabilityType.OPEN_WEBSITE.value,
    CapabilityType.SEARCH.value,
    CapabilityType.NEW_TAB.value,
    CapabilityType.CLOSE_TAB.value,
    CapabilityType.NEXT_TAB.value,
    CapabilityType.PREVIOUS_TAB.value,
    CapabilityType.REFRESH_PAGE.value,
    CapabilityType.GO_BACK.value,
    CapabilityType.GO_FORWARD.value,
    CapabilityType.ZOOM_IN.value,
    CapabilityType.ZOOM_OUT.value,

    # Text & Keyboard
    CapabilityType.TYPE_TEXT.value,
    CapabilityType.PRESS_KEY.value,
    CapabilityType.HOTKEY.value,
    CapabilityType.COPY.value,
    CapabilityType.CUT.value,
    CapabilityType.PASTE.value,
    CapabilityType.UNDO.value,
    CapabilityType.REDO.value,
    CapabilityType.SELECT_ALL.value,
    CapabilityType.ENTER.value,
    CapabilityType.ESCAPE.value,
    CapabilityType.TAB.value,

    # Mouse
    CapabilityType.CLICK.value,
    CapabilityType.DOUBLE_CLICK.value,
    CapabilityType.RIGHT_CLICK.value,
    CapabilityType.SCROLL_UP.value,
    CapabilityType.SCROLL_DOWN.value,

    # Filesystem & Drives
    CapabilityType.OPEN_DRIVE.value,
    CapabilityType.OPEN_FOLDER.value,
    CapabilityType.OPEN_FILE.value,
    CapabilityType.CREATE_FOLDER.value,
    CapabilityType.CREATE_FILE.value,
    CapabilityType.DELETE_FOLDER.value,
    CapabilityType.DELETE_FILE.value,

    # Power & System State
    CapabilityType.LOCK_SCREEN.value,
    CapabilityType.SHUTDOWN.value,
    CapabilityType.RESTART.value,
    CapabilityType.SLEEP.value,

    # Audio & Display
    CapabilityType.VOLUME_UP.value,
    CapabilityType.VOLUME_DOWN.value,
    CapabilityType.MUTE.value,
    CapabilityType.UNMUTE.value,
    CapabilityType.PLAY.value,
    CapabilityType.PAUSE.value,
    CapabilityType.NEXT_TRACK.value,
    CapabilityType.PREVIOUS_TRACK.value,
    CapabilityType.SCREENSHOT.value,

    # Windows Settings & Utilities
    CapabilityType.OPEN_SETTINGS.value,
    CapabilityType.OPEN_TASK_MANAGER.value,
    CapabilityType.OPEN_FILE_EXPLORER.value,
    CapabilityType.OPEN_COMMAND_PROMPT.value,
    CapabilityType.OPEN_POWERSHELL.value,
    CapabilityType.OPEN_TERMINAL.value,
]

# Explicitly forbidden — used by tests and defence-in-depth checks.
FORBIDDEN_LLM_CAPABILITIES: List[str] = [
    CapabilityType.RUN_COMMAND.value,
    CapabilityType.RUN_SAFE_COMMAND.value,
]


def get_system_prompt() -> str:
    """Generates the English-only LLM system prompt using the single allowed capabilities list."""
    allowed_caps_text = ", ".join(ALLOWED_LLM_CAPABILITIES)
    return f"""You are an offline intent planner for Windows voice automation.
Input is English only.
Interpret English natural-language commands only.
Do not attempt language detection or translation.
Understand natural phrasing, synonyms, and informal English speech.
Always map user intention to approved capabilities with dynamic parameters (name, target, drive, query, url, text, keys).
Output JSON ONLY with keys "intent" and "actions".
For single-action utterances, "intent" is the capability name. For multi-step utterances, "intent" is "MULTI_ACTION".
Each item in "actions" has "action" (the capability name) and "parameters" object containing dynamic parameters.

Allowed capabilities:
{allowed_caps_text}.

Rules:
1. Extract user-provided names, queries, and text exactly as spoken without translation or invention.
2. For compound utterances ("open chrome and search python"), output MULTI_ACTION with sequential actions.
3. Never invent capabilities outside the allowed list.
4. Never emit shell, PowerShell, CMD, or Python code.
5. Output valid JSON only without markdown or explanations."""


COMPACT_SYSTEM_PROMPT = get_system_prompt()

LLM_ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ALLOWED_LLM_CAPABILITIES},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ALLOWED_LLM_CAPABILITIES},
                    "type": {"type": "string", "enum": ALLOWED_LLM_CAPABILITIES},
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "target": {"type": "string"},
                            "location": {"type": "string"},
                            "destination": {"type": "string"},
                            "new_name": {"type": "string"},
                            "drive": {"type": "string"},
                            "query": {"type": "string"},
                            "url": {"type": "string"},
                            "text": {"type": "string"},
                            "keys": {"type": "string"},
                            "amount": {"type": "integer"},
                        },
                        "additionalProperties": False,
                    },
                    "name": {"type": "string"},
                    "target": {"type": "string"},
                    "location": {"type": "string"},
                    "drive": {"type": "string"},
                    "query": {"type": "string"},
                    "url": {"type": "string"},
                    "text": {"type": "string"},
                    "keys": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        "question": {"type": "string"},
    },
    "required": ["intent", "actions"],
    "additionalProperties": False,
}