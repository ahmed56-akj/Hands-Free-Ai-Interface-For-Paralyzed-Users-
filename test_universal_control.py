import os
import sys
import subprocess

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Auto-re-execute in the project virtual environment
_project_dir = os.path.dirname(os.path.abspath(__file__))
_venv_python = os.path.join(_project_dir, "venv", "Scripts", "python.exe")
if os.path.isfile(_venv_python):
    _curr = os.path.normcase(os.path.abspath(sys.executable))
    _target = os.path.normcase(os.path.abspath(_venv_python))
    if _curr != _target and os.environ.get("_SECUREGAZE_VENV_REEXEC") != "1":
        _env = dict(os.environ, _SECUREGAZE_VENV_REEXEC="1", PYTHONIOENCODING="utf-8")
        sys.exit(subprocess.call([_venv_python] + sys.argv, env=_env))

from src.schema import CapabilityType, ActionItem
from src.context import ContextManager
from src.safety import ConfirmationManager
from src.routing.fast_router import FastIntentRouter
from src.executor.dispatcher import CapabilityDispatcher
from src.executor import apps, web_browser, filesystem, keyboard_mouse

print("==================================================")
print(" Universal Computer Control Verification Suite    ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)

LOG = []
OPENED_APPS = []
OPENED_URLS = []
HOTKEYS_PRESSED = []
CREATED_FILES = []
RENAMED_FILES = []
COPIED_FILES = []
MOVED_FILES = []

apps.open_application = lambda name: (OPENED_APPS.append(name), (True, f"Opened {name}"))[1]
web_browser.open_website = lambda target: (OPENED_URLS.append(target), (True, f"Opened {target}"))[1]
web_browser.search_web = lambda q, s="google": (OPENED_URLS.append(f"{s}:{q}"), (True, f"Searched {s} for {q}"))[1]
keyboard_mouse.press_hotkey = lambda k: (HOTKEYS_PRESSED.append(k), (True, f"Hotkey: {k}"))[1]
filesystem.rename_path = lambda p, n: (RENAMED_FILES.append((p, n)), (True, f"Renamed {p} to {n}"))[1]
filesystem.copy_path = lambda s, d: (COPIED_FILES.append((s, d)), (True, f"Copied {s} to {d}"))[1]
filesystem.move_path = lambda s, d: (MOVED_FILES.append((s, d)), (True, f"Moved {s} to {d}"))[1]

results = []
def check(test_name: str, passed: bool, detail: str = ""):
    results.append(passed)
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {test_name}")
    if not passed and detail:
        print(f"       -> {detail}")

def run_cmd(spoken: str) -> str:
    LOG.clear()
    parsed = fast_router.route(spoken)
    if parsed and parsed.intent == CapabilityType.CLARIFICATION_REQUIRED:
        LOG.append(f"CLARIFY:{parsed.question}")
        return LOG[0]
    if parsed and parsed.actions:
        res = dispatcher.dispatch_plan(parsed.actions)
        for ok, msg in res:
            LOG.append(msg)
        return " | ".join(LOG)
    return "NOT_UNDERSTOOD"

# ==================================================================
# 1. APPLICATION OPENING (WPS, VS CODE, WORD, POWERPOINT, EXCEL)
# ==================================================================
OPENED_APPS.clear()
run_cmd("open wps")
check("Universal App: 'open wps' -> WPS Office", "wps office" in OPENED_APPS or "wps" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("launch wps")
check("Universal App: 'launch wps' -> WPS Office", "wps office" in OPENED_APPS or "wps" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("open vs code")
check("Universal App: 'open vs code' -> VS Code (code)", "code" in OPENED_APPS or "vs code" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("open vsa cosde")
check("Universal App Typo: 'open vsa cosde' -> VS Code", "code" in OPENED_APPS or "vs code" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("launch vs code")
check("Universal App: 'launch vs code' -> VS Code", "code" in OPENED_APPS or "vs code" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open Microsoft Word")
check("Universal App: 'Open Microsoft Word' -> winword", "winword" in OPENED_APPS or "word" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("start Word")
check("Universal App: 'start Word' -> winword", "winword" in OPENED_APPS or "word" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open PowerPoint")
check("Universal App: 'Open PowerPoint' -> powerpnt", "powerpnt" in OPENED_APPS or "powerpoint" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("start PowerPoint")
check("Universal App: 'start PowerPoint' -> powerpnt", "powerpnt" in OPENED_APPS or "powerpoint" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open Excel")
check("Universal App: 'Open Excel' -> excel", "excel" in OPENED_APPS)

# ==================================================================
# 2. UNIVERSAL SEARCH ("search bolo to search kar")
# ==================================================================
OPENED_URLS.clear()
run_cmd("search python tutorial")
check("Search: 'search python tutorial'", any("python tutorial" in u for u in OPENED_URLS))

OPENED_URLS.clear()
run_cmd("search for python tutorial")
check("Search Natural: 'search for python tutorial'", any("python tutorial" in u for u in OPENED_URLS))

OPENED_URLS.clear()
run_cmd("search on youtube for lofi beats")
check("Search on YouTube: 'search on youtube for lofi beats'", any("youtube:lofi beats" in u for u in OPENED_URLS))

OPENED_URLS.clear()
run_cmd("search google for machine learning")
check("Search Google: 'search google for machine learning'", any("google:machine learning" in u for u in OPENED_URLS))

# Standalone 'search' -> prompts clarification, then user answers
resp = run_cmd("search")
check("Search Alone: triggers clarification prompt", "CLARIFY" in resp)
OPENED_URLS.clear()
run_cmd("deep learning")
check("Search Follow-up: executes pending search query", any("deep learning" in u for u in OPENED_URLS))

# ==================================================================
# 3. DOCUMENT & PRESENTATION OPERATIONS (Word / PowerPoint)
# ==================================================================
HOTKEYS_PRESSED.clear()
run_cmd("create a new document")
check("Document: 'create a new document' (Ctrl+N)", "ctrl+n" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("create a new presentation")
check("Document: 'create a new presentation' (Ctrl+N)", "ctrl+n" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("add a new slide")
check("Document: 'add a new slide' (Ctrl+M)", "ctrl+m" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("save the document")
check("Document: 'save the document' (Ctrl+S)", "ctrl+s" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("save it as report.docx")
check("Document: 'save it as report.docx' (F12)", any("f12" in k or "ctrl+shift+s" in k for k in HOTKEYS_PRESSED))

# ==================================================================
# 4. GENERAL COMPUTER ACTIONS & EDITING SHORTCUTS
# ==================================================================
HOTKEYS_PRESSED.clear()
run_cmd("select all and copy it")
check("Compound: 'select all and copy it' (Ctrl+A and Ctrl+C)", "ctrl+a" in HOTKEYS_PRESSED and "ctrl+c" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("copy this")
check("Action: 'copy this' (Ctrl+C)", "ctrl+c" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("paste it")
check("Action: 'paste it' (Ctrl+V)", "ctrl+v" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("cut this")
check("Action: 'cut this' (Ctrl+X)", "ctrl+x" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("undo")
check("Action: 'undo' (Ctrl+Z)", "ctrl+z" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("redo")
check("Action: 'redo' (Ctrl+Y)", "ctrl+y" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("press enter")
check("Key: 'press enter'", "enter" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("press escape")
check("Key: 'press escape'", "esc" in HOTKEYS_PRESSED)

HOTKEYS_PRESSED.clear()
run_cmd("press tab")
check("Key: 'press tab'", "tab" in HOTKEYS_PRESSED)

# ==================================================================
# 5. FILE SYSTEM OPERATIONS (RENAME, COPY, MOVE, SEARCH)
# ==================================================================
context.remember_created("C:\\Desktop\\notes.txt", "file", "notes.txt")
RENAMED_FILES.clear()
run_cmd("rename it to final.txt")
check("File System: 'rename it to final.txt'", any("final.txt" in r[1] for r in RENAMED_FILES))

COPIED_FILES.clear()
run_cmd("copy this file to Desktop")
check("File System: 'copy this file to Desktop'", any("Desktop" in c[1] for c in COPIED_FILES))

MOVED_FILES.clear()
run_cmd("move this folder to Documents")
check("File System: 'move this folder to Documents'", any("Documents" in m[1] for m in MOVED_FILES))

# ==================================================================
# 6. COMPOUND BROWSER WORKFLOW
# ==================================================================
OPENED_APPS.clear()
OPENED_URLS.clear()
run_cmd("open Chrome and search YouTube for Python tutorials")
check("Compound Browser Workflow: Open Chrome + YouTube Search",
      "chrome" in OPENED_APPS and any("youtube:Python tutorials" in u for u in OPENED_URLS))

print("--------------------------------------------------")
passed_cnt = sum(results)
total_cnt = len(results)
print(f"Results: {passed_cnt}/{total_cnt} tests passed ({int(passed_cnt/total_cnt*100)}%)")

if passed_cnt == total_cnt:
    print("ALL UNIVERSAL COMPUTER CONTROL TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES DETECTED: {total_cnt - passed_cnt} test(s) failed.")
    sys.exit(1)
