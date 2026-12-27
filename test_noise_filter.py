import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_project_dir = os.path.dirname(os.path.abspath(__file__))
if _project_dir not in sys.path:
    sys.path.insert(0, _project_dir)

from src.stt.noise_filter import is_noise_or_hallucination, validate_english_command

print("==================================================")
print(" Noise Filter & English Validation Unit Tests     ")
print("==================================================")

results = []

def check(name: str, condition: bool):
    results.append(condition)
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")

# 1. Non-ASCII alphabetic transcripts MUST be rejected as noise
non_ascii_transcripts = [
    "اوہ",
    "شکریہ",
    "کروم کھولو",
    "打开 Chrome",
    "افتح يوتيوب",
    "Открой YouTube",
    "Öffne YouTube",
    "café",
]
for t in non_ascii_transcripts:
    check(f"Reject non-ASCII transcript as noise: '{t}'", is_noise_or_hallucination(t, confidence=-0.2, spoken_seconds=1.5) is True)

# 2. Normal English punctuation, numbers, symbols, commands must NOT be rejected as noise
valid_ascii_commands = [
    "open chrome",
    "open YouTube",
    "open Ahmed folder",
    "create a new folder",
    "scroll down",
    "go back",
    "open VS Code",
    "search for Python tutorials",
    "close this window",
    "type Hello World 123!",
    "type price is $50.00",
    "save it as report_v2.docx",
    "open D:\\",
]
for cmd in valid_ascii_commands:
    check(f"Valid ASCII command is NOT noise: '{cmd}'", is_noise_or_hallucination(cmd, confidence=-0.2, spoken_seconds=1.5) is False)

# 3. English fillers & hallucinations MUST be rejected as noise
noise_cases = [
    ("uh", -0.5, 0.3),
    ("um", -0.5, 0.3),
    ("thank you for watching", -0.2, 1.5),
    ("please subscribe", -0.2, 1.2),
    ("...", -0.2, 1.0),
    ("[music]", -0.2, 1.0),
    ("", -0.2, 0.0),
]
for text, conf, sec in noise_cases:
    check(f"English filler/hallucination is noise: '{text}'", is_noise_or_hallucination(text, conf, sec) is True)

# 4. validate_english_command checks
ok1, _ = validate_english_command("open chrome")
check("validate_english_command accepts 'open chrome'", ok1 is True)

ok2, _ = validate_english_command("chrome kholo")
check("validate_english_command rejects Roman Urdu 'chrome kholo'", ok2 is False)

ok3, _ = validate_english_command("band karo")
check("validate_english_command rejects Roman Urdu 'band karo'", ok3 is False)

ok4, _ = validate_english_command("کروم کھولو")
check("validate_english_command rejects Urdu script", ok4 is False)

print("--------------------------------------------------")
passed = sum(results)
total = len(results)
print(f"Results: {passed}/{total} tests passed ({(passed/total)*100:.0f}%)")

if passed == total:
    print("ALL NOISE FILTER TESTS PASSED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"FAILURES: {total - passed} test(s) failed.")
    sys.exit(1)
