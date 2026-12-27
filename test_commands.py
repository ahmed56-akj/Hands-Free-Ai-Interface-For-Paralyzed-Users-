import os
import sys
import subprocess

# Auto-re-execute in the project virtual environment if available and not already in use
_project_dir = os.path.dirname(os.path.abspath(__file__))
_venv_python = os.path.join(_project_dir, "venv", "Scripts", "python.exe")
if os.path.isfile(_venv_python):
    _curr = os.path.normcase(os.path.abspath(sys.executable))
    _target = os.path.normcase(os.path.abspath(_venv_python))
    if _curr != _target and os.environ.get("_SECUREGAZE_VENV_REEXEC") != "1":
        _env = dict(os.environ, _SECUREGAZE_VENV_REEXEC="1")
        sys.exit(subprocess.call([_venv_python] + sys.argv, env=_env))

import unittest
from unittest.mock import MagicMock

# Import modular components directly
from src.schema import CapabilityType, ActionItem, ParsedIntent
from src.context import ContextManager
from src.safety import ConfirmationManager
from src.routing.fast_router import FastIntentRouter
from src.routing.action_splitter import split_compound_command
from src.stt.noise_filter import is_noise_or_hallucination, DuplicateDetector
from src.executor.dispatcher import CapabilityDispatcher
from src.executor import filesystem
from src.executor import apps
from src.executor import web_browser
from src.executor import keyboard_mouse
from src.executor import windows_ops

