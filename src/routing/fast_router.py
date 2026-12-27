import re
from typing import Optional, Tuple, Dict, Any, List
from src.schema import CapabilityType, ActionItem, ParsedIntent
from src.context import ContextManager
from src.routing.typo_repair import repair_stt_typos, normalize_spoken_text
from src.routing.action_splitter import split_compound_command

# Known Web Aliases
WEB_ALIASES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "linkedin": "https://www.linkedin.com",
    "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chatgpt.com",
    "whatsapp web": "https://web.whatsapp.com",
}

# Known Common App Names
COMMON_APPS = {
    "chrome", "google chrome", "notepad", "calculator", "calc",
    "vscode", "visual studio code", "code", "word", "excel",
    "powerpoint", "paint", "spotify", "whatsapp", "vlc", "edge",
    "firefox", "brave", "opera", "explorer", "file explorer",
    "task manager", "cmd", "command prompt", "powershell", "terminal"
}

# Known Windows Settings Names
SETTINGS_PAGES = {
    "settings": "", "windows settings": "",
    "wifi": "network-wifi", "network": "network-status", "internet": "network-status",
    "ethernet": "network-ethernet", "vpn": "network-vpn", "bluetooth": "bluetooth",
    "display": "display", "screen": "display", "sound": "sound", "volume": "sound",
    "notifications": "notifications", "battery": "batterysaver", "power": "powersleep",
    "storage": "storagesense", "apps": "appsfeatures", "update": "windowsupdate",
    "windows update": "windowsupdate", "camera": "privacy-webcam", "microphone": "privacy-microphone",
}

LOCATIONS = ["desktop", "downloads", "documents", "pictures", "videos", "music"]


def extract_location(text: str) -> Tuple[str, Optional[str]]:
    """Extracts target location (Desktop, Downloads, etc.) and returns (cleaned_name, location)."""
    t = text.strip()
    loc_pattern = r"(?:\b(?:on|in|inside|under|at)\s+(?:the\s+|my\s+)?(" + "|".join(LOCATIONS) + r")(?:\s+folder)?\b)"
    m = re.search(loc_pattern, t, re.I)
    if m:
        loc = m.group(1).capitalize()
        name = (t[:m.start()] + " " + t[m.end():]).strip()
        name = re.sub(r"\s+", " ", name)
        return name, loc
    return t, None


