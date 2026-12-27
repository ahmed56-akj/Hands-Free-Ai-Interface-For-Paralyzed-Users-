from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class CapabilityType(str, Enum):
    # Meta / Orchestration
    MULTI_ACTION = "MULTI_ACTION"
    NO_ACTION = "NO_ACTION"
    UNKNOWN = "UNKNOWN"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"

    # Application & Document Operations
    OPEN_APPLICATION = "OPEN_APPLICATION"
    CLOSE_APPLICATION = "CLOSE_APPLICATION"
    MINIMIZE_APPLICATION = "MINIMIZE_APPLICATION"
    MAXIMIZE_APPLICATION = "MAXIMIZE_APPLICATION"
    RESTORE_APPLICATION = "RESTORE_APPLICATION"
    SWITCH_APPLICATION = "SWITCH_APPLICATION"
    FOCUS_APPLICATION = "FOCUS_APPLICATION"
    START_APPLICATION = "START_APPLICATION"
    CREATE_DOCUMENT = "CREATE_DOCUMENT"
    SAVE_DOCUMENT = "SAVE_DOCUMENT"
    SAVE = "SAVE"
    SAVE_AS = "SAVE_AS"
    NEW_SLIDE = "NEW_SLIDE"
    ADD_SLIDE = "ADD_SLIDE"
    FIND = "FIND"
    SELECT = "SELECT"

    # Window Control
    MINIMIZE_WINDOW = "MINIMIZE_WINDOW"
    MAXIMIZE_WINDOW = "MAXIMIZE_WINDOW"
    RESTORE_WINDOW = "RESTORE_WINDOW"
    CLOSE_WINDOW = "CLOSE_WINDOW"
    SWITCH_WINDOW = "SWITCH_WINDOW"
    SNAP_WINDOW_LEFT = "SNAP_WINDOW_LEFT"
    SNAP_WINDOW_RIGHT = "SNAP_WINDOW_RIGHT"
    FULLSCREEN_WINDOW = "FULLSCREEN_WINDOW"

    # Web & Browser
    OPEN_URL = "OPEN_URL"
    SEARCH = "SEARCH"
    OPEN_WEBSITE = "OPEN_WEBSITE"
    GO_BACK = "GO_BACK"
    GO_FORWARD = "GO_FORWARD"
    REFRESH_PAGE = "REFRESH_PAGE"
    NEW_TAB = "NEW_TAB"
    CLOSE_TAB = "CLOSE_TAB"
    NEXT_TAB = "NEXT_TAB"
    PREVIOUS_TAB = "PREVIOUS_TAB"
    ZOOM_IN = "ZOOM_IN"
    ZOOM_OUT = "ZOOM_OUT"
    OPEN_PRIVATE_WINDOW = "OPEN_PRIVATE_WINDOW"

    # Text & Keyboard
    TYPE_TEXT = "TYPE_TEXT"
    PRESS_KEY = "PRESS_KEY"
    HOTKEY = "HOTKEY"
    COPY = "COPY"
    CUT = "CUT"
    PASTE = "PASTE"
    UNDO = "UNDO"
    REDO = "REDO"
    SELECT_ALL = "SELECT_ALL"
    ENTER = "ENTER"
    ESCAPE = "ESCAPE"
    TAB = "TAB"
    SPACE = "SPACE"
    BACKSPACE = "BACKSPACE"
    DELETE = "DELETE"
    ARROW_UP = "ARROW_UP"
    ARROW_DOWN = "ARROW_DOWN"
    ARROW_LEFT = "ARROW_LEFT"
    ARROW_RIGHT = "ARROW_RIGHT"
    HOME = "HOME"
    END = "END"
    PAGE_UP = "PAGE_UP"
    PAGE_DOWN = "PAGE_DOWN"

    # Mouse
    MOVE_CURSOR = "MOVE_CURSOR"
    CLICK = "CLICK"
    DOUBLE_CLICK = "DOUBLE_CLICK"
    RIGHT_CLICK = "RIGHT_CLICK"
    MIDDLE_CLICK = "MIDDLE_CLICK"
    DRAG = "DRAG"
    DRAG_AND_DROP = "DRAG_AND_DROP"
    SCROLL_UP = "SCROLL_UP"
    SCROLL_DOWN = "SCROLL_DOWN"
    SCROLL_LEFT = "SCROLL_LEFT"
    SCROLL_RIGHT = "SCROLL_RIGHT"

    # File System & Drives
    OPEN_DRIVE = "OPEN_DRIVE"
    CREATE_FILE = "CREATE_FILE"
    CREATE_FOLDER = "CREATE_FOLDER"
    OPEN_FILE = "OPEN_FILE"
    OPEN_FOLDER = "OPEN_FOLDER"
    DELETE_FILE = "DELETE_FILE"
    DELETE_FOLDER = "DELETE_FOLDER"
    RENAME_FILE = "RENAME_FILE"
    RENAME_FOLDER = "RENAME_FOLDER"
    COPY_FILE = "COPY_FILE"
    COPY_FOLDER = "COPY_FOLDER"
    MOVE_FILE = "MOVE_FILE"
    MOVE_FOLDER = "MOVE_FOLDER"
    LIST_FILES = "LIST_FILES"
    SEARCH_FILES = "SEARCH_FILES"
    READ_FILE = "READ_FILE"
    WRITE_FILE = "WRITE_FILE"
    APPEND_FILE = "APPEND_FILE"

    # System Power & State
    LOCK_SCREEN = "LOCK_SCREEN"
    SHUTDOWN = "SHUTDOWN"
    RESTART = "RESTART"
    SLEEP = "SLEEP"
    SIGN_OUT = "SIGN_OUT"
    HIBERNATE = "HIBERNATE"

    # Audio & Display
    VOLUME_UP = "VOLUME_UP"
    VOLUME_DOWN = "VOLUME_DOWN"
    SET_VOLUME = "SET_VOLUME"
    MUTE = "MUTE"
    UNMUTE = "UNMUTE"
    PLAY = "PLAY"
    PAUSE = "PAUSE"
    STOP = "STOP"
    NEXT_TRACK = "NEXT_TRACK"
    PREVIOUS_TRACK = "PREVIOUS_TRACK"
    BRIGHTNESS_UP = "BRIGHTNESS_UP"
    BRIGHTNESS_DOWN = "BRIGHTNESS_DOWN"
    SCREENSHOT = "SCREENSHOT"
    NIGHT_LIGHT = "NIGHT_LIGHT"

    # Settings & Windows Utilities
    OPEN_SETTINGS = "OPEN_SETTINGS"
    OPEN_NETWORK_SETTINGS = "OPEN_NETWORK_SETTINGS"
    OPEN_SOUND_SETTINGS = "OPEN_SOUND_SETTINGS"
    OPEN_DISPLAY_SETTINGS = "OPEN_DISPLAY_SETTINGS"
    OPEN_BLUETOOTH_SETTINGS = "OPEN_BLUETOOTH_SETTINGS"
    OPEN_WIFI_SETTINGS = "OPEN_WIFI_SETTINGS"
    OPEN_STORAGE_SETTINGS = "OPEN_STORAGE_SETTINGS"
    OPEN_SYSTEM_SETTINGS = "OPEN_SYSTEM_SETTINGS"
    OPEN_APPS_SETTINGS = "OPEN_APPS_SETTINGS"
    OPEN_PRIVACY_SETTINGS = "OPEN_PRIVACY_SETTINGS"
    OPEN_TASK_MANAGER = "OPEN_TASK_MANAGER"
    OPEN_DEVICE_MANAGER = "OPEN_DEVICE_MANAGER"
    OPEN_CONTROL_PANEL = "OPEN_CONTROL_PANEL"
    OPEN_FILE_EXPLORER = "OPEN_FILE_EXPLORER"
    OPEN_COMMAND_PROMPT = "OPEN_COMMAND_PROMPT"
    OPEN_POWERSHELL = "OPEN_POWERSHELL"
    OPEN_TERMINAL = "OPEN_TERMINAL"
    OPEN_REGISTRY_EDITOR = "OPEN_REGISTRY_EDITOR"
    OPEN_SERVICES = "OPEN_SERVICES"
    OPEN_EVENT_VIEWER = "OPEN_EVENT_VIEWER"

    # Developer Operations
    OPEN_VSCODE = "OPEN_VSCODE"
    OPEN_PROJECT_FOLDER = "OPEN_PROJECT_FOLDER"
    RUN_SAFE_COMMAND = "RUN_SAFE_COMMAND"
    RUN_COMMAND = "RUN_COMMAND"


