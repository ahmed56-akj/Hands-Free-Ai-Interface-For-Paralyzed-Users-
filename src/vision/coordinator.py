from typing import Optional, Tuple
import pyautogui
from src.context import ContextManager

pyautogui.PAUSE = 0.0
pyautogui.FAILSAFE = False


class VisionCoordinator:
    """Manages facial/eye tracking inputs and translates them safely into mouse actions."""

    def __init__(self, context: ContextManager):
        self.context = context
        self.screen_w, self.screen_h = pyautogui.size()

    def handle_move(self, norm_x: float, norm_y: float) -> None:
        if not self.context.mouse_active:
            return

        clamped_x = max(0.0, min(1.0, norm_x))
        clamped_y = max(0.0, min(1.0, norm_y))
        target_x = int(clamped_x * self.screen_w)
        target_y = int(clamped_y * self.screen_h)

        try:
            pyautogui.moveTo(target_x, target_y, _pause=False)
        except Exception as e:
            pass

    def handle_click(self) -> None:
        try:
            pyautogui.click()
        except Exception:
            pass

    def handle_right_click(self) -> None:
        try:
            pyautogui.rightClick()
        except Exception:
            pass

    def freeze_mouse(self) -> None:
        self.context.mouse_active = False

    def unfreeze_mouse(self) -> None:
        self.context.mouse_active = True
