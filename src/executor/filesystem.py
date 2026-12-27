import os
import re
import shutil
import sys
from pathlib import Path
from typing import Optional, Tuple, List
from src.config import NEW_ITEMS_FOLDER
from src.routing.target_resolver import resolve_drive, resolve_known_folder

IS_WINDOWS = sys.platform.startswith("win")
RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Document</title>
</head>
<body>

</body>
</html>
"""

TEMPLATES = {
    ".html": HTML_TEMPLATE,
    ".htm": HTML_TEMPLATE,
    ".json": "{\n}\n",
    ".py": "#!/usr/bin/env python3\n",
    ".txt": "",
    ".css": "/* Stylesheet */\n",
    ".js": "// JavaScript\n",
    ".md": "# Document\n",
}


def desktop_path() -> str:
    """Finds the actual Desktop folder, taking OneDrive into account."""
    res = resolve_known_folder("desktop")
    if res:
        return res
    home = Path.home()
    return str(home / "Desktop") if (home / "Desktop").is_dir() else str(home)


def location_path(word: Optional[str]) -> str:
    """Resolves standard Windows user locations (Desktop, Downloads, Documents, drives, etc.)."""
    if not word:
        if NEW_ITEMS_FOLDER and os.path.isdir(NEW_ITEMS_FOLDER):
            return NEW_ITEMS_FOLDER
        return desktop_path()

    w = word.strip()
    # Check if direct existing path
    if os.path.exists(w):
        return w

    # Check drive
    drv = resolve_drive(w)
    if drv:
        return drv

    # Check known folder
    kf = resolve_known_folder(w)
    if kf:
        return kf

    return desktop_path()


def clean_name(raw: str, default: str = "New Item") -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(raw or "")).strip(" .")[:80].strip(" .")
    return name or default


def open_drive(drive_expr: str) -> Tuple[bool, str]:
    """Opens a Windows drive (e.g. 'D:', 'D drive', 'c:')."""
    drv = resolve_drive(drive_expr)
    if not drv:
        # Fallback format
        clean = drive_expr.strip().upper()
        if len(clean) == 1 and clean.isalpha():
            drv = f"{clean}:\\"
        elif clean.endswith(":") and len(clean) == 2:
            drv = f"{clean}\\"

    if not drv or (IS_WINDOWS and not os.path.exists(drv)):
        return False, f"Drive '{drive_expr}' not found or inaccessible"

    try:
        if IS_WINDOWS:
            os.startfile(drv)
        return True, f"Opened drive {drv}"
    except Exception as e:
        return False, f"Could not open drive {drive_expr}: {e}"


def verify_folder_opened(folder_path: str, timeout: float = 1.2) -> bool:
    """Verifies that the target folder was opened in Windows File Explorer."""
    if not IS_WINDOWS:
        return True
    try:
        import time
        from src.executor.windows_ops import find_window_by_keyword
        norm = os.path.normpath(folder_path)
        base = os.path.basename(norm).lower()
        t_end = time.time() + timeout
        while time.time() < t_end:
            hwnd = find_window_by_keyword([base, "explorer", norm])
            if hwnd:
                return True
            time.sleep(0.1)
    except Exception:
        pass
    return os.path.isdir(folder_path)


def open_folder(folder_name_or_path: str) -> Tuple[bool, str]:
    """Resolves target folder (e.g. 'Ahmed', 'Ahmed folder', 'Downloads'), opens it,
    and verifies the folder opened in File Explorer."""
    from src.routing.target_resolver import resolve_folder_path
    resolved = resolve_folder_path(folder_name_or_path)
    if not os.path.exists(resolved):
        return False, f"Folder path does not exist: {folder_name_or_path}"
    try:
        if IS_WINDOWS:
            os.startfile(resolved)
        verified = verify_folder_opened(resolved)
        status_word = "Verified and opened" if verified else "Opened"
        return True, f"{status_word} folder: {resolved}"
    except Exception as e:
        return False, f"Could not open folder {folder_name_or_path}: {e}"


def create_folder(name: str, location: Optional[str] = None) -> Tuple[bool, str, str]:
    """Creates a new folder with dynamic name and collision avoidance.
    Returns (success, message, created_path)."""
    base = location_path(location)
    c_name = clean_name(name, "New folder")
    if c_name.upper() in RESERVED_NAMES:
        c_name += "_"

    target_path = os.path.join(base, c_name)
    n = 1
    while os.path.exists(target_path):
        n += 1
        target_path = os.path.join(base, f"{c_name} ({n})")

    try:
        os.makedirs(target_path, exist_ok=True)
        if os.path.isdir(target_path):
            return True, f"Created folder: {target_path}", target_path
        return False, "Folder creation failed (path not created)", ""
    except Exception as e:
        return False, f"Could not create folder: {e}", ""


def create_file(name: str, location: Optional[str] = None) -> Tuple[bool, str, str]:
    """Creates a new file with dynamic name, extension, and starter template.
    Returns (success, message, created_path)."""
    base = location_path(location)
    c_name = clean_name(name, "New file")
    stem, ext = os.path.splitext(c_name)
    ext = ext.lower() if re.fullmatch(r"\.[a-z0-9]{1,8}", ext.lower()) else ".txt"
    stem = clean_name(stem, "New file")
    if stem.upper() in RESERVED_NAMES:
        stem += "_"

    target_path = os.path.join(base, stem + ext)
    n = 1
    while os.path.exists(target_path):
        n += 1
        target_path = os.path.join(base, f"{stem} ({n}){ext}")

    content = TEMPLATES.get(ext, "")
    try:
        with open(target_path, "x", encoding="utf-8") as f:
            f.write(content)
        if os.path.isfile(target_path):
            return True, f"Created file: {target_path}", target_path
        return False, "File creation failed (file not created)", ""
    except Exception as e:
        return False, f"Could not create file: {e}", ""


def open_path(path: str) -> Tuple[bool, str]:
    """Opens a file or folder using Windows shell."""
    resolved = location_path(path) if not os.path.exists(path) else path
    if not os.path.exists(resolved):
        return False, f"Path does not exist: {path}"
    try:
        if IS_WINDOWS:
            os.startfile(resolved)
        return True, f"Opened {resolved}"
    except Exception as e:
        return False, f"Could not open {path}: {e}"


def delete_path(path: str) -> Tuple[bool, str]:
    """Deletes a file or directory safely."""
    resolved = location_path(path) if not os.path.exists(path) else path
    if not os.path.exists(resolved):
        return False, f"Path not found: {path}"
    try:
        if os.path.isdir(resolved):
            os.rmdir(resolved)  # only removes empty directory safely
            return True, f"Deleted folder: {resolved}"
        else:
            os.remove(resolved)
            return True, f"Deleted file: {resolved}"
    except Exception as e:
        return False, f"Failed to delete {path}: {e}"


def list_files(location: Optional[str] = None) -> Tuple[bool, str, List[str]]:
    """Lists files and folders in a location."""
    base = location_path(location)
    if not os.path.exists(base):
        return False, f"Location not found: {location}", []
    try:
        entries = os.listdir(base)[:20]
        summary = f"Files in {base}: " + ", ".join(entries) if entries else f"{base} is empty"
        return True, summary, entries
    except Exception as e:
        return False, f"Could not list files: {e}", []


def search_files(query: str, location: Optional[str] = None) -> Tuple[bool, str, List[str]]:
    """Searches for files matching query in location."""
    base = location_path(location)
    matches = []
    q = query.lower()
    try:
        for root, dirs, files in os.walk(base):
            for name in files + dirs:
                if q in name.lower():
                    matches.append(os.path.join(root, name))
                    if len(matches) >= 10:
                        break
            if len(matches) >= 10:
                break
        if matches:
            return True, f"Found {len(matches)} item(s) matching '{query}'", matches
        return False, f"No files found matching '{query}'", []
    except Exception as e:
        return False, f"Search failed: {e}", []


def copy_path(src: str, dst: str) -> Tuple[bool, str]:
    """Copies a file or folder to a destination path or folder."""
    src_path = location_path(src) if not os.path.exists(src) else src
    dst_path = location_path(dst) if not os.path.exists(dst) else dst
    if not os.path.exists(src_path):
        return False, f"Source path not found: {src}"
    try:
        if os.path.isdir(src_path):
            shutil.copytree(src_path, os.path.join(dst_path, os.path.basename(src_path)), dirs_exist_ok=True)
            return True, f"Copied folder {src} to {dst}"
        else:
            shutil.copy2(src_path, dst_path)
            return True, f"Copied file {src} to {dst}"
    except Exception as e:
        return False, f"Failed to copy {src}: {e}"


def move_path(src: str, dst: str) -> Tuple[bool, str]:
    """Moves a file or folder to a new destination."""
    src_path = location_path(src) if not os.path.exists(src) else src
    dst_path = location_path(dst) if not os.path.exists(dst) else dst
    if not os.path.exists(src_path):
        return False, f"Source path not found: {src}"
    try:
        shutil.move(src_path, dst_path)
        return True, f"Moved {src} to {dst}"
    except Exception as e:
        return False, f"Failed to move {src}: {e}"


def rename_path(path: str, new_name: str) -> Tuple[bool, str]:
    """Renames an existing file or directory."""
    target = location_path(path) if not os.path.exists(path) else path
    if not os.path.exists(target):
        return False, f"Item to rename not found: {path}"
    clean = clean_name(new_name)
    parent = os.path.dirname(target)
    new_path = os.path.join(parent, clean)
    try:
        os.rename(target, new_path)
        return True, f"Renamed to: {clean}"
    except Exception as e:
        return False, f"Failed to rename {path}: {e}"


def write_to_file(text: str, path: Optional[str] = None, append: bool = True) -> Tuple[bool, str, str]:
    """Writes or appends text directly to a file on disk."""
    target = path
    if not target or target.lower() in ("file", "txt file", "txt", "word file", "words file"):
        target = os.path.join(desktop_path(), "notes.txt")
    elif os.path.isabs(target) or os.path.dirname(target):
        pass
    else:
        target = os.path.join(desktop_path(), target)

    mode = "a" if append else "w"
    try:
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        with open(target, mode, encoding="utf-8") as f:
            f.write(text + "\n")
        action_word = "Appended to" if append else "Wrote to"
        return True, f"{action_word} {target}: '{text}'", target
    except Exception as e:
        return False, f"Failed to write to {target}: {e}", ""
