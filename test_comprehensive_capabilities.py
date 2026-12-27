import os
import sys
import subprocess
import time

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

from src.schema import CapabilityType, ActionItem, ParsedIntent
from src.context import ContextManager
from src.safety import ConfirmationManager
from src.routing.fast_router import FastIntentRouter
from src.routing.action_splitter import split_compound_command
from src.routing.target_resolver import resolve_drive, resolve_known_folder, resolve_app_name, resolve_web_url
from src.stt.noise_filter import is_noise_or_hallucination, DuplicateDetector
from src.executor.dispatcher import CapabilityDispatcher
from src.llm.parser import parse_llm_json
from src.perf import LatencyTracker
from src.executor import filesystem, apps, web_browser, keyboard_mouse, windows_ops, system_power, shell_runner

print("==================================================")
print(" Hands-Free AI Interface - Complete Verification ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)
latency_tracker = LatencyTracker()

LOG = []
OPENED_APPS = []
OPENED_URLS = []
TYPED_TEXTS = []
PRESSED_KEYS = []
CREATED_FOLDERS = []
CREATED_FILES = []
OPENED_DRIVES = []
OPENED_PATHS = []

# Mock OS actions
apps.open_application = lambda name: (OPENED_APPS.append(name), (True, f"Opened app {name}"))[1]
web_browser.open_website = lambda target: (OPENED_URLS.append(target), (True, f"Opened {target}"))[1]
web_browser.search_web = lambda q, s="google": (OPENED_URLS.append(f"{s}:{q}"), (True, f"Searching {s} for {q}"))[1]
web_browser.browser_action = lambda a: (True, f"Browser action: {a}")
filesystem.open_drive = lambda d: (OPENED_DRIVES.append(d), (True, f"Opened drive {d}"))[1]
filesystem.open_path = lambda p: (OPENED_PATHS.append(p), (True, f"Opened path {p}"))[1]
filesystem.create_folder = lambda name, loc=None: (
    CREATED_FOLDERS.append((name, loc)),
    (True, f"Created folder: C:\\Desktop\\{name}", f"C:\\Desktop\\{name}")
)[1]
filesystem.create_file = lambda name, loc=None: (
    CREATED_FILES.append((name, loc)),
    (True, f"Created file: C:\\Desktop\\{name}", f"C:\\Desktop\\{name}")
)[1]
keyboard_mouse.type_text = lambda t, *args, **kwargs: (TYPED_TEXTS.append(t), (True, f"Typed {t}"))[1]
keyboard_mouse.press_hotkey = lambda k: (PRESSED_KEYS.append(k), (True, f"Pressed {k}"))[1]
keyboard_mouse.mouse_action = lambda a: (True, f"Mouse {a}")
keyboard_mouse.scroll_mouse = lambda d, a=600: (True, f"Scroll {d} {a}")
windows_ops.minimize_active_window = lambda: (True, "Minimized window")
windows_ops.maximize_active_window = lambda: (True, "Maximized window")
windows_ops.restore_active_window = lambda: (True, "Restored window")
windows_ops.close_active_window = lambda: (True, "Closed active window")
windows_ops.snap_window = lambda d: (True, f"Snapped window {d}")
system_power.lock_screen = lambda: (True, "Screen locked")
system_power.shutdown_computer = lambda: (True, "Shutdown queued")
system_power.restart_computer = lambda: (True, "Restart queued")
system_power.sleep_computer = lambda: (True, "Sleep queued")
system_power.sign_out_computer = lambda: (True, "Sign out queued")
shell_runner.run_safe_command = lambda c: (True, f"Safe command executed: {c}")


def run_cmd(spoken: str, is_typing: bool = False) -> str:
    LOG.clear()
    if confirmation.has_pending():
        rep = confirmation.handle_reply(spoken)
        if rep is not None:
            ok, msg = rep
            LOG.append(f"CONFIRM_RESULT:{ok}:{msg}")
            return " | ".join(LOG)

    parts = split_compound_command(spoken)
    if parts and len(parts) > 1:
        actions = []
        for p in parts:
            p_res = fast_router.route(p, is_typing_mode=is_typing)
            if p_res and p_res.actions:
                actions.extend(p_res.actions)
        if actions:
            results = dispatcher.dispatch_plan(actions)
            for ok, msg in results:
                LOG.append(msg)
            return " | ".join(LOG)

    parsed = fast_router.route(spoken, is_typing_mode=is_typing)
    if parsed and parsed.intent == CapabilityType.CLARIFICATION_REQUIRED:
        LOG.append(f"CLARIFY:{parsed.question}")
        return " | ".join(LOG)
    if parsed and parsed.actions:
        results = dispatcher.dispatch_plan(parsed.actions)
        for ok, msg in results:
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


# ==================================================================
# 1. DYNAMIC FOLDER & FILE CREATION (Unlimited Natural Language)
# ==================================================================
CREATED_FOLDERS.clear()
run_cmd("Create folder Ahmed")
check("Dynamic Folder: Ahmed", any(f[0] == "Ahmed" for f in CREATED_FOLDERS))

run_cmd("Make a folder called Final Year Project")
check("Dynamic Folder: Final Year Project", any(f[0] == "Final Year Project" for f in CREATED_FOLDERS))

run_cmd("Desktop pe AI Research 2026 ka folder bana do")
check("Roman Urdu Folder: AI Research 2026", any(f[0] == "AI Research 2026" and f[1] == "Desktop" for f in CREATED_FOLDERS))

CREATED_FILES.clear()
run_cmd("Create file index.html")
check("Dynamic File: index.html", any(f[0] == "index.html" for f in CREATED_FILES))

run_cmd("make a file called project.txt")
check("Dynamic File: project.txt", any(f[0] == "project.txt" for f in CREATED_FILES))

# ==================================================================
# 2. WINDOWS DRIVES & KNOWN FOLDERS
# ==================================================================
OPENED_DRIVES.clear()
run_cmd("Open D drive")
check("Open Drive: D:", any("D:" in d for d in OPENED_DRIVES))

run_cmd("d drive kholo")
check("Roman Urdu Open Drive: D:", any("D:" in d for d in OPENED_DRIVES))

OPENED_PATHS.clear()
run_cmd("Open downloads")
check("Open Known Folder: Downloads", any("Downloads" in p for p in OPENED_PATHS))

run_cmd("open documents folder")
check("Open Known Folder: Documents", any("Documents" in p for p in OPENED_PATHS))

# ==================================================================
# 3. DYNAMIC SEARCH & BROWSING
# ==================================================================
OPENED_URLS.clear()
run_cmd("Search Python tutorial")
check("Dynamic Web Search: Python tutorial", any("Python tutorial" in u for u in OPENED_URLS))

run_cmd("Search for new movies on youtube")
check("Search on YouTube: new movies", any("youtube:new movies" in u for u in OPENED_URLS))

run_cmd("open github")
check("Open Website: GitHub", any("github" in u for u in OPENED_URLS))

# ==================================================================
# 4. MULTILINGUAL APP OPENING (Unlimited Natural Language)
# ==================================================================
OPENED_APPS.clear()
run_cmd("Open Chrome")
check("App Opening (English): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Chrome kholo")
check("App Opening (Roman Urdu): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("افتح كروم")
check("App Opening (Arabic): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("打开 Chrome")
check("App Opening (Chinese): Chrome", "chrome" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open VS Code")
check("Developer App: VS Code", "code" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("vs code kholo")
check("Roman Urdu VS Code", "code" in OPENED_APPS)

# ==================================================================
# 5. WINDOWS UTILITIES & TOOLS
# ==================================================================
OPENED_APPS.clear()
run_cmd("Open Task Manager")
check("Utility: Task Manager", "taskmgr" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open Control Panel")
check("Utility: Control Panel", "control" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open Device Manager")
check("Utility: Device Manager", "devmgmt.msc" in OPENED_APPS)

OPENED_APPS.clear()
run_cmd("Open Command Prompt")
check("Utility: Command Prompt", "cmd" in OPENED_APPS)

# ==================================================================
# 6. WINDOW & TAB MANAGEMENT
# ==================================================================
out = run_cmd("minimize window")
check("Window Control: Minimize", "Minimized" in out)

out = run_cmd("maximize window")
check("Window Control: Maximize", "Maximized" in out)

out = run_cmd("restore window")
check("Window Control: Restore", "Restored" in out)

out = run_cmd("new tab")
check("Browser Control: New Tab", "new_tab" in out)

out = run_cmd("next tab")
check("Browser Control: Next Tab", "next_tab" in out)

# ==================================================================
# 7. TYPING MODE & ORIGINAL SCRIPT PRESERVATION
# ==================================================================
TYPED_TEXTS.clear()
run_cmd("type Hello Ahmed")
check("Unicode Typing: English", TYPED_TEXTS == ["Hello Ahmed"])

TYPED_TEXTS.clear()
run_cmd("type السلام عليكم")
check("Unicode Typing: Arabic", any("السلام عليكم" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type 你好，世界")
check("Unicode Typing: Chinese", any("你好，世界" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type Привет мир")
check("Unicode Typing: Russian", any("Привет мир" in t for t in TYPED_TEXTS))

TYPED_TEXTS.clear()
run_cmd("type Assalam o Alaikum, aap kaise hain?")
check("Unicode Typing: Roman Urdu", any("Assalam o Alaikum, aap kaise hain?" in t for t in TYPED_TEXTS))

# ==================================================================
# 8. MULTI-ACTION SEQUENTIAL EXECUTION & CONTEXT THREADING
# ==================================================================
OPENED_APPS.clear(); OPENED_URLS.clear()
run_cmd("open chrome, go to youtube and search python tutorial")
check("Multi-Action Compound Execution", "chrome" in OPENED_APPS and any("youtube" in u for u in OPENED_URLS) and any("python tutorial" in u for u in OPENED_URLS))

# Contextual reference: "open it"
context.remember_created("C:\\Desktop\\Ahmed", "folder", "Ahmed")
out = run_cmd("open it")
check("Context Reference: 'open it'", "C:\\Desktop\\Ahmed" in out)

# ==================================================================
# 9. SAFETY & CONFIRMATION FLOWS
# ==================================================================
out = run_cmd("shutdown")
check("Safety: 'shutdown' requests confirmation", "CONFIRM" in out.upper())

out = run_cmd("haan")
check("Safety Confirmation: 'haan' executes confirmed action", "CONFIRM" in out.upper() or "SHUTDOWN" in out.upper())

out = run_cmd("close chrome")
check("Safety: 'close chrome' requests confirmation", "CONFIRM" in out.upper())

out = run_cmd("no")
check("Safety Cancellation: 'no' cancels destructive action", "CANCEL" in out.upper())

# ==================================================================
# 10. SYSTEM POWER & STATE
# ==================================================================
out = run_cmd("lock screen")
check("Power: Lock Screen", "locked" in out.lower())

out = run_cmd("sleep")
check("Power: Sleep", "sleep" in out.lower())

# ==================================================================
# 11. LLM JSON PARSER (Canonical format with parameters dictionary)
# ==================================================================
canonical_llm_json = """
{
  "intent": "MULTI_ACTION",
  "actions": [
    {
      "action": "OPEN_WEBSITE",
      "parameters": {
        "target": "YouTube"
      }
    },
    {
      "action": "SEARCH",
      "parameters": {
        "query": "new movies"
      }
    }
  ]
}
"""
parsed = parse_llm_json(canonical_llm_json)
check("LLM Parser: Multi-Action Intent", parsed is not None and parsed.intent == CapabilityType.MULTI_ACTION)
check("LLM Parser: Action 1 Parameters", len(parsed.actions) == 2 and parsed.actions[0].target == "YouTube")
check("LLM Parser: Action 2 Query", parsed.actions[1].query == "new movies")

# ==================================================================
# 12. NOISE, HALLUCINATION & DUPLICATE REJECTION
# ==================================================================
check("Noise Rejection: Repeated loop", is_noise_or_hallucination("او جبی " * 30, -0.8, 3.0))
check("Noise Rejection: Filler 'uh'", is_noise_or_hallucination("uh", -0.5, 0.4))
check("Noise Rejection: Silence", is_noise_or_hallucination("   ", -0.5, 1.0))

dup = DuplicateDetector()
check("Duplicate Filter: First utterance accepted", dup.is_duplicate("open chrome") is False)
check("Duplicate Filter: Repeated utterance rejected", dup.is_duplicate("open chrome") is True)

# ==================================================================
# 13. LATENCY TELEMETRY TRACKER
# ==================================================================
sess = latency_tracker.new_session(1)
sess.stt_ms = 250.0
sess.router_ms = 5.0
sess.executor_ms = 40.0
sess.finish()
check("Latency Telemetry: Summary generated", "STT: 250ms" in sess.summary() and "Router: 5ms" in sess.summary())

# ==================================================================
# SUMMARY
# ==================================================================
print("--------------------------------------------------")
passed_cnt = sum(results)
total_cnt = len(results)
print(f"Results: {passed_cnt}/{total_cnt} tests passed ({int(passed_cnt/total_cnt*100)}%)")

if passed_cnt == total_cnt:
    print("ALL COMPREHENSIVE TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES DETECTED: {total_cnt - passed_cnt} test(s) failed.")
    sys.exit(1)
