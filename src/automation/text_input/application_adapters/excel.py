import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.executor import windows_ops


class ExcelAdapter:
    """Specialized adapter for Microsoft Excel and WPS Sheets cell inputs."""

    @classmethod
    def insert_text(cls, text: str, cell: Optional[str] = "A1") -> Tuple[bool, str, str]:
        cell_ref = (cell or "A1").strip().upper()

        # 1. Try Microsoft Excel COM Automation
        try:
            import win32com.client
            excel = None
            try:
                excel = win32com.client.GetActiveObject("Excel.Application")
            except Exception:
                try:
                    excel = win32com.client.Dispatch("Excel.Application")
                except Exception:
                    excel = None

            if excel:
                excel.Visible = True
                if excel.Workbooks.Count == 0:
                    excel.Workbooks.Add()
                ws = excel.ActiveSheet
                target_range = ws.Range(cell_ref)
                target_range.Value = text
                time.sleep(0.05)

                # Verify cell value matches inserted text
                val = str(target_range.Value)
                if text.strip() in val or val == text.strip():
                    return True, f"Excel COM: Successfully wrote and verified '{text}' in cell {cell_ref}", "com"
        except Exception:
            pass

        # 2. UI Automation / WPS Sheets Fallback via Go To Dialog (Ctrl+G)
        keywords = ["excel", "wps sheets", "spreadsheet", "wps office"]
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("excel")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate Excel / Spreadsheet window", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # Use Ctrl+G to select the specific cell
        KeyboardFallback.press_hotkey("ctrl+g")
        time.sleep(0.1)
        ClipboardInput.paste_text(cell_ref, restore_clipboard=False)
        time.sleep(0.05)
        KeyboardFallback.press_hotkey("enter")
        time.sleep(0.1)

        # Insert the text into the cell
        ok_paste, msg_paste = ClipboardInput.paste_text(text)
        time.sleep(0.05)
        KeyboardFallback.press_hotkey("enter")

        return ok_paste, f"Excel Cell ({cell_ref}): {msg_paste}", "clipboard"
