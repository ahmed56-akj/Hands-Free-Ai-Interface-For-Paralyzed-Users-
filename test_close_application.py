import os
import sys
from unittest.mock import patch, MagicMock

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.schema import CapabilityType, ActionItem
from src.context import ContextManager
from src.safety import ConfirmationManager, is_destructive_action
from src.executor.dispatcher import CapabilityDispatcher

print("==================================================")
print(" CLOSE_APPLICATION Security & Reliability Tests   ")
print("==================================================")

results = []

def check(name: str, condition: bool):
    results.append(condition)
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")

# 1. Verify confirmation is required
is_danger, label = is_destructive_action(CapabilityType.CLOSE_APPLICATION, {"name": "chrome"})
check("CLOSE_APPLICATION requires confirmation", is_danger is True and "close chrome" in label)

context = ContextManager()
confirmation = ConfirmationManager()
dispatcher = CapabilityDispatcher(context, confirmation)

# 2. Test executable name normalization and taskkill execution with mock
with patch("subprocess.run") as mock_run:
    # Scenario A: Successful termination with name "chrome"
    mock_run.return_value = MagicMock(returncode=0, stdout="SUCCESS", stderr="")
    action = ActionItem(capability=CapabilityType.CLOSE_APPLICATION, name="chrome")
    ok, msg = dispatcher._execute_direct(action)
    mock_run.assert_called_with(["taskkill", "/IM", "chrome.exe", "/T"], capture_output=True, text=True)
    check("Normalized 'chrome' to 'chrome.exe' and succeeded", ok is True and "Closed application: chrome" in msg)

    # Scenario B: Target already has ".exe" -> must NOT become "chrome.exe.exe"
    mock_run.reset_mock()
    mock_run.return_value = MagicMock(returncode=0, stdout="SUCCESS", stderr="")
    action2 = ActionItem(capability=CapabilityType.CLOSE_APPLICATION, name="chrome.exe")
    ok2, msg2 = dispatcher._execute_direct(action2)
    mock_run.assert_called_with(["taskkill", "/IM", "chrome.exe", "/T"], capture_output=True, text=True)
    check("Normalized 'chrome.exe' stays 'chrome.exe' (no double .exe)", ok2 is True)

    # Scenario C: Process not found (returncode != 0)
    mock_run.reset_mock()
    mock_run.return_value = MagicMock(returncode=128, stdout="", stderr="ERROR: The process 'nonexistent.exe' not found.")
    action3 = ActionItem(capability=CapabilityType.CLOSE_APPLICATION, name="nonexistent")
    ok3, msg3 = dispatcher._execute_direct(action3)
    check("Returns False when process is not found", ok3 is False and "Failed to close application" in msg3)

print("--------------------------------------------------")
passed = sum(results)
total = len(results)
print(f"Results: {passed}/{total} tests passed ({(passed/total)*100:.0f}%)")

if passed == total:
    print("ALL CLOSE_APPLICATION TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES: {total - passed} test(s) failed.")
    sys.exit(1)
