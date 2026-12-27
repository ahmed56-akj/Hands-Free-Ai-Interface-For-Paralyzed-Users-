from typing import Optional
import eel
import gevent


class UIBridge:
    """Dispatches clean user-facing status messages to the Eel web frontend without blocking."""

    def __init__(self):
        self.main_loop = None

    def set_loop(self, loop):
        self.main_loop = loop

    def send_status(self, message: str) -> None:
        """Sends a clean status message to the UI (e.g., 'Listening...', 'Executing: Create folder')."""
        def _do_send():
            try:
                eel.update_log_js(message)
            except Exception:
                pass

        if self.main_loop is not None:
            try:
                self.main_loop.run_callback_threadsafe(lambda: gevent.spawn(_do_send))
                return
            except Exception:
                pass

        _do_send()
