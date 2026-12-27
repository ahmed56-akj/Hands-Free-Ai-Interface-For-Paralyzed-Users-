import time
from typing import Optional, Dict, Any, List
from src.config import CONTEXT_EXPIRY_SEC


class ContextManager:
    """Maintains short-term interaction memory for references like 'it', 'that',
    the active browser site, and active command execution lifecycle."""

    def __init__(self, expiry_seconds: float = CONTEXT_EXPIRY_SEC):
        self.expiry_seconds = expiry_seconds
        self.last_created_path: Optional[str] = None
        self.last_created_kind: Optional[str] = None
        self.last_target_name: Optional[str] = None
        self.last_created_time: float = 0.0

        self.last_browser_site: Optional[str] = None
        self.last_browser_time: float = 0.0

        self.awaiting_kind: Optional[str] = None
        self.awaiting_time: float = 0.0

        self.typing_mode: bool = False
        self.mouse_active: bool = True

        # --- Active Command Execution Cycle State ---
        # "After execution and verification, immediately clear:
        #  current_transcript, current_command, current_intent,
        #  current_actions, current_target, current_command_id"
        self.current_transcript: str = ""
        self.current_command: str = ""
        self.current_intent: Any = None
        self.current_actions: List[Any] = []
        self.current_target: str = ""
        self.current_command_id: str = ""
        self.is_executing: bool = False

        # Command completion tracking to prevent repeated executions
        self.last_completed_command: str = ""
        self.last_completed_id: str = ""
        self.last_completed_time: float = 0.0

    def start_command(self, transcript: str, command: str, cmd_id: str = "") -> None:
        """Initializes a single discrete command execution cycle."""
        self.current_transcript = transcript
        self.current_command = command
        self.current_command_id = cmd_id or f"cmd_{int(time.time() * 1000)}"
        self.is_executing = True

    def set_plan(self, intent: Any, actions: List[Any], target: str = "") -> None:
        """Records parsed intent and planned actions for current cycle."""
        self.current_intent = intent
        self.current_actions = actions
        self.current_target = target

    def clear_command(self) -> None:
        """Permanently closes current command cycle and immediately clears active command state.
        The previous command is never reused or left in the active loop."""
        if self.current_command:
            self.last_completed_command = self.current_command
            self.last_completed_id = self.current_command_id
            self.last_completed_time = time.time()
        self.current_transcript = ""
        self.current_command = ""
        self.current_intent = None
        self.current_actions = []
        self.current_target = ""
        self.current_command_id = ""
        self.is_executing = False

    def remember_created(self, path: str, kind: str = "folder", name: str = "") -> None:
        self.last_created_path = path
        self.last_created_kind = kind
        self.last_target_name = name or (path.split("\\")[-1] if path else "")
        self.last_created_time = time.time()

    def get_referenced_target(self) -> Optional[Dict[str, Any]]:
        """Returns the most recently created or targeted item if still valid."""
        if not self.last_created_path:
            return None
        if time.time() - self.last_created_time > self.expiry_seconds:
            return None
        return {
            "path": self.last_created_path,
            "kind": self.last_created_kind,
            "name": self.last_target_name,
        }

    def remember_browser_site(self, site: str) -> None:
        self.last_browser_site = site.lower().strip()
        self.last_browser_time = time.time()

    def get_active_browser_site(self) -> Optional[str]:
        if not self.last_browser_site:
            return None
        if time.time() - self.last_browser_time > 180.0:
            return None
        return self.last_browser_site

    def set_awaiting_name(self, kind: str) -> None:
        self.awaiting_kind = kind
        self.awaiting_time = time.time()

    def pop_awaiting_name(self) -> Optional[str]:
        if not self.awaiting_kind:
            return None
        if time.time() - self.awaiting_time > 20.0:
            self.awaiting_kind = None
            return None
        kind = self.awaiting_kind
        self.awaiting_kind = None
        return kind

    def clear(self) -> None:
        self.clear_command()
        self.last_created_path = None
        self.last_created_kind = None
        self.last_target_name = None
        self.last_created_time = 0.0
        self.last_browser_site = None
        self.awaiting_kind = None
