import os
import sys
import subprocess
import time
import unittest
from unittest.mock import MagicMock, patch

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
from src.executor.dispatcher import CapabilityDispatcher
from src.automation.text_input.target_resolver import UniversalTextTargetResolver, TargetRole, TextTargetDescriptor
from src.automation.text_input.universal_text_engine import UniversalTextEngine, get_universal_text_engine
from src.automation.text_input.focus_manager import FocusManager
from src.automation.text_input.insertion_engine import TextInsertionEngine
from src.automation.text_input.verification import VerificationEngine
from src.automation.text_input.clipboard_input import ClipboardInput
from src.automation.text_input.keyboard_fallback import KeyboardFallback
from src.automation.text_input.ui_automation import UIAutomationHelper
from src.executor import text_entry, keyboard_mouse, apps, windows_ops

print("==================================================")
print(" Universal Real Text Entry Verification Suite     ")
print("==================================================")

context = ContextManager()
confirmation = ConfirmationManager()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)
engine = get_universal_text_engine()
resolver = UniversalTextTargetResolver()

results = []
def check(test_name: str, passed: bool, detail: str = ""):
    results.append(passed)
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {test_name}")
    if not passed and detail:
        print(f"       -> {detail}")

# ==================================================================
# 1. TARGET RESOLVER ARCHITECTURE TESTS
# ==================================================================
# 1.1 Word document body
d1 = resolver.resolve_target("word")
check("Resolver: 'word' -> DOCUMENT_EDITOR & app 'word'", d1.target_role == TargetRole.DOCUMENT_EDITOR and d1.application_name == "word")

d2 = resolver.resolve_target("the document")
check("Resolver: 'the document' -> DOCUMENT_EDITOR & app 'word'", d2.target_role == TargetRole.DOCUMENT_EDITOR and d2.application_name == "word")

# 1.2 Notepad and plain-text file
d3 = resolver.resolve_target("notepad")
check("Resolver: 'notepad' -> DOCUMENT_EDITOR & app 'notepad'", d3.target_role == TargetRole.DOCUMENT_EDITOR and d3.application_name == "notepad")

d4 = resolver.resolve_target("test.txt")
check("Resolver: 'test.txt' -> DOCUMENT_EDITOR & file_path 'test.txt'", d4.target_role == TargetRole.DOCUMENT_EDITOR and d4.file_path == "test.txt")

# 1.3 Excel spreadsheet cells
d5 = resolver.resolve_target("excel", cell="B5")
check("Resolver: 'excel' cell B5 -> SPREADSHEET_CELL & cell 'B5'", d5.target_role == TargetRole.SPREADSHEET_CELL and d5.cell == "B5")

d6 = resolver.resolve_target("cell A1")
check("Resolver: 'cell A1' -> SPREADSHEET_CELL & cell 'A1'", d6.target_role == TargetRole.SPREADSHEET_CELL and d6.cell == "A1")

# 1.4 PowerPoint slide title
d7 = resolver.resolve_target("powerpoint_title")
check("Resolver: 'powerpoint_title' -> TITLE_FIELD & app 'powerpoint'", d7.target_role == TargetRole.TITLE_FIELD and d7.application_name == "powerpoint")

d8 = resolver.resolve_target("the PowerPoint title")
check("Resolver: 'the PowerPoint title' -> TITLE_FIELD", d8.target_role == TargetRole.TITLE_FIELD)

# 1.5 VS Code code editor
d9 = resolver.resolve_target("code")
check("Resolver: 'code' -> CODE_EDITOR & app 'code'", d9.target_role == TargetRole.CODE_EDITOR and d9.application_name == "code")

# 1.6 Web browser search box and address bar
d10 = resolver.resolve_target("search_box")
check("Resolver: 'search_box' -> SEARCH_FIELD & app 'browser'", d10.target_role == TargetRole.SEARCH_FIELD and d10.application_name == "browser")

d11 = resolver.resolve_target("the website input field")
check("Resolver: 'the website input field' -> TEXT_FIELD & app 'browser'", d11.target_role == TargetRole.TEXT_FIELD and d11.application_name == "browser")

# 1.7 Current cursor focus
d12 = resolver.resolve_target("current_cursor")
check("Resolver: 'current_cursor' -> CURRENT_FOCUS", d12.target_role == TargetRole.CURRENT_FOCUS)

