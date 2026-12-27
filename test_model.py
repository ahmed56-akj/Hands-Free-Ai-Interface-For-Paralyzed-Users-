"""
SecureGaze model test: which llama.cpp (.gguf) model understands your commands best on YOUR laptop?

It sends the same prompt and the same JSON schema SecureGaze uses, with 40 sentences it has
never seen in the prompt examples (commands, normal speech, and a few other languages), and measures:
  - how often the model picks the right action
  - how long each answer takes

Run inside your SecureGaze folder (next to main.py), with the venv active:
    python test_model.py                                          (tests LLAMA_MODEL_PATH from main.py)
    python test_model.py models\\Qwen3.5-0.8B-Q4_K_M.gguf

A .gguf file that does not exist is skipped. Download more models from Hugging Face
(example: unsloth/Qwen3.5-0.8B-GGUF) into the models folder.
Results are also saved in model_test_results.csv (you can use them in your report).

Note: this tests the MODEL only. In the real program, simple commands like "copy" or
"open notepad" are already handled instantly by rules before the model is asked.
"""
import csv
import importlib.util
import os
import re
import sys
import time
import types
import subprocess

_project_dir = os.path.dirname(os.path.abspath(__file__))
_venv_python = os.path.join(_project_dir, "venv", "Scripts", "python.exe")
if os.path.isfile(_venv_python):
    _curr = os.path.normcase(os.path.abspath(sys.executable))
    _target = os.path.normcase(os.path.abspath(_venv_python))
    if _curr != _target and os.environ.get("_SECUREGAZE_VENV_REEXEC") != "1":
        _env = dict(os.environ, _SECUREGAZE_VENV_REEXEC="1")
        sys.exit(subprocess.call([_venv_python] + sys.argv, env=_env))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    from llama_cpp import Llama
except ImportError as e:
    Llama = None
    LLAMA_IMPORT_ERROR = str(e)

if Llama is None:
    print("llama-cpp-python is not installed for this Python:", LLAMA_IMPORT_ERROR)
    print(f'Fix:  "{sys.executable}" -m pip install llama-cpp-python --only-binary=:all: '
          "--extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu")
    sys.exit(1)

from src.config import LLAMA_MODEL_PATH, LLAMA_N_CTX
from src.llm.prompt import COMPACT_SYSTEM_PROMPT, LLM_ACTION_SCHEMA
from src.llm.parser import parse_llm_json

TEST_TIMEOUT = 60        # seconds per answer (long, so a slow CPU is not cut off during the test)

# (sentence, expected type, expected action; "" = no particular action needed)
# kind: cmd = a command, text = normal speech that must be typed, lang = other languages
CASES = [
    ("can you open notepad", "app", "notepad", "cmd"),
    ("launch whatsapp please", "app", "whatsapp", "cmd"),
    ("start chrome", "app", "chrome", "cmd"),
    ("open the downloads folder", "folder", "downloads", "cmd"),
    ("go to d drive", "folder", "d drive", "cmd"),
    ("open wifi settings", "settings", "wifi", "cmd"),
    ("show me the bluetooth settings", "settings", "bluetooth", "cmd"),
    ("open windows settings", "settings", "", "cmd"),
    ("create a new folder", "new_folder", "", "cmd"),
    ("make a folder named invoices", "new_folder", "invoices", "cmd"),
    ("create a file called todo.txt", "new_file", "todo.txt", "cmd"),
    ("new file style.css", "new_file", "style.css", "cmd"),
    ("copy", "shortcut", "ctrl+c", "cmd"),
    ("paste it here", "shortcut", "ctrl+v", "cmd"),
    ("undo that", "shortcut", "ctrl+z", "cmd"),
    ("select everything", "shortcut", "ctrl+a", "cmd"),
    ("save the file", "shortcut", "ctrl+s", "cmd"),
    ("close this window", "shortcut", "alt+f4", "cmd"),
    ("switch to the other window", "shortcut", "alt+tab", "cmd"),
    ("turn the volume up", "key", "volumeup", "cmd"),
    ("lower the volume", "key", "volumedown", "cmd"),
    ("mute the sound", "key", "volumemute", "cmd"),
    ("scroll down a bit", "scroll", "down", "cmd"),
    ("scroll up", "scroll", "up", "cmd"),
    ("double click", "mouse", "double_click", "cmd"),
    ("right click here", "mouse", "right_click", "cmd"),
    ("hello my name is ahmed", "type", "", "text"),
    ("I will meet you tomorrow", "type", "", "text"),
    ("thank you very much", "type", "", "text"),
    ("this is only a test", "type", "", "text"),
    ("I want to open the door", "type", "", "text"),
    ("the report is ready", "type", "", "text"),
    ("please open the notepad for me", "app", "notepad", "cmd"),
    ("请打开计算器", "app", "calculator", "lang"),
    ("记事本打开", "app", "notepad", "lang"),
    ("نوٹ پیڈ کھولو", "app", "notepad", "lang"),
    ("واٹس ایپ کھولیں", "app", "whatsapp", "lang"),
    ("メモ帳を開いて", "app", "notepad", "lang"),
    ("向上滚动", "scroll", "up", "lang"),
    ("میرا نام احمد ہے", "type", "", "lang"),
]


