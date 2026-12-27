import os
import sys
from unittest.mock import patch, MagicMock

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.executor.shell_runner import run_shell_command, is_safe_command

print("==================================================")
print(" Shell Runner Security Tests                      ")
print("==================================================")

results = []

def check(name: str, condition: bool):
    results.append(condition)
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")

# 1. format C: must be refused
ok, msg = run_shell_command("format C:")
check("Refuses 'format C:'", ok is False and "Refused" in msg)

# 2. format.com C: must be refused
ok2, msg2 = run_shell_command("format.com C:")
check("Refuses 'format.com C:'", ok2 is False and "Refused" in msg2)

# 3. Chained format must be refused
ok3, msg3 = run_shell_command("echo hello; format d:")
check("Refuses 'echo hello; format d:'", ok3 is False and "Refused" in msg3)

# 4. Format-Table must NOT be blocked by dangerous shell patterns
with patch("subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(returncode=0, stdout="Table output", stderr="")
    ok4, msg4 = run_shell_command("Format-Table")
    check("Does NOT block 'Format-Table'", ok4 is True and "Refused" not in msg4)

with patch("subprocess.run") as mock_run:
    mock_run.return_value = MagicMock(returncode=0, stdout="Process output", stderr="")
    ok5, msg5 = run_shell_command("Get-Process | Format-Table")
    check("Does NOT block 'Get-Process | Format-Table'", ok5 is True and "Refused" not in msg5)

print("--------------------------------------------------")
passed = sum(results)
total = len(results)
print(f"Results: {passed}/{total} tests passed ({(passed/total)*100:.0f}%)")

if passed == total:
    print("ALL SHELL RUNNER TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES: {total - passed} test(s) failed.")
    sys.exit(1)
