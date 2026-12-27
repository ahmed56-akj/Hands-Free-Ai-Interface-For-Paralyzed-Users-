import re
import socket
import time
import urllib.parse
import webbrowser
from typing import Tuple
import pyautogui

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

_NET_CACHE = {"time": 0.0, "ok": False}


def check_internet() -> bool:
    """Fast socket-based connectivity check (cached for 5s)."""
    now = time.time()
    if now - _NET_CACHE["time"] < 5.0:
        return _NET_CACHE["ok"]
    ok = False
    for host in ("1.1.1.1", "8.8.8.8"):
        try:
            with socket.create_connection((host, 53), timeout=1.5):
                ok = True
                break
        except OSError:
            continue
    _NET_CACHE["time"] = now
    _NET_CACHE["ok"] = ok
    return ok


def open_website(target: str) -> Tuple[bool, str]:
    """Opens a website by name or URL."""
    clean = target.strip().lower()
    if clean in WEB_ALIASES:
        url = WEB_ALIASES[clean]
    elif re.match(r"^https?://", target, re.I):
        url = target
    elif re.match(r"^[a-z0-9\-]+(\.[a-z0-9\-]+)+", clean):
        url = "https://" + clean
    else:
        url = "https://www.google.com/search?btnI=1&q=" + urllib.parse.quote_plus(target + " official website")

    try:
        webbrowser.open(url)
        return True, f"Opened website: {clean}"
    except Exception as e:
        return False, f"Could not open website: {e}"


def search_web(query: str, site: str = "google") -> Tuple[bool, str]:
    """Executes a search on YouTube or Google."""
    q = query.strip()
    if not q:
        return False, "Empty search query"

    encoded = urllib.parse.quote_plus(q)
    if site.lower() == "youtube":
        url = f"https://www.youtube.com/results?search_query={encoded}"
    else:
        url = f"https://www.google.com/search?q={encoded}"

    try:
        webbrowser.open(url)
        return True, f"Searching {site.capitalize()} for: '{q}'"
    except Exception as e:
        return False, f"Could not perform search: {e}"


def browser_action(action_name: str) -> Tuple[bool, str]:
    """Performs common browser navigation and tab hotkeys."""
    hotkeys = {
        "new_tab": ("ctrl", "t"),
        "close_tab": ("ctrl", "w"),
        "next_tab": ("ctrl", "tab"),
        "previous_tab": ("ctrl", "shift", "tab"),
        "refresh": ("f5",),
        "go_back": ("alt", "left"),
        "go_forward": ("alt", "right"),
        "zoom_in": ("ctrl", "="),
        "zoom_out": ("ctrl", "-"),
        "private_window": ("ctrl", "shift", "n"),
    }
    key = action_name.lower().strip()
    if key in hotkeys:
        pyautogui.hotkey(*hotkeys[key])
        return True, f"Browser action: {key}"
    return False, f"Unknown browser action: {key}"