class FastIntentRouter:
    """Fast, capability-driven English intent router with dynamic parameter extraction."""

    def __init__(self, context: ContextManager):
        self.context = context

    def route(self, spoken_text: str, is_typing_mode: bool = False) -> Optional[ParsedIntent]:
        raw_text = spoken_text.strip()
        if not raw_text:
            return ParsedIntent(intent=CapabilityType.NO_ACTION)

        repaired = repair_stt_typos(raw_text)
        norm = normalize_spoken_text(repaired)

        # 1. Typing toggle mode commands
        if self._is_typing_toggle_on(norm):
            self.context.typing_mode = True
            return ParsedIntent(
                intent=CapabilityType.NO_ACTION,
                actions=[ActionItem(capability=CapabilityType.NO_ACTION, text="TYPING_MODE_ON")],
                source="fast_path",
            )
        if self._is_typing_toggle_off(norm):
            self.context.typing_mode = False
            return ParsedIntent(
                intent=CapabilityType.NO_ACTION,
                actions=[ActionItem(capability=CapabilityType.NO_ACTION, text="TYPING_MODE_OFF")],
                source="fast_path",
            )

        # 2. Explicit Typing Fast Path (works even if typing mode is off)
        # e.g., "type Hello World", "write in txt file notes"
        explicit_type = self._extract_explicit_typing(raw_text, norm)
        if explicit_type is not None:
            text_val, target_val = explicit_type
            return ParsedIntent(
                intent=CapabilityType.TYPE_TEXT,
                actions=[ActionItem(capability=CapabilityType.TYPE_TEXT, text=text_val, target=target_val)],
                source="fast_path",
            )

        # 2B. Typing mode ON: short editing commands (enter, save, undo, ...) execute;
        #     everything else is dictation and typed verbatim.
        if is_typing_mode:
            if len(norm.split()) <= 4:
                direct_cap = self._extract_direct_capability(norm)
                if direct_cap is not None:
                    cap, param = direct_cap
                    return ParsedIntent(
                        intent=cap,
                        actions=[ActionItem(capability=cap, keys=param.get("keys", ""), amount=param.get("amount", 0), target=param.get("target", ""))],
                        source="fast_path",
                    )
            return ParsedIntent(
                intent=CapabilityType.TYPE_TEXT,
                actions=[ActionItem(capability=CapabilityType.TYPE_TEXT, text=raw_text)],
                source="typing_mode",
            )

        # 2C. Multi-action Compound Command Splitting (command mode only),
        #     e.g. "open Word and create a new document"
        parts = split_compound_command(raw_text)
        if parts and len(parts) > 1:
            all_actions = []
            for p in parts:
                p_res = self.route(p, is_typing_mode=is_typing_mode)
                if p_res and p_res.actions:
                    all_actions.extend(p_res.actions)
            if all_actions:
                return ParsedIntent(
                    intent=CapabilityType.MULTI_ACTION,
                    actions=all_actions,
                    source="compound_fast_path",
                )

        # 3. Contextual reference fast path ("open it", "open that", "open the folder I just created")
        if self._is_contextual_open(norm):
            ref = self.context.get_referenced_target()
            if ref and ref.get("path"):
                cap = CapabilityType.OPEN_FOLDER if ref.get("kind") == "folder" else CapabilityType.OPEN_FILE
                return ParsedIntent(
                    intent=cap,
                    actions=[ActionItem(capability=cap, target=ref["path"], name=ref.get("name", ""))],
                    source="context",
                )
            return ParsedIntent(
                intent=CapabilityType.CLARIFICATION_REQUIRED,
                question="CLARIFY: Open what? (nothing was created or opened a moment ago)",
                source="context",
            )

        # 4. Awaiting name resolution: if user was previously asked for folder/file/search query
        awaiting_kind = self.context.pop_awaiting_name()
        if awaiting_kind:
            clean_name = re.sub(r"[^\w .\-]", " ", raw_text).strip(" .")
            if clean_name and not re.match(r"^(?:cancel|no|stop)$", clean_name, re.I):
                if awaiting_kind == "search":
                    site = self.context.get_active_browser_site() or "google"
                    return ParsedIntent(
                        intent=CapabilityType.SEARCH,
                        actions=[ActionItem(capability=CapabilityType.SEARCH, query=clean_name, target=site)],
                        source="context",
                    )
                cap = CapabilityType.CREATE_FOLDER if awaiting_kind == "folder" else CapabilityType.CREATE_FILE
                return ParsedIntent(
                    intent=cap,
                    actions=[ActionItem(capability=cap, name=clean_name)],
                    source="context",
                )
            return ParsedIntent(intent=CapabilityType.NO_ACTION, source="context")

        # 5. Dynamic Folder Creation (English)
        folder_match = self._extract_create_folder(raw_text, norm)
        if folder_match is not None:
            name, loc = folder_match
            if not name:
                self.context.set_awaiting_name("folder")
                return ParsedIntent(
                    intent=CapabilityType.CLARIFICATION_REQUIRED,
                    question="What should the folder be called? (say the name now)",
                    source="fast_path",
                )
            return ParsedIntent(
                intent=CapabilityType.CREATE_FOLDER,
                actions=[ActionItem(capability=CapabilityType.CREATE_FOLDER, name=name, location=loc)],
                source="fast_path",
            )

        # 6. Dynamic File Creation (English)
        file_match = self._extract_create_file(raw_text, norm)
        if file_match is not None:
            name, loc = file_match
            if not name:
                self.context.set_awaiting_name("file")
                return ParsedIntent(
                    intent=CapabilityType.CLARIFICATION_REQUIRED,
                    question="What should the file be called? (say the name now)",
                    source="fast_path",
                )
            return ParsedIntent(
                intent=CapabilityType.CREATE_FILE,
                actions=[ActionItem(capability=CapabilityType.CREATE_FILE, name=name, location=loc)],
                source="fast_path",
            )

        # 7. Dynamic Web Search (English)
        if norm == "search":
            self.context.set_awaiting_name("search")
            return ParsedIntent(
                intent=CapabilityType.CLARIFICATION_REQUIRED,
                question="What would you like to search for?",
                source="fast_path",
            )

        search_match = self._extract_search(raw_text, norm)
        if search_match is not None:
            query, site = search_match
            if not site and self.context.get_active_browser_site():
                site = self.context.get_active_browser_site()
            return ParsedIntent(
                intent=CapabilityType.SEARCH,
                actions=[ActionItem(capability=CapabilityType.SEARCH, query=query, target=site or "google")],
                source="fast_path",
            )

        # 7B. Save As Dialog & File
        m_saveas = re.match(r"^(?:please\s+)?save\s+(?:it\s+|this\s+|the\s+file\s+|the\s+document\s+)?as\s+(.+)$", raw_text, re.I)
        if m_saveas:
            return ParsedIntent(
                intent=CapabilityType.SAVE_AS,
                actions=[ActionItem(capability=CapabilityType.SAVE_AS, name=m_saveas.group(1).strip())],
                source="fast_path",
            )

        # 7C. File Rename / Copy / Move Operations
        m_ren = re.match(r"^(?:please\s+)?rename\s+(?:file\s+|folder\s+)?(.+?)\s+to\s+(.+)$", raw_text, re.I)
        if m_ren:
            old_name = m_ren.group(1).strip()
            new_name = m_ren.group(2).strip()
            if old_name.lower() in ("it", "that", "this"):
                ref = self.context.get_referenced_target()
                old_name = ref.get("path", "") if ref else ""
            return ParsedIntent(
                intent=CapabilityType.RENAME_FILE,
                actions=[ActionItem(capability=CapabilityType.RENAME_FILE, target=old_name, new_name=new_name)],
                source="fast_path",
            )

        m_cp = re.match(r"^(?:please\s+)?copy\s+(?:this\s+file\s+|this\s+folder\s+|file\s+|folder\s+)?(.+?)\s+to\s+(.+)$", raw_text, re.I)
        if m_cp:
            src = m_cp.group(1).strip()
            dst = m_cp.group(2).strip()
            if src.lower() in ("it", "that", "this"):
                ref = self.context.get_referenced_target()
                src = ref.get("path", "") if ref else ""
            return ParsedIntent(
                intent=CapabilityType.COPY_FILE,
                actions=[ActionItem(capability=CapabilityType.COPY_FILE, target=src, destination=dst)],
                source="fast_path",
            )

        m_mv = re.match(r"^(?:please\s+)?move\s+(?:this\s+file\s+|this\s+folder\s+|file\s+|folder\s+)?(.+?)\s+to\s+(.+)$", raw_text, re.I)
        if m_mv:
            src = m_mv.group(1).strip()
            dst = m_mv.group(2).strip()
            if src.lower() in ("it", "that", "this"):
                ref = self.context.get_referenced_target()
                src = ref.get("path", "") if ref else ""
            return ParsedIntent(
                intent=CapabilityType.MOVE_FILE,
                actions=[ActionItem(capability=CapabilityType.MOVE_FILE, target=src, destination=dst)],
                source="fast_path",
            )

        # 8. Web URLs & Websites
        site_match = self._extract_open_website(norm)
        if site_match:
            self.context.remember_browser_site(site_match)
            return ParsedIntent(
                intent=CapabilityType.OPEN_WEBSITE,
                actions=[ActionItem(capability=CapabilityType.OPEN_WEBSITE, target=site_match, url=WEB_ALIASES.get(site_match, ""))],
                source="fast_path",
            )

        # 8B. Open Drive (e.g. "open d drive", "go to d drive", "open c:")
        drive_match = self._extract_drive(norm)
        if drive_match:
            return ParsedIntent(
                intent=CapabilityType.OPEN_DRIVE,
                actions=[ActionItem(capability=CapabilityType.OPEN_DRIVE, drive=drive_match, target=drive_match)],
                source="fast_path",
            )

        # 8C. Open Known Folder (e.g. "open downloads", "open the downloads folder")
        folder_match = self._extract_open_folder(norm)
        if folder_match:
            return ParsedIntent(
                intent=CapabilityType.OPEN_FOLDER,
                actions=[ActionItem(capability=CapabilityType.OPEN_FOLDER, target=folder_match, name=folder_match)],
                source="fast_path",
            )

        # 8D. Safe Diagnostic Shell Commands (e.g. "run ipconfig", "check python version")
        safe_cmd = self._extract_safe_command(norm)
        if safe_cmd:
            return ParsedIntent(
                intent=CapabilityType.RUN_SAFE_COMMAND,
                actions=[ActionItem(capability=CapabilityType.RUN_SAFE_COMMAND, command=safe_cmd)],
                source="fast_path",
            )

        # 9. Windows Settings
        settings_match = self._extract_settings(norm)
        if settings_match is not None:
            return ParsedIntent(
                intent=CapabilityType.OPEN_SETTINGS,
                actions=[ActionItem(capability=CapabilityType.OPEN_SETTINGS, target=settings_match)],
                source="fast_path",
            )

        # 10. Open Application (English)
        app_match = self._extract_open_app(norm)
        if app_match:
            return ParsedIntent(
                intent=CapabilityType.OPEN_APPLICATION,
                actions=[ActionItem(capability=CapabilityType.OPEN_APPLICATION, name=app_match, target=app_match)],
                source="fast_path",
            )

        # 11. Static & Direct Hardware / UI Commands
        direct_cap = self._extract_direct_capability(norm)
        if direct_cap is not None:
            cap, param = direct_cap
            return ParsedIntent(
                intent=cap,
                actions=[ActionItem(capability=cap, keys=param.get("keys", ""), amount=param.get("amount", 0), target=param.get("target", ""))],
                source="fast_path",
            )

        # 12. Danger Operations: Close Application, Shutdown, Restart, Delete
        danger_cap = self._extract_danger_capability(norm)
        if danger_cap is not None:
            cap, param = danger_cap
            return ParsedIntent(
                intent=cap,
                actions=[ActionItem(capability=cap, name=param.get("name", ""), target=param.get("target", ""))],
                source="fast_path",
            )

        # 13. If typing mode is ON, natural conversational speech is typed
        if is_typing_mode:
            return ParsedIntent(
                intent=CapabilityType.TYPE_TEXT,
                actions=[ActionItem(capability=CapabilityType.TYPE_TEXT, text=raw_text)],
                source="typing_mode",
            )

        return None

    def _is_typing_toggle_on(self, norm: str) -> bool:
        phrases = ["start typing", "typing on", "type mode", "start dictation"]
        return any(p in norm for p in phrases)

    def _is_typing_toggle_off(self, norm: str) -> bool:
        phrases = ["stop typing", "typing off", "stop dictation"]
        return any(p in norm for p in phrases)

    def _normalize_target_hint(self, target_str: str) -> str:
        t = target_str.lower().strip()
        m_cell = re.search(r"\b(?:cell\s+)?([a-z]{1,3}\d{1,5})\b", t, re.I)
        if m_cell:
            return f"cell {m_cell.group(1).upper()}"
        if any(k in t for k in ["powerpoint", "ppt", "slide", "title"]):
            return "powerpoint"
        if any(k in t for k in ["word", "words", "winword", "doc", "document"]):
            return "word"
        if any(k in t for k in ["txt", "notepad", "text", "file"]):
            return "notepad"
        if any(k in t for k in ["search"]):
            return "search_box"
        if any(k in t for k in ["address", "url"]):
            return "address_bar"
        if any(k in t for k in ["input", "field"]):
            return "web_input"
        if any(k in t for k in ["excel", "sheet"]):
            return "excel"
        if any(k in t for k in ["code", "vscode", "visual studio code"]):
            return "code"
        return "current_cursor"

    def is_typing_command(self, spoken_text: str) -> bool:
        raw = spoken_text.strip()
        if not raw:
            return False
        norm = normalize_spoken_text(repair_stt_typos(raw))
        if self._is_typing_toggle_on(norm) or self._is_typing_toggle_off(norm):
            return True
        return self._extract_explicit_typing(raw, norm) is not None

    def _extract_explicit_typing(self, raw: str, norm: str) -> Optional[Tuple[str, str]]:
        # Allow punctuation after the typing keyword: "Type, hello" -> "Type hello"
        raw = re.sub(r"^((?:please\s+)?(?:type|write))\s*[,:\-]\s*", r"\1 ", raw, flags=re.I)

        # 1. English with explicit target prefix:
        # e.g., "type this text in Word: Hello World", "write this in Word: How are you?", "write in words file This is my report", "write in txt file Meeting notes"
        m_en_target = re.match(
            r"^(?:please\s+)?(?:type|write)\s+(?:this\s+(?:text\s+)?in\s+(.+?)\s*:\s*(.+)|(?:in|into|on)\s+(the\s+document|document|the\s+words?\s+file|words?\s+file|word|the\s+text\s+file|text\s+file|txt\s+file|file|notepad|the\s+search\s+box|search\s+box|search\s+bar|the\s+address\s+bar|address\s+bar|the\s+powerpoint\s+title|powerpoint\s+title|the\s+title|title|powerpoint|the\s+website\s+input(?:\s+field)?|the\s+input(?:\s+field)?|website\s+input(?:\s+field)?|input(?:\s+field)?|excel(?:\s+cell)?|cell\s+[A-Za-z]{1,3}\d{1,5}|[A-Za-z]{1,3}\d{1,5}|vs\s*code|code)\s*[:\s]\s*(.+))$",
            raw,
            re.I,
        )
        if m_en_target:
            if m_en_target.group(1):
                tgt = self._normalize_target_hint(m_en_target.group(1))
                return m_en_target.group(2).strip(), tgt
            else:
                tgt = self._normalize_target_hint(m_en_target.group(3))
                return m_en_target.group(4).strip(), tgt

        # 2. English with target suffix:
        # e.g., "write hello in word file", "write hello in words file", "write hello in txt file", "write Ahmed in cell A1"
        m_en_suf = re.match(
            r"^(?:please\s+)?(?:type|write)\s+(.+?)\s+\b(?:in|into|on)\b\s+(the\s+document|document|the\s+words?\s+file|words?\s+file|word|the\s+text\s+file|text\s+file|txt\s+file|file|notepad|the\s+search\s+box|search\s+box|search\s+bar|the\s+address\s+bar|address\s+bar|the\s+website\s+input(?:\s+field)?|the\s+input(?:\s+field)?|website\s+input(?:\s+field)?|input(?:\s+field)?|the\s+powerpoint\s+title|powerpoint\s+title|the\s+title|title|powerpoint|excel(?:\s+cell)?|cell\s+[A-Za-z]{1,3}\d{1,5}|[A-Za-z]{1,3}\d{1,5}|vs\s*code|code)$",
            raw,
            re.I,
        )
        if m_en_suf:
            text = m_en_suf.group(1).strip()
            tgt = self._normalize_target_hint(m_en_suf.group(2))
            return text, tgt

        # 3. English general typing:
        # e.g., "type Hello World", "write How are you? My name is Ahmed", "type this here: Testing"
        m_en_gen = re.match(
            r"^(?:please\s+)?(?:type|write)\s+(?:this\s+)?(?:text\s+)?(?:where\s+the\s+cursor\s+is|here)?\s*[:\s]*\s*(.+)$",
            raw,
            re.I,
        )
        if m_en_gen:
            text = m_en_gen.group(1).strip()
            text = re.sub(r"^(?:here|this)\s*[:\s]\s*", "", text, flags=re.I).strip()
            return text, "current_cursor"

        return None

    def _is_contextual_open(self, norm: str) -> bool:
        patterns = [
            r"^(?:please\s+)?(?:open|launch)\s+(?:it|this|that|the folder i just created|the file i just created)$",
            r"^open\s+it$",
        ]
        return any(re.match(p, norm) for p in patterns)

    def _extract_create_folder(self, raw: str, norm: str) -> Optional[Tuple[str, Optional[str]]]:
        # English: "create folder Ahmed", "make a folder called XYZ", "create a new folder named Final Year Project"
        m_en = re.match(
            r"^(?:please\s+)?(?:create|make|new)\s+(?:a\s+)?(?:new\s+)?folder(?:\s+(?:called|named))?(?:\s+(.*))?$",
            raw,
            re.I,
        )
        if m_en:
            content = (m_en.group(1) or "").strip()
            name, loc = extract_location(content)
            return name, loc
        return None

    def _extract_create_file(self, raw: str, norm: str) -> Optional[Tuple[str, Optional[str]]]:
        # "create index.html", "new file style.css", "make a file called todo.txt"
        m_ext = re.match(r"^(?:please\s+)?(?:create|make|new)\s+(?:a\s+)?(?:new\s+)?(?:file\s+)?(?:(?:called|named)\s+)?([\w\-]+\.[a-z0-9]{1,8})$", raw, re.I)
        if m_ext:
            name, loc = extract_location(m_ext.group(1).strip())
            return name, loc

        m_en = re.match(r"^(?:please\s+)?(?:create|make|new)\s+(?:a\s+)?(?:new\s+)?file(?:\s+(?:called|named))?(?:\s+(.*))?$", raw, re.I)
        if m_en:
            content = (m_en.group(1) or "").strip()
            name, loc = extract_location(content)
            return name, loc

        return None

    def _extract_search(self, raw: str, norm: str) -> Optional[Tuple[str, Optional[str]]]:
        # "search for lofi beats on youtube"
        m_on = re.match(r"^(?:please\s+)?(?:search|look up|find)\s+(?:for\s+)?(.+?)\s+(?:on|in)\s+(youtube|google)$", raw, re.I)
        if m_on:
            return m_on.group(1).strip(), m_on.group(2).lower()

        # "search on youtube for lofi beats"
        m_on2 = re.match(r"^(?:please\s+)?(?:search|find)\s+(?:on|in)\s+(youtube|google)\s+(?:for\s+)?(.+)$", raw, re.I)
        if m_on2:
            return m_on2.group(2).strip(), m_on2.group(1).lower()

        # "search youtube for lofi beats" / "search google for python tutorials"
        m_site_for = re.match(r"^(?:please\s+)?(?:search|find)\s+(youtube|google)\s+(?:for\s+)?(.+)$", raw, re.I)
        if m_site_for:
            return m_site_for.group(2).strip(), m_site_for.group(1).lower()

        # General "search XYZ", "can you search XYZ?", "please search XYZ for me"
        m_gen = re.match(r"^(?:can you\s+|could you\s+|please\s+|can you please\s+)?(?:search|look up|find)\s+(?:for\s+)?(.+?)(?:\s+(?:for me|please))?$", raw, re.I)
        if m_gen:
            q = m_gen.group(1).strip()
            if q.lower() not in ("settings", "wifi", "bluetooth"):
                return q, None

        # "google search python tutorial" / "youtube search lofi"
        m_site_search = re.match(r"^(google|youtube)\s+search\s+(.+)$", raw, re.I)
        if m_site_search:
            return m_site_search.group(2).strip(), m_site_search.group(1).lower()

        # "google python tutorial"
        m_g = re.match(r"^google\s+(.+)$", raw, re.I)
        if m_g:
            return m_g.group(1).strip(), "google"

        return None

    def _extract_open_website(self, norm: str) -> Optional[str]:
        # English: "open youtube", "can you open youtube?", "please start youtube for me", "launch youtube"
        m_open = re.match(
            r"^(?:can you\s+|could you\s+|please\s+|can you please\s+)?(?:open|launch|start|play|go to|goto)\s+([a-z0-9\-]+(?:\.[a-z0-9\-]+)*)(?:\s+(?:for me|website|site|please))?$",
            norm,
            re.I
        )
        if m_open:
            tgt = m_open.group(1).lower()
            if tgt in WEB_ALIASES:
                return tgt
        return None

    def _extract_settings(self, norm: str) -> Optional[str]:
        m = re.match(r"^(?:open|show|launch)\s+(?:the\s+)?(.+?)\s+settings?$", norm)
        if m:
            key = m.group(1).lower().strip()
            if key in SETTINGS_PAGES:
                return key
        if norm in ("open settings", "open windows settings", "settings", "windows settings"):
            return "settings"
        return None

    def _extract_open_app(self, norm: str) -> Optional[str]:
        # English: "open chrome", "launch vs code", "start notepad", "open wps", "can you open wps office?", "please start chrome for me"
        m_en = re.match(
            r"^(?:can you\s+|could you\s+|please\s+|can you please\s+)?(?:open|launch|start|run)\s+(?:the\s+|my\s+)?(.+?)(?:\s+(?:for me|please|app|application|software))?$",
            norm,
            re.I
        )
        if m_en:
            cand = m_en.group(1).lower().strip()
            cand = re.sub(r"^(?:the\s+|my\s+)", "", cand).strip()
            cand = re.sub(r"\s+(?:app|application|software|program)$", "", cand).strip()
            if cand and cand not in ("it", "that", "this", "folder", "file", "drive", "something", "settings", "wifi", "bluetooth"):
                return cand
        return None

    def _extract_direct_capability(self, norm: str) -> Optional[Tuple[CapabilityType, Dict[str, Any]]]:
        # Document & Slide Management
        if norm in (
            "create a new document", "create a new word document", "create new document",
            "new document", "new word document", "create a new presentation", "create new presentation",
            "new presentation"
        ):
            return CapabilityType.CREATE_DOCUMENT, {"keys": "ctrl+n"}

        if norm in (
            "add a new slide", "new slide", "add slide", "insert slide", "insert a new slide"
        ):
            return CapabilityType.NEW_SLIDE, {"keys": "ctrl+m"}

        if norm in (
            "save the document", "save document", "save the presentation", "save presentation",
            "save it", "save this", "save", "save file", "save the file"
        ):
            return CapabilityType.SAVE_DOCUMENT, {"keys": "ctrl+s"}

        # Scrolling
        if any(p in norm for p in ["scroll down", "go down"]):
            return CapabilityType.SCROLL_DOWN, {"amount": 600}
        if any(p in norm for p in ["scroll up", "go up"]):
            return CapabilityType.SCROLL_UP, {"amount": 600}

        # Clipboard & Editing
        if norm in ("copy", "copy this", "copy it"):
            return CapabilityType.COPY, {"keys": "ctrl+c"}
        if norm in ("paste", "paste it here", "paste it", "paste this"):
            return CapabilityType.PASTE, {"keys": "ctrl+v"}
        if norm in ("cut", "cut this", "cut it"):
            return CapabilityType.CUT, {"keys": "ctrl+x"}
        if norm in ("undo", "undo that"):
            return CapabilityType.UNDO, {"keys": "ctrl+z"}
        if norm in ("redo", "redo that"):
            return CapabilityType.REDO, {"keys": "ctrl+y"}
        if norm in ("select all", "select everything"):
            return CapabilityType.SELECT_ALL, {"keys": "ctrl+a"}

        # Keys
        if norm in ("press enter", "enter"):
            return CapabilityType.ENTER, {"keys": "enter"}
        if norm in ("press escape", "escape", "esc", "cancel this"):
            return CapabilityType.ESCAPE, {"keys": "esc"}
        if norm in ("press tab", "tab"):
            return CapabilityType.TAB, {"keys": "tab"}
        if norm in ("close it", "close window", "close this window"):
            return CapabilityType.CLOSE_WINDOW, {}
        if norm in ("go forward", "forward"):
            return CapabilityType.GO_FORWARD, {"keys": "alt+right"}
        if norm in ("go back", "back"):
            return CapabilityType.GO_BACK, {"keys": "alt+left"}

        # Audio / Media
        if any(p in norm for p in ["volume up", "turn the volume up", "increase volume"]):
            return CapabilityType.VOLUME_UP, {"amount": 5}
        if any(p in norm for p in ["volume down", "lower the volume", "decrease volume"]):
            return CapabilityType.VOLUME_DOWN, {"amount": 5}
        if any(p in norm for p in ["mute", "mute the sound", "unmute"]):
            return CapabilityType.MUTE, {}
        if norm in ("pause the music", "pause music", "pause"):
            return CapabilityType.PAUSE, {}
        if norm in ("next song", "next track"):
            return CapabilityType.NEXT_TRACK, {}

        # Mouse
        if norm in ("right click", "right click here", "rite click"):
            return CapabilityType.RIGHT_CLICK, {}
        if norm in ("double click", "double click here"):
            return CapabilityType.DOUBLE_CLICK, {}
        if norm in ("left click", "click", "click here"):
            return CapabilityType.CLICK, {}

        # Tabs & Windows
        if norm in ("new tab", "open a new tab"):
            return CapabilityType.NEW_TAB, {"keys": "ctrl+t"}
        if norm in ("close tab", "close this tab"):
            return CapabilityType.CLOSE_TAB, {"keys": "ctrl+w"}
        if norm in ("next tab", "go to next tab"):
            return CapabilityType.NEXT_TAB, {"keys": "ctrl+tab"}
        if norm in ("previous tab", "prev tab", "go to previous tab"):
            return CapabilityType.PREVIOUS_TAB, {"keys": "ctrl+shift+tab"}
        if norm in ("refresh", "refresh page", "f5", "reload"):
            return CapabilityType.REFRESH_PAGE, {"keys": "f5"}
        if norm in ("zoom in", "zoom increase"):
            return CapabilityType.ZOOM_IN, {"keys": "ctrl+="}
        if norm in ("zoom out", "zoom decrease"):
            return CapabilityType.ZOOM_OUT, {"keys": "ctrl+-"}
        if norm in ("switch window", "switch to the other window"):
            return CapabilityType.SWITCH_WINDOW, {"keys": "alt+tab"}
        if norm in ("show desktop", "go to desktop"):
            return CapabilityType.HOTKEY, {"keys": "win+d"}
        if norm in ("take screenshot", "screenshot"):
            return CapabilityType.SCREENSHOT, {"keys": "win+shift+s"}
        if norm in ("minimize", "minimize window", "minimize this window"):
            return CapabilityType.MINIMIZE_WINDOW, {}
        if norm in ("maximize", "maximize window", "maximize this window"):
            return CapabilityType.MAXIMIZE_WINDOW, {}
        if norm in ("restore", "restore window", "restore this window"):
            return CapabilityType.RESTORE_WINDOW, {}
        if norm in ("snap left", "snap window left"):
            return CapabilityType.HOTKEY, {"keys": "win+left"}
        if norm in ("snap right", "snap window right"):
            return CapabilityType.HOTKEY, {"keys": "win+right"}

        # Windows Utilities
        if norm in ("open task manager", "task manager"):
            return CapabilityType.OPEN_TASK_MANAGER, {}
        if norm in ("open control panel", "control panel"):
            return CapabilityType.OPEN_CONTROL_PANEL, {}
        if norm in ("open device manager", "device manager"):
            return CapabilityType.OPEN_DEVICE_MANAGER, {}
        if norm in ("open command prompt", "open cmd", "cmd"):
            return CapabilityType.OPEN_COMMAND_PROMPT, {}
        if norm in ("open powershell", "powershell"):
            return CapabilityType.OPEN_POWERSHELL, {}
        if norm in ("open terminal", "terminal"):
            return CapabilityType.OPEN_TERMINAL, {}
        if norm in ("open vs code", "open vscode", "vscode"):
            return CapabilityType.OPEN_VSCODE, {}
        if norm in ("open project folder", "open my project"):
            return CapabilityType.OPEN_PROJECT_FOLDER, {}
        if norm in ("list files", "show files", "list files in this folder"):
            return CapabilityType.LIST_FILES, {}

        # System
        if norm in ("lock computer", "lock screen", "lock the screen"):
            return CapabilityType.LOCK_SCREEN, {}
        if norm in ("sleep", "sleep computer"):
            return CapabilityType.SLEEP, {}
        if norm in ("sign out", "log off"):
            return CapabilityType.SIGN_OUT, {}

        return None

    def _extract_drive(self, norm: str) -> Optional[str]:
        m = re.match(r"^(?:please\s+)?(?:open|go to|goto)\s+(?:the\s+)?([a-z])(?:\s+drive|\s+disk|:)$", norm)
        if m:
            return f"{m.group(1).upper()}:"
        return None

    def _extract_open_folder(self, norm: str) -> Optional[str]:
        m = re.match(r"^(?:please\s+)?(?:open|go to|show)\s+(?:the\s+|my\s+)?(desktop|downloads|documents|pictures|videos|music)(?:\s+folder)?$", norm)
        if m:
            return m.group(1).capitalize()
        return None

    def _extract_safe_command(self, norm: str) -> Optional[str]:
        if "ipconfig" in norm:
            return "ipconfig"
        if any(p in norm for p in ["check python version", "python version", "python check"]):
            return "python --version"
        if any(p in norm for p in ["check node version", "node version", "node check"]):
            return "node --version"
        if any(p in norm for p in ["check git version", "git version"]):
            return "git --version"
        return None

    def _extract_danger_capability(self, norm: str) -> Optional[Tuple[CapabilityType, Dict[str, Any]]]:
        # Close App
        m_close = re.match(r"^(?:close|quit|exit)\s+([a-z0-9\-]+)$", norm)
        if m_close:
            app = m_close.group(1).lower()
            if app in COMMON_APPS:
                return CapabilityType.CLOSE_APPLICATION, {"name": app, "target": app}

        if norm in ("close this window", "close window"):
            return CapabilityType.CLOSE_WINDOW, {"keys": "alt+f4"}

        # Power
        if norm in ("shutdown", "shut down"):
            return CapabilityType.SHUTDOWN, {}
        if norm in ("restart", "restart computer"):
            return CapabilityType.RESTART, {}

        # Delete
        m_del = re.match(r"^(?:delete|remove|erase)\s+(?:file|folder)?\s*(.+)$", norm)
        if m_del:
            tgt = m_del.group(1).strip()
            return CapabilityType.DELETE_FILE, {"name": tgt, "target": tgt}

        return None
