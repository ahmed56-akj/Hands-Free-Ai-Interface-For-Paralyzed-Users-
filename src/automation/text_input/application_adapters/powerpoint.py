import time
from typing import Optional, Tuple

from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.executor import windows_ops


class PowerPointAdapter:
    """Specialized adapter for Microsoft PowerPoint and WPS Slides titles and shapes."""

    @classmethod
    def insert_text(cls, text: str, is_title: bool = True) -> Tuple[bool, str, str]:
        # 1. Try Microsoft PowerPoint COM Automation
        try:
            import win32com.client
            ppt = None
            try:
                ppt = win32com.client.GetActiveObject("PowerPoint.Application")
            except Exception:
                try:
                    ppt = win32com.client.Dispatch("PowerPoint.Application")
                except Exception:
                    ppt = None

            if ppt:
                ppt.Visible = True
                if ppt.Presentations.Count == 0:
                    pres = ppt.Presentations.Add()
                    # Add a title slide (layout 1)
                    pres.Slides.Add(1, 1)
                else:
                    pres = ppt.ActivePresentation
                    if pres.Slides.Count == 0:
                        pres.Slides.Add(1, 1)

                slide = ppt.ActiveWindow.View.Slide
                target_shape = None
                if is_title and slide.Shapes.HasTitle:
                    target_shape = slide.Shapes.Title
                else:
                    for s in slide.Shapes:
                        if s.HasTextFrame:
                            target_shape = s
                            break

                if target_shape:
                    target_shape.TextFrame.TextRange.Text = text
                    time.sleep(0.05)
                    # Verify text
                    if text.strip() in target_shape.TextFrame.TextRange.Text:
                        return True, f"PowerPoint COM: Inserted and verified text in slide shape", "com"
        except Exception:
            pass

        # 2. UI Automation / WPS Slides Fallback
        keywords = ["powerpoint", "wps slides", "presentation", "wps office"]
        hwnd = windows_ops.find_window_by_keyword(keywords)
        if not hwnd:
            from src.executor import apps
            apps.open_application("powerpoint")
            t_end = time.time() + 3.0
            while time.time() < t_end:
                hwnd = windows_ops.find_window_by_keyword(keywords)
                if hwnd:
                    break
                time.sleep(0.1)

        if not hwnd:
            return False, "Could not locate PowerPoint / Slides window", "none"

        windows_ops.force_foreground_window(hwnd)
        time.sleep(0.15)

        # Select title or body placeholder
        KeyboardFallback.press_hotkey("esc")
        time.sleep(0.04)
        KeyboardFallback.press_hotkey("tab")
        time.sleep(0.05)

        ok_paste, msg_paste = ClipboardInput.paste_text(text)
        return ok_paste, f"PowerPoint Shape: {msg_paste}", "clipboard"