# Keys that are safe to merge into the "parameters" object of to_dict().
# These MUST match the properties allowed in LLM_ACTION_SCHEMA.
_SAFE_PARAM_KEYS = {
    "name", "target", "location", "destination", "new_name",
    "drive", "query", "url", "text", "keys", "amount",
}


@dataclass
class ActionItem:
    capability: CapabilityType
    name: str = ""
    location: Optional[str] = None
    destination: str = ""
    new_name: str = ""
    query: str = ""
    url: str = ""
    text: str = ""
    keys: str = ""
    target: str = ""
    drive: str = ""
    amount: int = 0
    command: str = ""
    params: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {"action": self.capability.value, "type": self.capability.value}
        p: Dict[str, Any] = {}
        if self.name:
            d["name"] = self.name
            p["name"] = self.name
        if self.location:
            d["location"] = self.location
            p["location"] = self.location
        if self.destination:
            d["destination"] = self.destination
            p["destination"] = self.destination
        if self.new_name:
            d["new_name"] = self.new_name
            p["new_name"] = self.new_name
        if self.query:
            d["query"] = self.query
            p["query"] = self.query
        if self.url:
            d["url"] = self.url
            p["url"] = self.url
        if self.text:
            d["text"] = self.text
            p["text"] = self.text
        if self.keys:
            d["keys"] = self.keys
            p["keys"] = self.keys
        if self.target:
            d["target"] = self.target
            p["target"] = self.target
        if self.drive:
            d["drive"] = self.drive
            p["drive"] = self.drive
        if self.amount:
            d["amount"] = self.amount
            p["amount"] = self.amount
        if self.command:
            d["command"] = self.command
            p["command"] = self.command
        if self.params:
            # Only copy params whose keys are in the safe allowlist.
            # This prevents arbitrary fields (e.g. "command") from leaking into
            # the "parameters" object that must conform to LLM_ACTION_SCHEMA.
            d["params"] = dict(self.params)
            for k, v in self.params.items():
                if k in _SAFE_PARAM_KEYS:
                    p[k] = v
        d["parameters"] = p
        return d


@dataclass
class ParsedIntent:
    intent: CapabilityType
    actions: List[ActionItem] = field(default_factory=list)
    question: str = ""
    source: str = "fast_path"  # "fast_path", "llm", "context", etc.
    confidence: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        res: Dict[str, Any] = {
            "intent": self.intent.value,
            "actions": [a.to_dict() for a in self.actions],
            "source": self.source,
            "confidence": self.confidence,
        }
        if self.question:
            res["question"] = self.question
        return res