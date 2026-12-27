import os
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Tuple


class TargetRole(str, Enum):
    DOCUMENT_EDITOR = "DOCUMENT_EDITOR"
    TEXT_FIELD = "TEXT_FIELD"
    TEXT_AREA = "TEXT_AREA"
    SEARCH_FIELD = "SEARCH_FIELD"
    ADDRESS_BAR = "ADDRESS_BAR"
    CHAT_INPUT = "CHAT_INPUT"
    CODE_EDITOR = "CODE_EDITOR"
    SPREADSHEET_CELL = "SPREADSHEET_CELL"
    TITLE_FIELD = "TITLE_FIELD"
    BODY_FIELD = "BODY_FIELD"
    FILE_NAME_FIELD = "FILE_NAME_FIELD"
    FOLDER_NAME_FIELD = "FOLDER_NAME_FIELD"
    DIALOG_INPUT = "DIALOG_INPUT"
    CURRENT_FOCUS = "CURRENT_FOCUS"


@dataclass
class TextTargetDescriptor:
    target_role: TargetRole
    application_name: str
    window_title_keywords: List[str] = field(default_factory=list)
    control_type_names: List[str] = field(default_factory=list)
    cell: Optional[str] = None
    file_path: Optional[str] = None
    field_name: Optional[str] = None
    raw_hint: str = ""
    is_explicit: bool = False
    editable: bool = True
    target_name: str = ""