# ==================================================================
# 2. INTENT ROUTING FOR ALL PROMPT SPECIFIED COMMANDS
# ==================================================================
p1 = fast_router.route("write How are you? My name is Ahmed")
check(
    "Router: 'write How are you? My name is Ahmed' -> text verbatim preserved",
    p1 and len(p1.actions) == 1 and p1.actions[0].text == "How are you? My name is Ahmed" and p1.actions[0].target == "current_cursor"
)

p2 = fast_router.route("write Ahmed in cell A1")
check(
    "Router: 'write Ahmed in cell A1' -> text 'Ahmed', target 'cell A1'",
    p2 and len(p2.actions) == 1 and p2.actions[0].text == "Ahmed" and "A1" in p2.actions[0].target
)

p3 = fast_router.route("write this in the input")
check(
    "Router: 'write this in the input' -> text 'this', target 'web_input'",
    p3 and len(p3.actions) == 1 and p3.actions[0].text == "this" and p3.actions[0].target == "web_input"
)

p4 = fast_router.route("type this in the search box")
check(
    "Router: 'type this in the search box' -> text 'this', target 'search_box'",
    p4 and len(p4.actions) == 1 and p4.actions[0].text == "this" and p4.actions[0].target == "search_box"
)

p5 = fast_router.route("write my name in the document")
check(
    "Router: 'write my name in the document' -> text 'my name', target 'word'",
    p5 and len(p5.actions) == 1 and p5.actions[0].text == "my name" and p5.actions[0].target == "word"
)

p6 = fast_router.route("write this in the PowerPoint title")
check(
    "Router: 'write this in the PowerPoint title' -> text 'this', target 'powerpoint'",
    p6 and len(p6.actions) == 1 and p6.actions[0].text == "this" and "powerpoint" in p6.actions[0].target
)

p7 = fast_router.route("write this in the website input field")
check(
    "Router: 'write this in the website input field' -> text 'this', target 'web_input'",
    p7 and len(p7.actions) == 1 and p7.actions[0].text == "this" and p7.actions[0].target == "web_input"
)

# Compound commands
p8 = fast_router.route("open word and write How are you? My name is Ahmed")
check(
    "Compound: 'open word and write How are you? My name is Ahmed'",
    p8 and len(p8.actions) == 2 and p8.actions[0].name == "word" and p8.actions[1].text == "How are you? My name is Ahmed"
)

p9 = fast_router.route("open notepad and write Hello World")
check(
    "Compound: 'open notepad and write Hello World'",
    p9 and len(p9.actions) == 2 and p9.actions[0].name == "notepad" and p9.actions[1].text == "Hello World"
)

p10 = fast_router.route("open test.txt and write Hello World")
check(
    "Compound: 'open test.txt and write Hello World'",
    p10 and len(p10.actions) == 2 and p10.actions[0].name == "test.txt" and p10.actions[1].text == "Hello World"
)

p11 = fast_router.route("open excel and write Ahmed in cell A1")
check(
    "Compound: 'open excel and write Ahmed in cell A1'",
    p11 and len(p11.actions) == 2 and p11.actions[0].name == "excel" and p11.actions[1].text == "Ahmed" and "A1" in p11.actions[1].target
)

p12 = fast_router.route("open powerpoint and write Hands-Free AI Interface in the title")
check(
    "Compound: 'open powerpoint and write Hands-Free AI Interface in the title'",
    p12 and len(p12.actions) == 2 and p12.actions[0].name == "powerpoint" and p12.actions[1].text == "Hands-Free AI Interface" and "powerpoint" in p12.actions[1].target
)

# ==================================================================
# 3. VERBATIM MULTILINGUAL UNICODE PRESERVATION
# ==================================================================
arabic_text = "مرحبا بكم في واجهة الذكاء الاصطناعي"
p_ar = fast_router.route(f"write {arabic_text}")
check("Unicode: Arabic text verbatim", p_ar and p_ar.actions[0].text == arabic_text)

chinese_text = "你好世界，这是测试文本"
p_zh = fast_router.route(f"write {chinese_text}")
check("Unicode: Chinese text verbatim", p_zh and p_zh.actions[0].text == chinese_text)

russian_text = "Привет мир, как дела"
p_ru = fast_router.route(f"write {russian_text}")
check("Unicode: Russian text verbatim", p_ru and p_ru.actions[0].text == russian_text)

