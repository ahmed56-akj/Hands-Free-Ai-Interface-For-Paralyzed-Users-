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
from src.executor import text_entry, keyboard_mouse

print("==================================================")
print(" Universal Voice Text Entry Verification Suite    ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)

results = []
def check(test_name: str, passed: bool, detail: str = ""):
    results.append(passed)
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {test_name}")
    if not passed and detail:
        print(f"       -> {detail}")

# ==================================================================
# 1. TARGET RESOLUTION TESTS (TargetType enum & mappings)
# ==================================================================
is_exp, tgt, name = text_entry.resolve_input_target("word")
check("Target Resolution: 'word' -> WORD_DOCUMENT", is_exp and tgt == text_entry.TargetType.WORD_DOCUMENT)

is_exp, tgt, name = text_entry.resolve_input_target("words file")
check("Target Resolution: 'words file' -> WORD_DOCUMENT", is_exp and tgt == text_entry.TargetType.WORD_DOCUMENT)

is_exp, tgt, name = text_entry.resolve_input_target("word file")
check("Target Resolution: 'word file' -> WORD_DOCUMENT", is_exp and tgt == text_entry.TargetType.WORD_DOCUMENT)

is_exp, tgt, name = text_entry.resolve_input_target("wps writer")
check("Target Resolution: 'wps writer' -> WORD_DOCUMENT", is_exp and tgt == text_entry.TargetType.WORD_DOCUMENT)

is_exp, tgt, name = text_entry.resolve_input_target("notepad")
check("Target Resolution: 'notepad' -> NOTEPAD", is_exp and tgt == text_entry.TargetType.NOTEPAD)

is_exp, tgt, name = text_entry.resolve_input_target("txt file")
check("Target Resolution: 'txt file' -> NOTEPAD", is_exp and tgt == text_entry.TargetType.NOTEPAD)

is_exp, tgt, name = text_entry.resolve_input_target("excel")
check("Target Resolution: 'excel' -> EXCEL_CELL", is_exp and tgt == text_entry.TargetType.EXCEL_CELL)

is_exp, tgt, name = text_entry.resolve_input_target("powerpoint")
check("Target Resolution: 'powerpoint' -> POWERPOINT_TITLE", is_exp and tgt == text_entry.TargetType.POWERPOINT_TITLE)

is_exp, tgt, name = text_entry.resolve_input_target("search box")
check("Target Resolution: 'search box' -> BROWSER_SEARCH", is_exp and tgt == text_entry.TargetType.BROWSER_SEARCH)

is_exp, tgt, name = text_entry.resolve_input_target("address bar")
check("Target Resolution: 'address bar' -> ADDRESS_BAR", is_exp and tgt == text_entry.TargetType.ADDRESS_BAR)

is_exp, tgt, name = text_entry.resolve_input_target(None)
check("Target Resolution: None -> CURRENT_CURSOR", not is_exp and tgt == text_entry.TargetType.CURRENT_CURSOR)

# ==================================================================
# 2. FAST ROUTER EXPLICIT TARGET EXTRACTION
# ==================================================================
p = fast_router.route("write in words file How are you? My name is Ahmed")
check(
    "Router: 'write in words file How are you? My name is Ahmed'",
    p and len(p.actions) == 1 and p.actions[0].text == "How are you? My name is Ahmed" and p.actions[0].target == "word"
)

p = fast_router.route("write in txt file Hello World")
check(
    "Router: 'write in txt file Hello World'",
    p and len(p.actions) == 1 and p.actions[0].text == "Hello World" and p.actions[0].target == "notepad"
)

p = fast_router.route("type this text in Word: Project proposal")
check(
    "Router: 'type this text in Word: Project proposal'",
    p and len(p.actions) == 1 and p.actions[0].text == "Project proposal" and p.actions[0].target == "word"
)

p = fast_router.route("write this in Word: How are you?")
check(
    "Router: 'write this in Word: How are you?'",
    p and len(p.actions) == 1 and p.actions[0].text == "How are you?" and p.actions[0].target == "word"
)

p = fast_router.route("write hello in word file")
check(
    "Router: 'write hello in word file'",
    p and len(p.actions) == 1 and p.actions[0].text == "hello" and p.actions[0].target == "word"
)

p = fast_router.route("write hello in txt file")
check(
    "Router: 'write hello in txt file'",
    p and len(p.actions) == 1 and p.actions[0].text == "hello" and p.actions[0].target == "notepad"
)

p = fast_router.route("write in words file how are you")
check(
    "Router: 'write in words file how are you'",
    p and len(p.actions) == 1 and p.actions[0].text == "how are you" and p.actions[0].target == "word"
)

p = fast_router.route("write in word Chapter One")
check(
    "Router: 'write in word Chapter One'",
    p and len(p.actions) == 1 and p.actions[0].text == "Chapter One" and p.actions[0].target == "word"
)

p = fast_router.route("write in txt file Meeting notes")
check(
    "Router: 'write in txt file Meeting notes'",
    p and len(p.actions) == 1 and p.actions[0].text == "Meeting notes" and p.actions[0].target == "notepad"
)

p = fast_router.route("write in file Urgent notes")
check(
    "Router: 'write in file Urgent notes'",
    p and len(p.actions) == 1 and p.actions[0].text == "Urgent notes" and p.actions[0].target == "notepad"
)

p = fast_router.route("type in search box: python machine learning")
check(
    "Router: 'type in search box: python machine learning'",
    p and len(p.actions) == 1 and p.actions[0].text == "python machine learning" and p.actions[0].target == "search_box"
)

p = fast_router.route("write in PowerPoint title: Deep Learning")
check(
    "Router: 'write in PowerPoint title: Deep Learning'",
    p and len(p.actions) == 1 and p.actions[0].text == "Deep Learning" and p.actions[0].target == "powerpoint"
)

# ==================================================================
# 3. CURRENT CURSOR VOICE WRITING (Mode 1)
# ==================================================================
p = fast_router.route("type Hello World")
check(
    "Router: 'type Hello World' (Current Cursor)",
    p and len(p.actions) == 1 and p.actions[0].text == "Hello World" and p.actions[0].target == "current_cursor"
)

p = fast_router.route("Write How are you? My name is Ahmed")
check(
    "Router: 'Write How are you? My name is Ahmed' (Current Cursor)",
    p and len(p.actions) == 1 and p.actions[0].text == "How are you? My name is Ahmed" and p.actions[0].target == "current_cursor"
)

p = fast_router.route("type Hello SecureGaze")
check(
    "Router: 'type Hello SecureGaze' (Current Cursor)",
    p and len(p.actions) == 1 and p.actions[0].text == "Hello SecureGaze" and p.actions[0].target == "current_cursor"
)

p = fast_router.route("write Meeting at 5pm")
check(
    "Router: 'write Meeting at 5pm' (Current Cursor)",
    p and len(p.actions) == 1 and p.actions[0].text == "Meeting at 5pm" and p.actions[0].target == "current_cursor"
)

# ==================================================================
# 4. ENGLISH TEXT ENTRY & SYMBOL PRESERVATION (Zero Corruption)
# ==================================================================
p = fast_router.route("write Hello World! How are you?")
check(
    "Router: English punctuation 'write Hello World! How are you?'",
    p and len(p.actions) == 1 and p.actions[0].text == "Hello World! How are you?"
)

p = fast_router.route("type User ID #4092: status is 100% (verified)")
check(
    "Router: Symbols & numbers 'type User ID #4092: status is 100% (verified)'",
    p and len(p.actions) == 1 and p.actions[0].text == "User ID #4092: status is 100% (verified)"
)

p = fast_router.route("write email test: user@example.com")
check(
    "Router: Email address 'write email test: user@example.com'",
    p and len(p.actions) == 1 and p.actions[0].text == "email test: user@example.com"
)

p = fast_router.route("type Section 1.2: 10 + 20 = 30")
check(
    "Router: Math expression 'type Section 1.2: 10 + 20 = 30'",
    p and len(p.actions) == 1 and p.actions[0].text == "Section 1.2: 10 + 20 = 30"
)

# ==================================================================
# 5. COMPOUND APPLICATION OPENING & TEXT INSERTION
# ==================================================================
p = fast_router.route("open word and write How are you? My name is Ahmed")
check(
    "Compound Split: 'open word and write How are you? My name is Ahmed'",
    p and len(p.actions) == 2 and p.actions[0].capability == CapabilityType.OPEN_APPLICATION and p.actions[1].capability == CapabilityType.TYPE_TEXT
)

p = fast_router.route("open notepad and write hello world")
check(
    "Compound Split: 'open notepad and write hello world'",
    p and len(p.actions) == 2 and p.actions[0].capability == CapabilityType.OPEN_APPLICATION and p.actions[1].capability == CapabilityType.TYPE_TEXT
)

p = fast_router.route("open word and write Project Complete")
check(
    "Compound Split: 'open word and write Project Complete'",
    p and len(p.actions) == 2 and p.actions[0].capability == CapabilityType.OPEN_APPLICATION and p.actions[1].capability == CapabilityType.TYPE_TEXT
)

# ==================================================================
# 6. DISPATCHER CONTEXT THREADING VERIFICATION
# ==================================================================
DISPATCHED_CALLS = []
original_type_text = keyboard_mouse.type_text
keyboard_mouse.type_text = lambda t, *args, **kwargs: (
    DISPATCHED_CALLS.append((t, kwargs.get("target") or (args[0] if args else None))),
    (True, f"Typed: {t}")
)[1]

# Mock apps.open_application to succeed
from src.executor import apps
original_open_app = apps.open_application
apps.open_application = lambda app: (True, f"Opened {app}")

try:
    DISPATCHED_CALLS.clear()
    plan = fast_router.route("open word and write How are you? My name is Ahmed")
    dispatcher.dispatch_plan(plan.actions)
    check(
        "Dispatcher: Context threads opened app 'word' into TYPE_TEXT target",
        len(DISPATCHED_CALLS) == 1 and DISPATCHED_CALLS[0][0] == "How are you? My name is Ahmed" and DISPATCHED_CALLS[0][1] == "word"
    )

    DISPATCHED_CALLS.clear()
    plan2 = fast_router.route("open notepad and write Hello from SecureGaze")
    dispatcher.dispatch_plan(plan2.actions)
    check(
        "Dispatcher: Context threads opened app 'notepad' into TYPE_TEXT target",
        len(DISPATCHED_CALLS) == 1 and DISPATCHED_CALLS[0][0] == "Hello from SecureGaze" and DISPATCHED_CALLS[0][1] == "notepad"
    )
finally:
    keyboard_mouse.type_text = original_type_text
    apps.open_application = original_open_app

# ==================================================================
# SUMMARY
# ==================================================================
passed_count = sum(1 for r in results if r)
total_count = len(results)
print("--------------------------------------------------")
print(f"Results: {passed_count}/{total_count} tests passed ({(passed_count/total_count)*100:.0f}%)")
if passed_count == total_count:
    print("ALL UNIVERSAL VOICE TEXT ENTRY TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES DETECTED: {total_count - passed_count} test(s) failed.")
    sys.exit(1)