class UniversalTextTargetResolver:
    """Target-aware resolver that inspects user utterance or target hints and classifies
    the real target application, window, and control role without assuming blind typing."""

    def __init__(self):
        pass

    def resolve_target(
        self,
        target_hint: Optional[str] = None,
        text: Optional[str] = None,
        active_app: Optional[str] = None,
        cell: Optional[str] = None,
        file_path: Optional[str] = None,
    ) -> TextTargetDescriptor:
        hint_str = str(target_hint or "").strip()
        h_norm = hint_str.lower()
        h_clean = re.sub(r"[^\w .\-]", "", h_norm).strip()

        # 1. Spreadsheet Cell (Excel / WPS Sheets)
        # Check cell parameter or hint pattern e.g. "cell A1", "in A1", "B5"
        cell_match = None
        if cell:
            cell_match = cell.strip().upper()
        else:
            m_cell = re.search(r"\b(?:cell\s+)?([A-Za-z]{1,3}\d{1,5})\b", hint_str, re.I)
            if m_cell:
                cell_match = m_cell.group(1).upper()

        if cell_match or any(k in h_clean for k in ["excel", "sheet", "sheets", "spreadsheet", "ایکسل"]):
            return TextTargetDescriptor(
                target_role=TargetRole.SPREADSHEET_CELL,
                application_name="excel",
                window_title_keywords=["excel", "sheets", "spreadsheet", "wps office"],
                control_type_names=["EditControl", "CustomControl", "PaneControl"],
                cell=cell_match or "A1",
                raw_hint=hint_str,
                is_explicit=True,
                target_name="excel_cell",
            )

        # 2. PowerPoint (Title / Slide / Presentation)
        if any(k in h_clean for k in ["powerpoint", "powerpnt", "ppt", "slide", "presentation", "title", "پاور پوائنٹ"]):
            is_title = "title" in h_clean
            return TextTargetDescriptor(
                target_role=TargetRole.TITLE_FIELD if is_title else TargetRole.BODY_FIELD,
                application_name="powerpoint",
                window_title_keywords=["powerpoint", "slides", "presentation", "wps office"],
                control_type_names=["EditControl", "CustomControl", "PaneControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="powerpoint_title" if is_title else "powerpoint_body",
            )

        # 3. Plain-text / Code File directly specified (e.g. test.txt, script.py, notes.md)
        file_target = file_path
        if not file_target:
            m_file = re.search(r"\b([\w\-]+\.(?:txt|md|csv|log|json|xml|py|js|ts|html|css|cpp|java))\b", hint_str, re.I)
            if m_file:
                file_target = m_file.group(1)

        if file_target:
            ext = os.path.splitext(file_target)[1].lower()
            role = TargetRole.CODE_EDITOR if ext in [".py", ".js", ".ts", ".html", ".css", ".cpp", ".java", ".json"] else TargetRole.DOCUMENT_EDITOR
            app = "code" if role == TargetRole.CODE_EDITOR else "notepad"
            return TextTargetDescriptor(
                target_role=role,
                application_name=app,
                window_title_keywords=[file_target, "notepad", "code", "untitled"],
                control_type_names=["EditControl", "DocumentControl"],
                file_path=file_target,
                raw_hint=hint_str,
                is_explicit=True,
                target_name=f"file_{file_target}",
            )

        # 4. Word Document / WPS Writer / WordPad
        if any(k in h_clean for k in [
            "words file", "word file", "word", "winword", "doc", "docx",
            "wps writer", "wpsdocs", "wordpad", "ورڈ", "وورد"
        ]):
            return TextTargetDescriptor(
                target_role=TargetRole.DOCUMENT_EDITOR,
                application_name="word",
                window_title_keywords=["word", "wps", "document", "writer", "wordpad"],
                control_type_names=["DocumentControl", "EditControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="word_document",
            )

        # 5. Notepad / Text File
        if any(k in h_clean for k in [
            "txt file", "txt", "text file", "notepad", "note pad",
            "نوٹ پیڈ", "المفكرة", "记事本"
        ]):
            return TextTargetDescriptor(
                target_role=TargetRole.DOCUMENT_EDITOR,
                application_name="notepad",
                window_title_keywords=["notepad", "untitled", ".txt"],
                control_type_names=["EditControl", "DocumentControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="notepad",
            )

        # 6. VS Code / Code Editor
        if any(k in h_clean for k in ["vscode", "vs code", "visual studio code", "code editor", "code", "وی ایس کوڈ"]):
            return TextTargetDescriptor(
                target_role=TargetRole.CODE_EDITOR,
                application_name="code",
                window_title_keywords=["visual studio code", "code"],
                control_type_names=["DocumentControl", "EditControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="vscode_editor",
            )

        # 7. Browser Search Box
        if any(k in h_clean for k in [
            "search_box", "search box", "search bar", "search input", "search field",
            "search", "google search", "youtube search", "web search"
        ]):
            return TextTargetDescriptor(
                target_role=TargetRole.SEARCH_FIELD,
                application_name="browser",
                window_title_keywords=["chrome", "edge", "firefox", "brave", "opera"],
                control_type_names=["EditControl", "SearchControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="browser_search",
            )

        # 8. Browser / Explorer Address Bar
        if any(k in h_clean for k in ["address bar", "url bar", "url", "address"]):
            return TextTargetDescriptor(
                target_role=TargetRole.ADDRESS_BAR,
                application_name="browser",
                window_title_keywords=["chrome", "edge", "firefox", "file explorer", "explorer"],
                control_type_names=["EditControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="address_bar",
            )

        # 9. Dialog Inputs (File Name, Save As, Rename)
        if any(k in h_clean for k in ["file name", "filename", "save as", "rename"]):
            is_folder = "folder" in h_clean
            return TextTargetDescriptor(
                target_role=TargetRole.FOLDER_NAME_FIELD if is_folder else TargetRole.FILE_NAME_FIELD,
                application_name="dialog",
                window_title_keywords=["save", "open", "rename"],
                control_type_names=["EditControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="file_name_field",
            )

        # 10. Web Input / Form Field / Chat Input
        if any(k in h_clean for k in ["website input", "input field", "input", "username", "password", "form field"]):
            return TextTargetDescriptor(
                target_role=TargetRole.TEXT_FIELD,
                application_name="browser",
                window_title_keywords=["chrome", "edge", "firefox"],
                control_type_names=["EditControl"],
                field_name=h_clean,
                raw_hint=hint_str,
                is_explicit=True,
                target_name="web_input",
            )

        if "chat" in h_clean or "message" in h_clean:
            return TextTargetDescriptor(
                target_role=TargetRole.CHAT_INPUT,
                application_name="chat",
                window_title_keywords=["whatsapp", "teams", "slack", "discord", "chat"],
                control_type_names=["EditControl", "DocumentControl"],
                raw_hint=hint_str,
                is_explicit=True,
                target_name="chat_input",
            )

        # 11. Current Focus (Unspecified or Explicit "here" / "where the cursor is")
        return TextTargetDescriptor(
            target_role=TargetRole.CURRENT_FOCUS,
            application_name=active_app or "current",
            window_title_keywords=[],
            control_type_names=["EditControl", "DocumentControl", "TextControl", "CustomControl"],
            raw_hint=hint_str,
            is_explicit=False,
            target_name="current_focus",
        )
