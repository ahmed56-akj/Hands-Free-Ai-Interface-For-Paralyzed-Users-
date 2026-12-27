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
from src.stt.language import format_typed_text, is_ascii_english
from src.stt.noise_filter import is_noise_or_hallucination
from src.llm.prompt import get_system_prompt
from src.executor import apps, web_browser, filesystem, keyboard_mouse

print("==================================================")
print(" English-Only Voice Command Interpretation Suite ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)

LOG = []
OPENED_APPS = []
OPENED_URLS = []
CREATED_FOLDERS = []
TYPED_TEXTS = []
SEARCH_QUERIES = []

apps.open_application = lambda name: (OPENED_APPS.append(name), (True, f"Opened app {name}"))[1]
web_browser.open_website = lambda target: (OPENED_URLS.append(target), (True, f"Opened {target}"))[1]
web_browser.search_web = lambda query, *args, **kwargs: (SEARCH_QUERIES.append(query), (True, f"Searched {query}"))[1]
filesystem.create_folder = lambda name, loc=None: (
    CREATED_FOLDERS.append((name, loc)),
    (True, f"Created folder: C:\\Desktop\\{name}", f"C:\\Desktop\\{name}")
)[1]
keyboard_mouse.type_text = lambda t, *args, **kwargs: (TYPED_TEXTS.append(t), (True, f"Typed {t}"))[1]


def run_cmd(spoken: str, is_typing: bool = False) -> str:
    LOG.clear()
    parsed = fast_router.route(spoken, is_typing_mode=is_typing)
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
# 1. LLM PROMPT ENFORCES ENGLISH ONLY
# ==================================================================
prompt_str = get_system_prompt()
check(
    "Prompt Enforces English Only",
    "English" in prompt_str and "Urdu" not in prompt_str and "Hindi" not in prompt_str,
    detail="Prompt contains non-English references"
)

# ==================================================================
# 2. ENGLISH PHRASING VARIATIONS -> OPEN_WEBSITE
# ==================================================================
phrasings_youtube = [
    "Open YouTube",
    "Please open YouTube",
    "Can you open YouTube?",
    "Launch YouTube",
    "Start YouTube",
]
for phrase in phrasings_youtube:
    OPENED_URLS.clear()
    run_cmd(phrase)
    check(
        f"OPEN_WEBSITE variation: '{phrase}'",
        any("youtube" in u.lower() for u in OPENED_URLS),
        f"Got: {OPENED_URLS}"
    )

# ==================================================================
# 3. ENGLISH PHRASING VARIATIONS -> OPEN_APPLICATION
# ==================================================================
phrasings_chrome = [
    "Open Chrome",
    "Please open Chrome",
    "Can you open Chrome?",
    "Launch Chrome",
    "Start Chrome",
]
for phrase in phrasings_chrome:
    OPENED_APPS.clear()
    run_cmd(phrase)
    check(
        f"OPEN_APPLICATION variation: '{phrase}'",
        any("chrome" in a.lower() for a in OPENED_APPS),
        f"Got: {OPENED_APPS}"
    )

OPENED_APPS.clear()
run_cmd("Open VS Code")
check("OPEN_APPLICATION: 'Open VS Code'", any("code" in a.lower() for a in OPENED_APPS))

# ==================================================================
# 4. ENGLISH COMMAND VARIATIONS -> FOLDERS, SEARCH & CONTROLS
# ==================================================================
CREATED_FOLDERS.clear()
run_cmd("Make a folder called Ahmed")
check("CREATE_FOLDER: 'Make a folder called Ahmed'", any(f[0] == "Ahmed" for f in CREATED_FOLDERS))

CREATED_FOLDERS.clear()
run_cmd("Create folder Ahmed on Desktop")
check("CREATE_FOLDER: with location 'Desktop'", any(f[0] == "Ahmed" and f[1] == "Desktop" for f in CREATED_FOLDERS))

SEARCH_QUERIES.clear()
run_cmd("Search for Python tutorials")
check("SEARCH_WEB: 'Search for Python tutorials'", any("python tutorials" in q.lower() for q in SEARCH_QUERIES))

p_scroll = fast_router.route("Scroll down")
check("SCROLL_DOWN: 'Scroll down'", p_scroll and p_scroll.intent == CapabilityType.SCROLL_DOWN)

p_back = fast_router.route("Go back")
check("GO_BACK: 'Go back'", p_back and p_back.intent == CapabilityType.GO_BACK)

p_close = fast_router.route("Close this window")
check("CLOSE_WINDOW: 'Close this window'", p_close and p_close.intent == CapabilityType.CLOSE_WINDOW)

# ==================================================================
# 5. ENGLISH TEXT ENTRY & TYPING MODE
# ==================================================================
TYPED_TEXTS.clear()
run_cmd("type Hello, my name is Ahmed")
check("TYPE_TEXT: 'type Hello, my name is Ahmed'", any("Hello, my name is Ahmed" in t for t in TYPED_TEXTS))

formatted = format_typed_text("hello world")
check("format_typed_text appends trailing space for dictation", formatted == "hello world ")

# ==================================================================
# 6. REJECTION OF NON-ENGLISH SPEECH & NOISE FILTERING
# ==================================================================
check("Noise Filter: Accepts clean English command", not is_noise_or_hallucination("Open YouTube", -0.2, 1.2))
check("Noise Filter: Accepts natural English phrase", not is_noise_or_hallucination("Please open Chrome", -0.3, 1.5))
check("Noise Filter: Rejects empty silence", is_noise_or_hallucination("   ", -0.5, 1.0))
check("Noise Filter: Rejects short filler 'uh'", is_noise_or_hallucination("uh", -0.5, 0.3))
check("Noise Filter: Rejects Urdu script speech", is_noise_or_hallucination("یوٹیوب کھولو", -0.5, 1.5))
check("Noise Filter: Rejects Chinese script speech", is_noise_or_hallucination("打开 YouTube", -0.5, 1.5))
check("Noise Filter: Rejects Arabic script speech", is_noise_or_hallucination("افتح كروم", -0.5, 1.5))
check("Noise Filter: Rejects Russian Cyrillic speech", is_noise_or_hallucination("Открой YouTube", -0.5, 1.5))

print("--------------------------------------------------")
passed_cnt = sum(results)
total_cnt = len(results)
print(f"Results: {passed_cnt}/{total_cnt} tests passed ({int(passed_cnt/total_cnt*100)}%)")

if passed_cnt == total_cnt:
    print("ALL ENGLISH-ONLY VOICE COMMAND TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES DETECTED: {total_cnt - passed_cnt} test(s) failed.")
    sys.exit(1)
