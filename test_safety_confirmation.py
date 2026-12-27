import os
import sys

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.safety import ConfirmationManager, is_destructive_action, DANGEROUS_SHELL_PATTERNS
from src.schema import CapabilityType
import re

print("==================================================")
print(" Safety & Confirmation Unit Tests                 ")
print("==================================================")

results = []

def check(name: str, condition: bool, detail: str = ""):
    results.append(condition)
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")
    if not condition and detail:
        print(f"       -> {detail}")

cm = ConfirmationManager()

# Helper to prime confirmation manager
executed_flag = []
def dummy_callback():
    executed_flag.append(True)
    return "SUCCESS"

def ask_dummy():
    executed_flag.clear()
    cm.ask("test destructive action", dummy_callback)

# ==================================================================
# 1. VALID YES CASES
# ==================================================================
valid_yes_inputs = ["yes", "yeah", "yep", "ok", "okay", "confirm", "sure", "do it", "yes sure", "ok yeah"]
for y in valid_yes_inputs:
    ask_dummy()
    res = cm.handle_reply(y)
    check(f"Valid YES: '{y}' confirms", res is not None and res[0] is True and len(executed_flag) == 1)

# ==================================================================
# 2. INVALID YES CASES (Extra words must NOT confirm)
# ==================================================================
invalid_yes_inputs = [
    "ok let me save first",
    "yes please do this after checking",
    "sure I think so",
    "ok wait a second",
    "yes but wait",
    "confirm this tomorrow",
    "sure thing buddy",
    "ji haan",
    "haan",
    "kar do",
    "bilkul",
]
for iy in invalid_yes_inputs:
    ask_dummy()
    res = cm.handle_reply(iy)
    # Must NOT confirm (should either be rejected as NO or ignored as unhandled)
    check(
        f"Invalid YES: '{iy}' does NOT confirm",
        res is None or res[0] is False,
        detail=f"Got res={res}, executed={executed_flag}"
    )
    check(f"Invalid YES: '{iy}' did not execute callback", len(executed_flag) == 0)

# ==================================================================
# 3. VALID NO CASES
# ==================================================================
valid_no_inputs = ["no", "nope", "cancel", "stop", "don't", "dont", "abort"]
for n in valid_no_inputs:
    ask_dummy()
    res = cm.handle_reply(n)
    check(f"Valid NO: '{n}' cancels", res is not None and res[0] is False and len(executed_flag) == 0)

# ==================================================================
# 4. EDGE CASES: PUNCTUATION & CAPITALIZATION
# ==================================================================
edge_cases = [
    ("YES!", True),
    ("Okay.", True),
    ("DON'T.", False),
    ("No!", False),
    ("CANCEL...", False),
    ("sure!", True),
    ("Don't do it", False),   # Contains 'don't' -> NO
    ("ok no", False),         # NO word takes priority -> False
    ("yes no", False),        # NO word takes priority -> False
]
for inp, exp_ok in edge_cases:
    ask_dummy()
    res = cm.handle_reply(inp)
    check(
        f"Edge Case: '{inp}' -> expected {'Confirm' if exp_ok else 'Cancel'}",
        res is not None and res[0] is exp_ok
    )

# ==================================================================
# 5. RUN_COMMAND MUST ALWAYS REQUIRE CONFIRMATION
# ==================================================================
is_danger, label = is_destructive_action(CapabilityType.RUN_COMMAND, {"command": "Get-Process"})
check("RUN_COMMAND always requires confirmation (innocuous command)", is_danger is True)

is_danger2, label2 = is_destructive_action(CapabilityType.RUN_COMMAND, {"command": "rm -rf /"})
check("RUN_COMMAND always requires confirmation (destructive command)", is_danger2 is True)

is_danger3, label3 = is_destructive_action(CapabilityType.RUN_COMMAND, {})
check("RUN_COMMAND always requires confirmation (empty command)", is_danger3 is True)

# ==================================================================
# 6. SENSITIVE APPS REQUIRE CONFIRMATION
# ==================================================================
for sens_app in ["regedit", "registry editor", "services", "services.msc", "local security policy"]:
    is_danger_app, _ = is_destructive_action(CapabilityType.OPEN_APPLICATION, {"name": sens_app})
    check(f"Sensitive app requires confirmation: '{sens_app}'", is_danger_app is True)

is_d_reg, _ = is_destructive_action(CapabilityType.OPEN_REGISTRY_EDITOR, {})
check("OPEN_REGISTRY_EDITOR requires confirmation", is_d_reg is True)

is_d_srv, _ = is_destructive_action(CapabilityType.OPEN_SERVICES, {})
check("OPEN_SERVICES requires confirmation", is_d_srv is True)

# ==================================================================
# 7. DANGEROUS SHELL PATTERNS REGEX TEST
# ==================================================================
format_pat = DANGEROUS_SHELL_PATTERNS[0]
check("Format pattern blocks 'format C:'", bool(re.search(format_pat, "format C:", re.I)))
check("Format pattern blocks 'format.com C:'", bool(re.search(format_pat, "format.com C:", re.I)))
check("Format pattern blocks 'cmd /c format D:'", bool(re.search(format_pat, "echo test; format D:", re.I)))
check("Format pattern does NOT block 'Format-Table'", not bool(re.search(format_pat, "Format-Table", re.I)))
check("Format pattern does NOT block 'Get-Process | Format-Table'", not bool(re.search(format_pat, "Get-Process | Format-Table", re.I)))

print("--------------------------------------------------")
passed = sum(results)
total = len(results)
print(f"Results: {passed}/{total} tests passed ({(passed/total)*100:.0f}%)")

if passed == total:
    print("ALL SAFETY & CONFIRMATION TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES: {total - passed} test(s) failed.")
    sys.exit(1)
