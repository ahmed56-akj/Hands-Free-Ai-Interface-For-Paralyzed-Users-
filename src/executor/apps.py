import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

IS_WINDOWS = sys.platform.startswith("win")
APP_INDEX: Dict[str, str] = {}

# Administrative and sensitive applications that must not be launched without confirmation
SENSITIVE_APP_NAMES = {
    "registry editor", "regedit", "services", "local security policy", "security policy"
}


def _norm(name: str) -> str:
    return re.sub(r"[^\w ]", "", str(name).lower()).strip()


def build_app_index() -> Dict[str, str]:
    """Indexes installed Win32 and Microsoft Store applications.
    Excludes sensitive administrative utilities and user personal paths from disk cache."""
    if not IS_WINDOWS:
        return {}

    index: Dict[str, str] = {}
    roots = [
        Path(os.environ.get("ProgramData", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]

    for root in roots:
        if root.exists():
            for p in root.rglob("*.lnk"):
                name = _norm(p.stem)
                if name and name not in SENSITIVE_APP_NAMES:
                    index[name] = str(p)

    # Index Microsoft Store apps (Calculator, WhatsApp, new Notepad...) with disk cache
    cache_file = Path(__file__).resolve().parent.parent.parent / "app_index_cache.json"
    cached_store_apps = {}
    if cache_file.exists():
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_store_apps = json.load(f)
        except Exception:
            cached_store_apps = {}

    if cached_store_apps:
        for name, target in cached_store_apps.items():
            if name not in SENSITIVE_APP_NAMES and name not in index:
                index[name] = target
    else:
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json"],
                capture_output=True,
                text=True,
                timeout=10,
            ).stdout
            if out.strip():
                data = json.loads(out)
                apps = [data] if isinstance(data, dict) else data
                new_cache = {}
                user_prof = os.environ.get("USERPROFILE", "").lower()
                for a in apps:
                    name = _norm(a.get("Name", ""))
                    if not name or name in SENSITIVE_APP_NAMES:
                        continue
                    app_id = a.get("AppID", "")
                    # Exclude personal user paths from persistent cache to maintain privacy and portability
                    app_id_lower = app_id.lower()
                    if (user_prof and user_prof in app_id_lower) or ("users\\" in app_id_lower) or ("users/" in app_id_lower):
                        continue
                    app_target = "shell:AppsFolder\\" + app_id
                    new_cache[name] = app_target
                    if name not in index:
                        index[name] = app_target
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(new_cache, f, indent=2)
        except Exception as e:
            print(f"[APPS] Store app indexing skipped: {e}")

    APP_INDEX.clear()
    APP_INDEX.update(index)
    return APP_INDEX


def score_app_match(q: str, name: str) -> int:
    """Ranks application match candidate using token awareness and utility demotion."""
    qn = name.lower()
    qw = set(q.split())
    nw = set(qn.split())

    if q == qn:
        return 1000
    if qn == f"{q} office":
        return 950
    if qn == f"microsoft {q}":
        return 940
    if qn == f"visual studio {q}":
        return 940
    if qn == f"google {q}":
        return 940
    if qw == nw:
        return 900

    aux = {
        "tool", "tools", "configuration", "uninstall", "help", "docs",
        "doc", "pdf", "slides", "sheets", "pack", "installer", "setup",
        "update", "updater", "service", "crash", "handler",
    }
    penalty = 250 if (aux & nw) and not (aux & qw) else 0

    if qw.issubset(nw):
        return 750 - penalty - len(qn)
    if q in qn:
        return 550 - penalty - len(qn)

    # Partial word overlap
    shared = qw & nw
    if shared:
        return 300 - penalty + len(shared) * 20 - len(qn)

    return 0


def best_match(query: str, candidates: List[str]) -> Optional[str]:
    """Finds best matching name: exact > suite priority > token subset > close spelling."""
    q = _norm(query)
    names = list(candidates)
    if not q or not names:
        return None
    if q in names:
        return q

    # Score-based selection
    scored = [(score_app_match(q, n), n) for n in names]
    best_score, best_name = max(scored, key=lambda x: x[0])
    if best_score > 200:
        return best_name

    # Difflib close match fallback for small spelling differences
    close = difflib.get_close_matches(q, names, n=1, cutoff=0.7)
    return close[0] if close else None


def find_executable(name: str) -> Optional[str]:
    """Locates an executable on PATH or via Windows App Paths registry."""
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip()
    if not clean:
        return None

    for cand in (clean, clean + ".exe"):
        p = shutil.which(cand)
        if p:
            return p

    if IS_WINDOWS:
        try:
            import winreg
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(
                        hive,
                        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\\" + clean + ".exe",
                    ) as k:
                        val = winreg.QueryValue(k, None)
                        if val and os.path.exists(val):
                            return val
                except OSError:
                    continue
        except ImportError:
            pass

    return None


def open_application(name: str) -> Tuple[bool, str]:
    """Resolves and launches an application. Returns (success, status_message)."""
    if not APP_INDEX:
        build_app_index()

    key = best_match(name, list(APP_INDEX.keys()))
    if key:
        target = APP_INDEX[key]
        try:
            os.startfile(target)
            return True, f"Opened {key} (app)"
        except Exception as e:
            # Continue to executable fallback if shortcut launch fails
            pass

    exe = find_executable(name)
    if exe:
        try:
            os.startfile(exe)
            return True, f"Opened {name} (executable)"
        except Exception as e:
            pass

    # Windows Shell direct launch fallback (for registered protocol apps or system executables)
    if IS_WINDOWS:
        try:
            res = subprocess.run(["cmd", "/c", "start", "", name], capture_output=True, timeout=3, shell=True)
            if res.returncode == 0:
                return True, f"Opened {name} (Windows Shell)"
        except Exception:
            pass

    # Office suites fallback (e.g. user requests Word but has WPS Office / WordPad installed)
    name_lower = name.lower()
    if name_lower in ("winword", "word", "ms word", "microsoft word", "words file", "word file"):
        for fallback in ("wps office", "wpsdocs", "wordpad"):
            fb_key = best_match(fallback, list(APP_INDEX.keys()))
            if fb_key:
                try:
                    os.startfile(APP_INDEX[fb_key])
                    return True, f"Opened {fb_key} (as Word editor)"
                except Exception:
                    pass
            fb_exe = find_executable(fallback)
            if fb_exe:
                try:
                    os.startfile(fb_exe)
                    return True, f"Opened {fallback} (as Word editor)"
                except Exception:
                    pass

    if name_lower in ("excel", "ms excel", "microsoft excel", "spreadsheet"):
        for fallback in ("wps sheets", "wps office"):
            fb_key = best_match(fallback, list(APP_INDEX.keys()))
            if fb_key:
                try:
                    os.startfile(APP_INDEX[fb_key])
                    return True, f"Opened {fb_key} (as Excel spreadsheet)"
                except Exception:
                    pass

    if name_lower in ("powerpnt", "powerpoint", "ms powerpoint", "presentation"):
        for fallback in ("wps slides", "wps office"):
            fb_key = best_match(fallback, list(APP_INDEX.keys()))
            if fb_key:
                try:
                    os.startfile(APP_INDEX[fb_key])
                    return True, f"Opened {fb_key} (as PowerPoint presentation)"
                except Exception:
                    pass

    return False, f"Application '{name}' not found on this computer"