def _letters(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def judge(exp_type, exp_action, d):
    """True if the model's answer d would do the right thing."""
    if not isinstance(d, dict) or d.get("type") != exp_type:
        return False
    act = str(d.get("action", "")).lower().strip()
    eng = str(d.get("english", "")).lower().strip()
    if exp_type in ("type", "none"):
        return True
    if exp_type in ("app", "folder"):
        return exp_action in act or exp_action in eng
    if exp_type == "settings":
        if exp_action == "":
            return _letters(act) in ("", "settings", "windowssettings", "windows", "main", "home")
        return exp_action in _letters(act)
    if exp_type == "new_folder":
        if exp_action == "":
            return act in ("", "new folder", "newfolder")
        return exp_action in act
    if exp_type == "new_file":
        return exp_action in act.replace(" ", "")
    if exp_type in ("shortcut", "key"):
        return act.replace(" ", "") == exp_action
    if exp_type == "scroll":
        return exp_action in act
    if exp_type == "mouse":
        return re.sub(r"[\s-]+", "_", act) == exp_action
    return False


ALLOWED_TYPES = [
    "app", "folder", "settings", "shortcut", "scroll", "mouse", "new_folder", "new_file",
    "type", "none", "url", "open_application", "create_folder", "create_file", "search", "hotkey"
]

_FIRST_ERROR = []
CURRENT_LLM = None


def ask(sentence):
    """One answer from the model that is currently loaded. Returns (dict or None, seconds)."""
    t0 = time.time()
    try:
        import json
        res = CURRENT_LLM.create_chat_completion(
            messages=[
                {"role": "system", "content": COMPACT_SYSTEM_PROMPT},
                {"role": "user", "content": sentence},
            ],
            response_format={
                "type": "json_object",
                "schema": LLM_ACTION_SCHEMA,
            },
            max_tokens=64,
            temperature=0.0,
        )
        content = res["choices"][0]["message"]["content"]
        raw = json.loads(content)
        intent = str(raw.get("intent", "")).lower()
        actions = raw.get("actions", [])
        act_str = ""
        if actions:
            act_str = str(actions[0].get("target") or actions[0].get("text") or actions[0].get("query") or "")
        
        type_str = "app" if "app" in intent else ("folder" if "folder" in intent else ("settings" if "setting" in intent else ("type" if "type" in intent else intent)))
        d = {"type": type_str, "action": act_str}
    except Exception as e:
        if not _FIRST_ERROR:
            _FIRST_ERROR.append(e)
            print(f"  (first error: {str(e)[:150]})")
        d = None
    return d, time.time() - t0


def load_model(path):
    """Loads the .gguf file at `path` into llama.cpp. Returns True on success."""
    global CURRENT_LLM
    CURRENT_LLM = None
    try:
        CURRENT_LLM = Llama(model_path=path, n_ctx=LLAMA_N_CTX, verbose=False)
        return True
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return False


def main():
    paths = sys.argv[1:] or [LLAMA_MODEL_PATH]
    summary, rows = [], []
    for path in paths:
        name = os.path.basename(path)
        if not os.path.isfile(path):
            print(f"\n[SKIPPED] {path} does not exist. Put the .gguf file there or fix the path.")
            continue
        print(f"\n=== {name} ===  (loading the model, please wait)")
        if not load_model(path):
            print("[SKIPPED] the model could not be loaded (see message above).")
            continue
        ask("hello")                                # warm-up, not counted
        stats = {"cmd": [0, 0], "text": [0, 0], "lang": [0, 0]}
        times, bad_json, fails = [], 0, []
        for sentence, exp_type, exp_action, kind in CASES:
            d, secs = ask(sentence)
            ok = judge(exp_type, exp_action, d)
            if d is None or d.get("type") not in ALLOWED_TYPES:
                bad_json += 1
            stats[kind][0] += int(ok)
            stats[kind][1] += 1
            times.append(secs)
            rows.append([name, sentence, exp_type, exp_action,
                         (d or {}).get("type", "INVALID"), (d or {}).get("action", ""), int(ok), round(secs, 2)])
            if not ok:
                fails.append((sentence, exp_type, exp_action, d))
        total_ok = sum(v[0] for v in stats.values())
        total = sum(v[1] for v in stats.values())
        pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
        summary.append((name[:24], pct(total_ok, total), pct(*stats["cmd"]), pct(*stats["text"]), pct(*stats["lang"]),
                        f"{sum(times) / len(times):.1f}s", f"{max(times):.1f}s", bad_json))
        print(f"  correct overall: {total_ok}/{total}   commands: {stats['cmd'][0]}/{stats['cmd'][1]}   "
              f"normal speech typed: {stats['text'][0]}/{stats['text'][1]}   other languages: {stats['lang'][0]}/{stats['lang'][1]}")
        print(f"  average answer time: {sum(times) / len(times):.1f}s   slowest: {max(times):.1f}s   unusable answers: {bad_json}")
        if fails:
            print("  wrong answers:")
            for sentence, exp_type, exp_action, d in fails[:15]:
                print(f"    {sentence!r}: wanted {exp_type} {exp_action!r}, model said {d}")

    if summary:
        print("\n" + "=" * 82)
        print(f"{'model':26}{'overall':>9}{'commands':>10}{'speech':>8}{'languages':>11}{'avg time':>10}{'slowest':>9}{'bad':>5}")
        for row in summary:
            print(f"{row[0]:26}{row[1]:>9}{row[2]:>10}{row[3]:>8}{row[4]:>11}{row[5]:>10}{row[6]:>9}{row[7]:>5}")
        print("=" * 82)
        print("How to choose: pick the SMALLEST model that is accurate enough for you.")
        print("A bigger model is smarter but slower, and it shares the CPU with the camera and speech.")
        print("To switch: in main.py change  LLAMA_MODEL_PATH = \"...\"  (and LLAMA_HF_FILE) to that model.")
        with open("model_test_results.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["model", "sentence", "expected_type", "expected_action", "model_type", "model_action", "correct", "seconds"])
            w.writerows(rows)
        print("Saved: model_test_results.csv")


if __name__ == "__main__":
    main()