import os
import re
import sys
import socket
import importlib.util
import subprocess

# Auto-re-execute in the project virtual environment if available and not already in use
_project_dir = os.path.dirname(os.path.abspath(__file__))
_venv_python = os.path.join(_project_dir, "venv", "Scripts", "python.exe")
if os.path.isfile(_venv_python):
    _curr = os.path.normcase(os.path.abspath(sys.executable))
    _target = os.path.normcase(os.path.abspath(_venv_python))
    if _curr != _target and os.environ.get("_SECUREGAZE_VENV_REEXEC") != "1":
        _env = dict(os.environ, _SECUREGAZE_VENV_REEXEC="1")
        sys.exit(subprocess.call([_venv_python] + sys.argv, env=_env))

os.chdir(_project_dir)
problems = 0


def check(label, ok, fix=""):
    global problems
    if ok:
        print(f"[ OK ] {label}")
    else:
        problems += 1
        print(f"[FAIL] {label}")
        if fix:
            print(f"       -> {fix}")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return None


print("Folder being checked:", os.getcwd())
print("Python in use:", sys.executable, f"(version {sys.version.split()[0]})")
print("-" * 60)

# ------------------------------------------------------------------ files
main_py = read("main.py")
html = read(os.path.join("web", "index.html"))
js = read(os.path.join("web", "index.js"))
check("main.py found", main_py is not None, "Run this script inside the folder that contains main.py")
check("web/index.html found", html is not None, "index.html must be inside the 'web' folder")
check("web/index.js found", js is not None, "index.js must be inside the 'web' folder")

# ------------------------------------------------------------------ versions
if html is not None:
    remote = re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
    check("index.html has no online links", not remote,
          "These still load from the internet: " + ", ".join(remote) + "  -> replace web/index.html with the latest index.html")
    tags = re.findall(r'<script[^>]*src="([^"]+)"', html)
    n_js = sum(1 for t in tags if t.split("?")[0] == "index.js")
    check("index.html loads index.js exactly once", n_js == 1,
          f"index.js is included {n_js} times. Replace web/index.html with the latest index.html")
    local_scripts = [s for s in dict.fromkeys(tags) if not s.startswith(("http", "/eel.js"))]
    for s in local_scripts:
        check(f"index.html script exists: web/{s}", os.path.exists(os.path.join("web", s)),
              f"web/{s} is missing. The page asks for it and gets 404 (Not Found)")
if js is not None:
    check("index.js has the cursor + blink code (control_system)", "control_system" in js and "FaceMesh" in js,
          "This is an old/short index.js. Replace web/index.js with the latest one")
    check("index.js loads MediaPipe from the local folder", "mediapipe/${file}" in js and "jsdelivr" not in js,
          "Replace web/index.js with the latest one")
    check("index.js talks to main.py (update_log_js + toggle_system)",
          "update_log_js" in js and "toggle_system" in js, "Replace web/index.js with the latest one")
if main_py is not None:
    check("main.py is the latest modular architecture",
          "def toggle_system" in main_py and "def control_system" in main_py
          and "CapabilityDispatcher" in main_py and "FastIntentRouter" in main_py,
          "main.py should use the modular architecture with FastIntentRouter and CapabilityDispatcher")
    check("main.py no longer uses Ollama", "import ollama" not in main_py,
          "main.py still has 'import ollama'. Replace it with the llama.cpp version")
    try:
        from src.config import COMMAND_MODE
        mode_val = COMMAND_MODE
    except Exception:
        mode = re.search(r'COMMAND_MODE\s*=\s*"(\w+)"', main_py)
        mode_val = mode.group(1) if mode else "wake_word"
    check("commands work WITHOUT saying 'jarvis' (COMMAND_MODE = auto)", mode_val == "auto",
          'Set COMMAND_MODE = "auto" in src/config.py')

# ------------------------------------------------------------------ MediaPipe files
need = {
    "face_mesh.js": 10_000,
    "face_mesh.binarypb": 100,
    "face_mesh_solution_packed_assets.data": 3_000_000,
    "face_mesh_solution_packed_assets_loader.js": 1_000,
    "face_mesh_solution_simd_wasm_bin.data": 0,          # this one is really empty
    "face_mesh_solution_simd_wasm_bin.js": 100_000,
    "face_mesh_solution_simd_wasm_bin.wasm": 5_000_000,
    "face_mesh_solution_wasm_bin.js": 100_000,
    "face_mesh_solution_wasm_bin.wasm": 5_000_000,
}
mp_dir = os.path.join("web", "mediapipe")
check("web/mediapipe folder exists", os.path.isdir(mp_dir),
      "Create web/mediapipe and put the 9 MediaPipe files inside. Without it the cursor cannot move")
