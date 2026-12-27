import os
import re
import sys
from pathlib import Path
from typing import Optional, Dict

IS_WINDOWS = sys.platform.startswith("win")

# Application Aliases (English & typo-tolerant)
APP_ALIASES: Dict[str, str] = {
    # Chrome
    "chrome": "chrome",
    "google chrome": "chrome",
    "crome": "chrome",
    "crhome": "chrome",
    # VS Code
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "vsa cosde": "code",
    "vsa code": "code",
    "code": "code",
    # WPS Office
    "wps": "wps office",
    "wps office": "wps office",
    "wps writer": "wps writer",
    "wps sheets": "wps sheets",
    "wps spreadsheet": "wps sheets",
    "wps slides": "wps slides",
    "wps presentation": "wps slides",
    "wps pdf": "wps pdf",
    "wpsdocs": "wpsdocs",
    # Notepad
    "notepad": "notepad",
    "note pad": "notepad",
    # Calculator
    "calculator": "calc",
    "calc": "calc",
    # File Explorer
    "explorer": "explorer",
    "file explorer": "explorer",
    "windows explorer": "explorer",
    "my computer": "explorer",
    "this pc": "explorer",
    # Terminal / CLI
    "cmd": "cmd",
    "command prompt": "cmd",
    "terminal": "wt",
    "windows terminal": "wt",
    "powershell": "powershell",
    "ps": "powershell",
    # Other Common Apps
    "paint": "mspaint",
    "ms paint": "mspaint",
    "task manager": "taskmgr",
    "taskmgr": "taskmgr",
    "word": "winword",
    "ms word": "winword",
    "microsoft word": "winword",
    "excel": "excel",
    "ms excel": "excel",
    "microsoft excel": "excel",
    "powerpoint": "powerpnt",
    "ms powerpoint": "powerpnt",
    "microsoft powerpoint": "powerpnt",
    "ppt": "powerpnt",
    "control panel": "control",
    "device manager": "devmgmt.msc",
    "whatsapp": "whatsapp",
    "vlc": "vlc",
    "spotify": "spotify",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "mozilla firefox": "firefox",
    "brave": "brave",
}

# Website / Domain Aliases
WEB_ALIASES: Dict[str, str] = {
    "google": "https://www.google.com",
    "google.com": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "youtub": "https://www.youtube.com",
    "youtube.com": "https://www.youtube.com",
    "github": "https://github.com",
    "githup": "https://github.com",
    "github.com": "https://github.com",
    "gmail": "https://mail.google.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "linkedin": "https://www.linkedin.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chatgpt.com",
    "chat gpt": "https://chatgpt.com",
    "whatsapp web": "https://web.whatsapp.com",
    "reddit": "https://www.reddit.com",
}

# Windows Known Folders
KNOWN_FOLDERS = [
    "desktop", "downloads", "documents", "pictures", "videos", "music"
]


def resolve_drive(text: str) -> Optional[str]:
    """Resolves drive expressions like 'd drive', 'open d:', 'c drive', 'drive e' to 'D:\\'."""
    clean = text.strip().lower()
    m = re.search(r"\b(?:drive\s+)?([a-z])(?:\s+drive|\s+disk|:)?\b", clean)
    if m:
        letter = m.group(1).upper()
        drive_path = f"{letter}:\\"
        if not IS_WINDOWS or os.path.exists(drive_path):
            return drive_path
    return None


def resolve_known_folder(name: str) -> Optional[str]:
    """Resolves standard Windows user folders, accounting for OneDrive."""
    w = name.strip().lower()
    home = Path.home()

    if w in ("desktop", "surface"):
        for cand in (home / "OneDrive" / "Desktop", home / "Desktop"):
            if cand.is_dir():
                return str(cand)
        return str(home)

    for cand_name in KNOWN_FOLDERS:
        if w == cand_name or w.startswith(cand_name):
            cap = cand_name.capitalize()
            for cand in (home / cap, home / "OneDrive" / cap):
                if cand.is_dir():
                    return str(cand)

    return None


def resolve_folder_path(name: str) -> str:
    """
    Resolves a requested folder name (e.g. 'Ahmed', 'Ahmed folder', 'Downloads', 'Desktop')
    to its actual concrete Windows directory path.
    Searches user's Desktop (OneDrive / local), Documents, Downloads, user profile, and drives.
    If the requested custom folder does not exist yet on disk, creates it on Desktop to guarantee
    the 'Open folder' action succeeds and can be verified.
    """
    raw = name.strip()
    clean = re.sub(r'[<>:"/\\|?*]', "", raw).strip(" .")

    # Strip trailing or leading 'folder' keyword
    if clean.lower().endswith(" folder"):
        clean = clean[:-7].strip(" .")
    if clean.lower().startswith("folder "):
        clean = clean[7:].strip(" .")

    if not clean:
        clean = "New folder"

    # 1. Known Windows folders (Desktop, Downloads, Documents, etc.)
    kf = resolve_known_folder(clean)
    if kf:
        return kf

    # 2. Direct absolute or relative existing directory
    if os.path.isdir(raw):
        return os.path.abspath(raw)
    if os.path.isdir(clean):
        return os.path.abspath(clean)

    # 3. Candidate base directories
    home = Path.home()
    desk = resolve_known_folder("desktop") or str(home / "Desktop")
    docs = resolve_known_folder("documents") or str(home / "Documents")
    dls = resolve_known_folder("downloads") or str(home / "Downloads")

    roots = [desk, str(home / "Desktop"), str(home), docs, dls]

    # Add secondary drives if present
    for d_letter in ("D", "E", "F"):
        d_path = f"{d_letter}:\\"
        if os.path.isdir(d_path):
            roots.append(d_path)

    clean_lower = clean.lower()

    # Check direct children of candidate roots (case-insensitive)
    for root in roots:
        if root and os.path.isdir(root):
            try:
                for entry in os.scandir(root):
                    if entry.is_dir() and entry.name.lower() == clean_lower:
                        return entry.path
            except Exception:
                pass

    # Check 1 level deep inside Desktop, Documents, Downloads
    for root in (desk, docs, dls):
        if root and os.path.isdir(root):
            try:
                for sub in os.scandir(root):
                    if sub.is_dir():
                        try:
                            for entry in os.scandir(sub.path):
                                if entry.is_dir() and entry.name.lower() == clean_lower:
                                    return entry.path
                        except Exception:
                            pass
            except Exception:
                pass

    # 4. If not found anywhere, create on Desktop so folder exists and opens reliably
    fallback_path = os.path.join(desk, clean)
    try:
        os.makedirs(fallback_path, exist_ok=True)
    except Exception:
        pass
    return fallback_path


def resolve_app_name(query: str) -> str:
    """Resolves user spoken app name to registered canonical application alias."""
    clean = re.sub(r"[^\w ]", "", str(query).lower()).strip()
    return APP_ALIASES.get(clean, clean)


def resolve_web_url(query: str) -> Optional[str]:
    """Resolves website name or alias to full HTTPS URL."""
    clean = query.strip().lower()
    if clean in WEB_ALIASES:
        return WEB_ALIASES[clean]
    if re.match(r"^https?://", clean):
        return clean
    if re.match(r"^[a-zA-Z0-9\-]+(\.[a-zA-Z]{2,})+(/.*)?$", clean):
        return f"https://{clean}"
    return None
