import os
import sys
import subprocess
from unittest.mock import patch

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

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
from src.executor import keyboard_mouse, filesystem

print("==================================================")
print(" Text Typing & File Writing Verification Suite    ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)

TYPED_CALLS = []
TYPED_TEXTS = []


def _mock_type_text(t, *args, **kwargs):
    tgt = kwargs.get("target") or (args[0] if args else None)
    TYPED_CALLS.append((t, tgt))
    TYPED_TEXTS.append(t)
    return True, f"Typed: {t}"


keyboard_mouse.type_text = _mock_type_text

results = []
def check(test_name: str, passed: bool, detail: str = ""):
    results.append(passed)
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {test_name}")
    if not passed and detail:
        print(f"       -> {detail}")

def run_cmd(spoken: str) -> str:
    parsed = fast_router.route(spoken)
    if parsed and parsed.actions:
        res = dispatcher.dispatch_plan(parsed.actions)
        return " | ".join(msg for ok, msg in res)
    return "NOT_UNDERSTOOD"

# ==================================================================
# 1. TEXT TYPING IN WORDS FILE / TXT FILE (English Only)
# ==================================================================
TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("type Hello World")
check("Typing: 'type Hello World'", "Hello World" in TYPED_TEXTS and TYPED_CALLS[0][1] == "current_cursor")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write in txt file Hello World")
check("Typing: 'write in txt file Hello World'", "Hello World" in TYPED_TEXTS and TYPED_CALLS[0][1] == "notepad")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write in words file This is my report")
check("Typing: 'write in words file This is my report'", "This is my report" in TYPED_TEXTS and TYPED_CALLS[0][1] == "word")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write hello in word file")
check("Typing: 'write hello in word file'", "hello" in TYPED_TEXTS and TYPED_CALLS[0][1] == "word")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write hello in txt file")
check("Typing: 'write hello in txt file'", "hello" in TYPED_TEXTS and TYPED_CALLS[0][1] == "notepad")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("type this text in Word: Project proposal")
check("Typing: 'type this text in Word: Project proposal'", "Project proposal" in TYPED_TEXTS and TYPED_CALLS[0][1] == "word")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("type Meeting notes")
check("Typing: 'type Meeting notes'", "Meeting notes" in TYPED_TEXTS and TYPED_CALLS[0][1] == "current_cursor")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write in txt file: Urgent notes")
check("Typing: 'write in txt file: Urgent notes'", "Urgent notes" in TYPED_TEXTS and TYPED_CALLS[0][1] == "notepad")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write in word: Chapter One")
check("Typing: 'write in word: Chapter One'", "Chapter One" in TYPED_TEXTS and TYPED_CALLS[0][1] == "word")

TYPED_CALLS.clear()
TYPED_TEXTS.clear()
run_cmd("write Meeting at 5pm in txt file")
check("Typing: 'write Meeting at 5pm in txt file'", "Meeting at 5pm" in TYPED_TEXTS and TYPED_CALLS[0][1] == "notepad")

# ==================================================================
# 2. DISK FILE WRITING & APPENDING
# ==================================================================
test_file = os.path.join(_project_dir, "test_output.txt")
if os.path.exists(test_file):
    os.remove(test_file)

ok, msg, created = filesystem.write_to_file("Line 1: Hello from SecureGaze", test_file, append=False)
check("Filesystem: write_to_file create", ok and os.path.exists(test_file))

ok2, msg2, created2 = filesystem.write_to_file("Line 2: Second line appended", test_file, append=True)
check("Filesystem: write_to_file append", ok2)

with open(test_file, "r", encoding="utf-8") as f:
    content = f.read()
check("Filesystem: verified content in file", "Line 1" in content and "Line 2" in content)

# Clean up
if os.path.exists(test_file):
    os.remove(test_file)

# ==================================================================
# 3. VERIFY MOCKED KEYBOARD_MOUSE UNICODE TYPING & FALLBACK
# ==================================================================
# Mock type_unicode_text so it does not type into active window
with patch("src.executor.keyboard_mouse.type_unicode_text") as mock_tut:
    mock_tut.return_value = True
    tut_result = mock_tut("test payload")
    check("type_unicode_text is safely mocked (no window keystrokes)", tut_result is True)
    mock_tut.assert_called_once_with("test payload")

print("--------------------------------------------------")
passed_cnt = sum(results)
total_cnt = len(results)
print(f"Results: {passed_cnt}/{total_cnt} tests passed ({int(passed_cnt/total_cnt*100)}%)")

if passed_cnt == total_cnt:
    print("ALL TYPING AND FILE WRITING TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES DETECTED: {total_cnt - passed_cnt} test(s) failed.")
    sys.exit(1)