if os.path.isdir(mp_dir):
    for name, min_size in need.items():
        p = os.path.join(mp_dir, name)
        size = os.path.getsize(p) if os.path.exists(p) else -1
        check(f"mediapipe/{name} ({size:,} bytes)" if size >= 0 else f"mediapipe/{name}",
              size >= min_size and size >= 0,
              "Missing or incomplete. Copy it again into web/mediapipe")

# ------------------------------------------------------------------ packages
print("-" * 60)
for mod, pip in [("eel", "eel"), ("gevent", "gevent"), ("pyautogui", "pyautogui"), ("pyaudio", "pyaudio"),
                 ("numpy", "numpy"), ("pyperclip", "pyperclip"), ("llama_cpp", "llama-cpp-python"),
                 ("faster_whisper", "faster-whisper"), ("huggingface_hub", "huggingface-hub")]:
    fix = f"pip install {pip}"
    if mod == "llama_cpp":
        fix = ("pip install llama-cpp-python --only-binary=:all: "
               "--extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu   (run it with THIS python)")
    check(f"python package: {pip}", importlib.util.find_spec(mod) is not None, fix)

# ------------------------------------------------------------------ speech model
try:
    from src.config import STT_MODEL_NAME, LLAMA_MODEL_PATH
    stt_name = STT_MODEL_NAME
    primary_model = LLAMA_MODEL_PATH
except Exception:
    stt_name = "base"
    primary_model = "./models/Qwen3.5-0.8B-Q4_K_M.gguf"

speech_model_ok = False
for check_name in [stt_name, "base", "tiny"]:
    stt_snapshots = os.path.join(
        "models", f"models--Systran--faster-whisper-{check_name}", "snapshots"
    )
    if os.path.isdir(stt_snapshots):
        with os.scandir(stt_snapshots) as snapshots:
            for snapshot in snapshots:
                model_file = os.path.join(snapshot.path, "model.bin")
                if os.path.isfile(model_file) and os.path.getsize(model_file) >= 50 * 1024 * 1024:
                    speech_model_ok = True
                    stt_name = check_name
                    break
    if speech_model_ok:
        break

check(f"offline faster-whisper '{stt_name}' model saved in ./models", speech_model_ok,
      "Connect to the internet once and run:  python download_models.py")

# ------------------------------------------------------------------ llama.cpp model
model_path = primary_model
model_ok = os.path.isfile(model_path)
check(f"llama.cpp model file exists: {os.path.basename(model_path)}", model_ok,
      "Not found. Download Qwen3.5-0.8B-Q4_K_M.gguf into the models folder")
if model_ok and importlib.util.find_spec("llama_cpp"):
    try:
        from llama_cpp import Llama
        Llama(model_path=model_path, n_ctx=512, verbose=False)
        check(f"llama.cpp can load the model ({os.path.basename(model_path)})", True)
    except Exception as e:
        check(f"llama.cpp can load the model ({os.path.basename(model_path)})", False,
              f"{str(e)[:150]}  (the .gguf file may be incomplete: delete it and download again)")

# ------------------------------------------------------------------ microphone
if importlib.util.find_spec("pyaudio"):
    try:
        import pyaudio
        pa = pyaudio.PyAudio()
        dev = pa.get_default_input_device_info()
        check(f"microphone found: {dev.get('name')}", True)
        pa.terminate()
    except Exception as e:
        check("microphone found", False, f"No default input device ({e}). Check Windows sound settings")

# ------------------------------------------------------------------ is an old copy still running?
print("-" * 60)
s = socket.socket()
s.settimeout(1)
busy = s.connect_ex(("127.0.0.1", 8000)) == 0
s.close()
check("nothing is already running on port 8000", not busy,
      "An OLD SecureGaze is still running. Close every python window, or in a terminal run: "
      "taskkill /F /IM python.exe   then start again. (An old copy makes the new page talk to the old code.)")

print("-" * 60)
if problems == 0:
    print("ALL CHECKS PASSED. If something still does not work, send the terminal text printed by main.py.")
else:
    print(f"{problems} problem(s) found. Fix the [FAIL] lines above, then run this check again.")