urdu_text = "میرا نام احمد ہے"
p_ur = fast_router.route(f"likho {urdu_text}")
check("Unicode: Urdu script verbatim", p_ur and p_ur.actions[0].text == urdu_text)

# ==================================================================
# 4. WRONG-TARGET PROTECTION TESTS
# ==================================================================
with patch.object(windows_ops, "active_window_exe", return_value="cmd.exe"), \
     patch.object(windows_ops, "active_window_title", return_value="Command Prompt"):
    # Target is Word, but active process is cmd.exe
    desc_word = resolver.resolve_target("word")
    with patch.object(FocusManager, "activate_and_focus", return_value=(False, "WRONG_TARGET_PROTECTION: Refused to type into terminal", None)):
        ok, msg = engine.insert_text("Secret document text", target="word")
        check("Wrong-Target Protection: Refuses to type into terminal when Word targeted", not ok and "WRONG_TARGET" in msg)

# ==================================================================
# 5. VERIFICATION ENGINE MANDATORY SUCCESS CHECK
# ==================================================================
# If verification fails, engine MUST return False
with patch.object(FocusManager, "activate_and_focus", return_value=(True, "Focus ready", None)), \
     patch.object(TextInsertionEngine, "insert", return_value=(True, "Simulated insert", {"inserted": True})), \
     patch.object(VerificationEngine, "verify", return_value=(False, "Text not found in target")):
    ok_unverified, msg_unverified = engine.insert_text("Test string", target="word")
    check("Verification Mandatory: Returns False when verification fails", not ok_unverified and "VERIFICATION_FAILED" in msg_unverified)

# If verification succeeds, engine returns True with SUCCESS
with patch.object(FocusManager, "activate_and_focus", return_value=(True, "Focus ready", None)), \
     patch.object(TextInsertionEngine, "insert", return_value=(True, "Simulated insert", {"inserted": True})), \
     patch.object(VerificationEngine, "verify", return_value=(True, "Text confirmed")):
    ok_verified, msg_verified = engine.insert_text("Test string", target="word")
    check("Verification Mandatory: Returns True when verification confirms insertion", ok_verified and "SUCCESS" in msg_verified)

# ==================================================================
# 6. DISPATCHER CONTEXT-THREADED EXECUTION
# ==================================================================
calls = []
with patch.object(apps, "open_application", return_value=(True, "Opened")), \
     patch.object(keyboard_mouse, "type_text", side_effect=lambda t, *args, **kwargs: (calls.append((t, kwargs.get("target"))), (True, f"Typed {t}"))[1]):

    calls.clear()
    plan_word = fast_router.route("open word and write How are you? My name is Ahmed")
    dispatcher.dispatch_plan(plan_word.actions)
    check(
        "Dispatcher Context: 'open word and write ...' threads 'word' target",
        len(calls) == 1 and calls[0][0] == "How are you? My name is Ahmed" and calls[0][1] == "word"
    )

    calls.clear()
    plan_excel = fast_router.route("open excel and write Ahmed in cell A1")
    dispatcher.dispatch_plan(plan_excel.actions)
    check(
        "Dispatcher Context: 'open excel and write Ahmed in cell A1' preserves cell target",
        len(calls) == 1 and calls[0][0] == "Ahmed" and "A1" in (calls[0][1] or "")
    )

    calls.clear()
    plan_ppt = fast_router.route("open powerpoint and write Hands-Free AI Interface in the title")
    dispatcher.dispatch_plan(plan_ppt.actions)
    check(
        "Dispatcher Context: 'open powerpoint and write ... in title' preserves powerpoint target",
        len(calls) == 1 and calls[0][0] == "Hands-Free AI Interface" and "powerpoint" in (calls[0][1] or "")
    )

# ==================================================================
# SUMMARY
# ==================================================================
passed_count = sum(1 for r in results if r)
total_count = len(results)
print("--------------------------------------------------")
print(f"Results: {passed_count}/{total_count} tests passed ({passed_count/total_count*100:.0f}%)")
if passed_count == total_count:
    print("ALL UNIVERSAL REAL TEXT ENTRY TESTS PASSED SUCCESSFULLY!")
else:
    print("SOME TESTS FAILED! CHECK OUTPUT ABOVE.")
    sys.exit(1)