print("==================================================")
print("   Running Complete SecureGaze Verification Suite  ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)

LOG = []
OPENED_APPS = []
OPENED_URLS = []
TYPED_TEXTS = []
PRESSED_KEYS = []
CREATED_FOLDERS = []
CREATED_FILES = []

# Mock low-level OS operations
apps.open_application = lambda name: (OPENED_APPS.append(name), (True, f"Opened app {name}"))[1]
web_browser.open_website = lambda target: (OPENED_URLS.append(target), (True, f"Opened {target}"))[1]
web_browser.search_web = lambda q, s="google": (OPENED_URLS.append(f"{s}:{q}"), (True, f"Searching {s} for {q}"))[1]
filesystem.create_folder = lambda name, loc=None: (
    CREATED_FOLDERS.append((name, loc)),
    (True, f"Created folder: C:\\Desktop\\{name}", f"C:\\Desktop\\{name}")
)[1]
filesystem.create_file = lambda name, loc=None: (
    CREATED_FILES.append((name, loc)),
    (True, f"Created file: C:\\Desktop\\{name}", f"C:\\Desktop\\{name}")
)[1]
filesystem.open_path = lambda path: (True, f"Opened {path}")
keyboard_mouse.type_text = lambda t, *args, **kwargs: (TYPED_TEXTS.append(t), (True, f"Typed {t}"))[1]
keyboard_mouse.press_hotkey = lambda k: (PRESSED_KEYS.append(k), (True, f"Pressed {k}"))[1]
keyboard_mouse.mouse_action = lambda a: (True, f"Mouse {a}")
keyboard_mouse.scroll_mouse = lambda d, a=600: (True, f"Scroll {d} {a}")

def run_cmd(spoken: str, is_typing: bool = False) -> str:
    LOG.clear()
    # Check confirmation reply
    if confirmation.has_pending():
        rep = confirmation.handle_reply(spoken)
        if rep is not None:
            ok, msg = rep
            LOG.append(f"CONFIRM_RESULT:{ok}:{msg}")
            return " | ".join(LOG)

    # Check compound commands
    parts = split_compound_command(spoken)
    if parts and len(parts) > 1:
        for p in parts:
            p_res = fast_router.route(p, is_typing_mode=is_typing)
            if p_res and p_res.actions:
                for a in p_res.actions:
                    ok, msg = dispatcher.dispatch(a)
                    LOG.append(msg)
        return " | ".join(LOG)

    # Single command
    parsed = fast_router.route(spoken, is_typing_mode=is_typing)
    if parsed and parsed.intent == CapabilityType.CLARIFICATION_REQUIRED:
        LOG.append(f"CLARIFY:{parsed.question}")
        return " | ".join(LOG)
    if parsed and parsed.actions:
        for a in parsed.actions:
            ok, msg = dispatcher.dispatch(a)
            LOG.append(msg)
        return " | ".join(LOG)
    if is_typing:
        dispatcher.dispatch(ActionItem(capability=CapabilityType.TYPE_TEXT, text=spoken))
        LOG.append(f"TYPED:{spoken}")
    else:
        LOG.append("NOT_UNDERSTOOD")
    return " | ".join(LOG)

results = []
def check(test_name: str, passed: bool, detail: str = ""):
    results.append(passed)
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {test_name}")
    if not passed and detail:
        print(f"       -> {detail}")

# 1. DYNAMIC FOLDER CREATION (No hardcoded values)
CREATED_FOLDERS.clear()
run_cmd("Create folder Ahmed")
check("Dynamic Folder: Ahmed", any(f[0] == "Ahmed" for f in CREATED_FOLDERS))

run_cmd("Create folder XYZ")
check("Dynamic Folder: XYZ", any(f[0] == "XYZ" for f in CREATED_FOLDERS))

run_cmd("Create folder Final Year Project")
check("Dynamic Folder: Final Year Project", any(f[0] == "Final Year Project" for f in CREATED_FOLDERS))

run_cmd("Create folder AI Research 2026")
check("Dynamic Folder: AI Research 2026", any(f[0] == "AI Research 2026" for f in CREATED_FOLDERS))

run_cmd("Desktop pe Ahmed ka folder bana do")
check("Roman Urdu Folder with Location (Desktop)", any(f[0] == "Ahmed" and f[1] == "Desktop" for f in CREATED_FOLDERS))

run_cmd("Downloads mein Testing folder bana")
check("Roman Urdu Folder with Location (Downloads)", any(f[0] == "Testing" and f[1] == "Downloads" for f in CREATED_FOLDERS))

# 2. DYNAMIC FILE CREATION
CREATED_FILES.clear()
run_cmd("Create file index.html")
check("Dynamic File: index.html", any(f[0] == "index.html" for f in CREATED_FILES))

run_cmd("make a file called todo.txt")
check("Dynamic File: todo.txt", any(f[0] == "todo.txt" for f in CREATED_FILES))

run_cmd("new file style.css")
check("Dynamic File: style.css", any(f[0] == "style.css" for f in CREATED_FILES))

# 3. DYNAMIC SEARCH QUERIES
OPENED_URLS.clear()
run_cmd("Search Python tutorial")
check("Dynamic Search: Python tutorial", any("Python tutorial" in u for u in OPENED_URLS))

run_cmd("search for lofi beats on youtube")
check("Search on YouTube: lofi beats", any("youtube:lofi beats" in u for u in OPENED_URLS))

# 4. TYPING MODE & LANGUAGE PRESERVATION
TYPED_TEXTS.clear()
run_cmd("type Hello Ahmed")
check("Explicit Typing: Hello Ahmed", TYPED_TEXTS == ["Hello Ahmed"])

TYPED_TEXTS.clear()
run_cmd("type 你好，我今天很好")
check("Language Preservation: Chinese", any("你好，我今天很好" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type مرحبا كيف حالك")
check("Language Preservation: Arabic", any("مرحبا كيف حالك" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type Привет, как дела?")
check("Language Preservation: Russian", any("Привет, как дела?" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type Assalam o Alaikum, aap kaise hain?")
check("Language Preservation: Roman Urdu", any("Assalam o Alaikum, aap kaise hain?" in t for t in TYPED_TEXTS))

# 5. MULTILINGUAL APP OPENING (All resolve to OPEN_APPLICATION)
OPENED_APPS.clear()
run_cmd("Open Chrome")
check("Multilingual App (English): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Chrome kholo")
check("Multilingual App (Roman Urdu): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("افتح كروم")
check("Multilingual App (Arabic): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("打开 Chrome")
check("Multilingual App (Chinese): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Ouvre Chrome")
check("Multilingual App (French): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Открой Chrome")
check("Multilingual App (Russian): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Öffne Chrome")
check("Multilingual App (German): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Abre Chrome")
check("Multilingual App (Spanish): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("نوٹ پیڈ کھولو")
check("Multilingual App (Urdu script): Notepad", "notepad" in OPENED_APPS)

# 6. COMPOUND MULTI-ACTION COMMANDS
OPENED_APPS.clear(); OPENED_URLS.clear()
run_cmd("open chrome, go to youtube and search python tutorial")
check("Compound Command: Chrome + YouTube + Search", "chrome" in OPENED_APPS and any("youtube" in u for u in OPENED_URLS) and any("python tutorial" in u for u in OPENED_URLS))

# 7. SHORT-TERM CONTEXT (Referential 'open it')
context.remember_created("C:\\Desktop\\Ahmed", "folder", "Ahmed")
out = run_cmd("open it")
check("Context Reference: 'open it' after creating folder", "C:\\Desktop\\Ahmed" in out)

context.clear()
out = run_cmd("open it")
check("Context Reference: 'open it' with no context triggers clarify", "CLARIFY" in out)

# 8. CLARIFICATION FOR MISSING PARAMETERS
out = run_cmd("create a folder")
check("Clarification: missing folder name", "CLARIFY" in out and "called" in out)

CREATED_FOLDERS.clear()
run_cmd("Projects")
check("Clarification Follow-up: 'Projects' becomes name", any(f[0] == "Projects" for f in CREATED_FOLDERS))

# 9. DANGEROUS OPERATIONS REQUIRING CONFIRMATION
out = run_cmd("close chrome")
check("Safety: 'close chrome' requests confirmation", "CONFIRM" in out.upper())

out = run_cmd("haan")
check("Safety Confirm: 'haan' executes confirmed action", "CONFIRM" in out.upper())

out = run_cmd("shutdown")
check("Safety: 'shutdown' requests confirmation", "CONFIRM" in out.upper())

out = run_cmd("no")
check("Safety Cancel: 'no' cancels action", "CANCEL" in out.upper())

# 10. NOISE & HALLUCINATION FILTERING
check("Noise: repeated loop rejected", is_noise_or_hallucination("او جبی " * 30, -0.8, 3.0))
check("Noise: filler 'uh' rejected", is_noise_or_hallucination("uh", -0.5, 0.4))
check("Noise: silence rejected", is_noise_or_hallucination("   ", -0.5, 1.0))
check("Speech: valid command accepted", not is_noise_or_hallucination("scroll down", -0.4, 1.2))

# 11. DUPLICATE DETECTOR
dup = DuplicateDetector()
check("Duplicate: first utterance accepted", dup.is_duplicate("open chrome") is False)
check("Duplicate: repeated utterance within 3s rejected", dup.is_duplicate("open chrome") is True)

print("--------------------------------------------------")
passed_cnt = sum(results)
total_cnt = len(results)
print(f"Results: {passed_cnt}/{total_cnt} tests passed ({int(passed_cnt/total_cnt*100)}%)")

if passed_cnt == total_cnt:
    print("ALL TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print("SOME TESTS FAILED.")
    sys.exit(1)
