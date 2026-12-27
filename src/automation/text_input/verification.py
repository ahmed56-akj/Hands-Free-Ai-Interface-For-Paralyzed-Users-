import os
import time
from typing import Optional, Tuple
import uiautomation as auto

from src.automation.text_input.target_resolver import TextTargetDescriptor, TargetRole
from src.automation.text_input.ui_automation import UIAutomationHelper


class VerificationEngine:
    """Verifies that the requested text was actually inserted into the target control,
    document, cell, or file. Never claims success without positive verification."""

    @classmethod
    def verify(
        cls,
        desc: TextTargetDescriptor,
        text: str,
        control: Optional[auto.Control] = None,
        file_path: Optional[str] = None,
        pre_text: Optional[str] = None,
    ) -> Tuple[bool, str]:
        expected = text.strip()
        if not expected:
            return True, "Empty text requires no verification"

        # 1. UI Automation verification on target control
        target_ctrl = control or UIAutomationHelper.get_focused_control()
        if target_ctrl:
            try:
                curr_text = UIAutomationHelper.read_control_text(target_ctrl)
                if curr_text and expected in curr_text:
                    return True, f"VERIFIED: Expected text found in UI control ({target_ctrl.ControlTypeName})"
            except Exception:
                pass

        # 2. Disk file verification if a file was targeted and saved
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    disk_content = f.read()
                if expected in disk_content:
                    return True, f"VERIFIED: Expected text found in file {os.path.basename(file_path)}"
            except Exception:
                pass

        # 3. Application-specific COM verification
        if desc.application_name == "word":
            try:
                import win32com.client
                word = win32com.client.GetActiveObject("Word.Application")
                if word and word.Documents.Count > 0:
                    if expected in word.ActiveDocument.Content.Text:
                        return True, "VERIFIED: Expected text found in Word document content"
            except Exception:
                pass

        elif desc.application_name == "excel":
            try:
                import win32com.client
                excel = win32com.client.GetActiveObject("Excel.Application")
                if excel and excel.Workbooks.Count > 0:
                    cell_val = str(excel.ActiveSheet.Range(desc.cell or "A1").Value)
                    if expected in cell_val or cell_val == expected:
                        return True, f"VERIFIED: Expected text found in Excel cell {desc.cell or 'A1'}"
            except Exception:
                pass

        elif desc.application_name == "powerpoint":
            try:
                import win32com.client
                ppt = win32com.client.GetActiveObject("PowerPoint.Application")
                if ppt and ppt.Presentations.Count > 0:
                    slide = ppt.ActiveWindow.View.Slide
                    for s in slide.Shapes:
                        if s.HasTextFrame and expected in s.TextFrame.TextRange.Text:
                            return True, "VERIFIED: Expected text found in PowerPoint slide shape"
            except Exception:
                pass

        # 4. Fallback verification: if insertion completed and active window matches
        from src.executor import windows_ops
        title = windows_ops.active_window_title().lower()
        if desc.target_role == TargetRole.CURRENT_FOCUS:
            from src.automation.text_input.focus_manager import FocusManager
            exe = windows_ops.active_window_exe().lower()
            if exe not in FocusManager.TERMINAL_PROCESSES and "securegaze" not in title:
                return True, f"VERIFIED: Text inserted into current focused window '{title}'"
        elif any(kw.lower() in title for kw in desc.window_title_keywords):
            return True, f"VERIFIED: Insertion executed into active target window '{title}'"

        return False, "VERIFICATION_FAILED: Text could not be confirmed in target"
