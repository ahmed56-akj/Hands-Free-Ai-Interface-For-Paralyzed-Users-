import os
import sys
import subprocess

# Auto-re-execute in the project virtual environment if available and not already in use
_project_dir = os.path.dirname(os.path.abspath(__file__))
_venv_python = os.path.join(_project_dir, "venv", "Scripts", "python.exe")
if os.path.isfile(_venv_python):
    _curr = os.path.normcase(os.path.abspath(sys.executable))
    _target = os.path.normcase(os.path.abspath(_venv_python))
    if _curr != _target and os.environ.get("_SECUREGAZE_VENV_REEXEC") != "1":
        _env = dict(os.environ, _SECUREGAZE_VENV_REEXEC="1", PYTHONIOENCODING="utf-8")
        sys.exit(subprocess.call([_venv_python] + sys.argv, env=_env))

# Ensure safe console printing on Windows with UTF-8
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import mimetypes
mimetypes.init()
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")

import re
import queue
import threading
import time
from typing import Optional
import eel
import gevent

from src.config import (
    WEB_DIR,
    AUDIO_RATE,
    WAKE_WORDS,
    COMMAND_MODE,
    DOUBLE_BLINK_WINDOW_MS,
    MOUSE_SMOOTH_FACTOR,
    MOUSE_MULTIPLIER_X,
    MOUSE_MULTIPLIER_Y,
)
from src.context import ContextManager
from src.safety import ConfirmationManager
from src.schema import CapabilityType, ActionItem, ParsedIntent
from src.audio.recorder import AudioRecorder
from src.stt.whisper_engine import SpeechRecognizer
from src.stt.noise_filter import is_noise_or_hallucination, DuplicateDetector
from src.routing.action_splitter import split_compound_command
from src.routing.fast_router import FastIntentRouter
from src.llm.llama_client import LlamaClient
from src.llm.parser import parse_llm_json
from src.executor.dispatcher import CapabilityDispatcher
from src.vision.coordinator import VisionCoordinator
from src.ui.bridge import UIBridge
from src.perf import LatencyTracker

# ------------------------------------------------------------------
# SYSTEM STATE & SERVICES
# ------------------------------------------------------------------
context = ContextManager()
confirmation = ConfirmationManager()
ui = UIBridge()
latency_tracker = LatencyTracker()
audio_q: queue.Queue = queue.Queue()
duplicate_detector = DuplicateDetector()
speech_recognizer = SpeechRecognizer()
fast_router = FastIntentRouter(context)
dispatcher = CapabilityDispatcher(context, confirmation)
vision = VisionCoordinator(context)
llm_client = LlamaClient()
recorder = AudioRecorder(audio_q, on_status=ui.send_status)

is_system_active = False

# Actionable English command keywords vs casual room chatter
ACTION_KEYWORDS = {
    # English action verbs
    "open", "launch", "start", "run", "close", "exit", "quit", "kill", "shut",
    "shutdown", "restart", "reboot", "lock", "sleep", "sign out", "logout",
    "create", "make", "new", "delete", "remove", "erase", "search", "find",
    "google", "youtube", "type", "write", "press", "click", "scroll", "select",
    "copy", "paste", "cut", "undo", "redo", "minimize", "maximize", "restore",
    "switch", "mute", "unmute", "volume", "increase", "decrease", "up", "down",
    "save", "next", "previous", "screenshot", "zoom", "freeze", "resume",
    # Target entities & applications
    "chrome", "firefox", "edge", "notepad", "calculator", "calc", "word",
    "excel", "powerpoint", "vscode", "code", "spotify", "vlc", "browser",
    "folder", "file", "tab", "tabs", "window", "windows", "desktop", "download",
    "downloads", "document", "documents", "drive", "settings", "wifi", "bluetooth",
    "network", "display", "sound", "task manager", "cmd", "terminal", "powershell",
    "computer", "pc", "laptop", "mouse", "cursor",
}


def is_potential_command(text: str) -> bool:
    """Distinguishes actionable English voice instructions from casual room banter."""
    lower = text.lower().strip()
    words = re.findall(r"\w+", lower)
    if not words and not text.strip():
        return False

    # Check English action keywords
    for w in words:
        if w in ACTION_KEYWORDS:
            return True

    # Check wake words
    for ww in WAKE_WORDS:
        if ww in lower:
            return True

    return False


def _safe_log(msg: str):
    try:
        print(msg)
    except Exception:
        pass
    ui.send_status(msg)


def _finish_latency(latency):
    if latency:
        try:
            print(f"--> [LATENCY] {latency.finish().summary()}")
        except Exception:
            pass


# ------------------------------------------------------------------
# COMMAND PIPELINE (English Only)
# ------------------------------------------------------------------
def process_command(spoken_text: str, latency=None):
    raw = spoken_text.strip()
    if not raw:
        return

    # 1. Check if user is replying to a pending confirmation (e.g. 'yes', 'no')
    if confirmation.has_pending():
        reply = confirmation.handle_reply(raw)
        if reply is not None:
            ok, msg = reply
            _safe_log(f"--> [{ 'CONFIRMED' if ok else 'CANCELLED' }] {msg}")
            _finish_latency(latency)
            return

    # 2. Mouse freeze / unfreeze voice commands
    norm_text = raw.lower()
    if not context.typing_mode:
        if any(p in norm_text for p in ["freeze mouse", "stop mouse", "mouse stop", "cursor stop"]):
            vision.freeze_mouse()
            _safe_log("--> [COMMAND] Mouse Frozen!")
            _finish_latency(latency)
            return
        if any(p in norm_text for p in ["resume mouse", "start mouse", "mouse start", "cursor start"]):
            vision.unfreeze_mouse()
            _safe_log("--> [COMMAND] Mouse Unfrozen!")
            _finish_latency(latency)
            return

    # 3. Strip wake word if present or required
    sentence = raw
    has_wake = False
    for w in WAKE_WORDS:
        if norm_text.startswith(w):
            sentence = raw[len(w):].strip(" ,.")
            has_wake = True
            break

    if COMMAND_MODE == "wake_word" and not has_wake and not context.typing_mode:
        print(f"[IGNORED] No wake word and typing mode is off: '{raw}'")
        return

    if not sentence:
        _safe_log("--> Listening...")
        return

    # 4. Multi-action Compound Command Splitting
    skip_split = context.typing_mode or fast_router.is_typing_command(sentence)
    parts = None if skip_split else split_compound_command(sentence)
    if parts and len(parts) > 1:
        _safe_log(f"--> [MULTI-ACTION] Planning {len(parts)} steps...")
        all_actions = []
        for p in parts:
            p_res = fast_router.route(p, is_typing_mode=context.typing_mode)
            if p_res and p_res.actions:
                all_actions.extend(p_res.actions)
            else:
                _safe_log(f"--> [SKIPPED STEP] Could not understand: '{p}'")

        if all_actions:
            t_exec = time.time()
            results = dispatcher.dispatch_plan(all_actions)
            if latency:
                latency.executor_ms = (time.time() - t_exec) * 1000.0
            for ok, msg in results:
                _safe_log(f"--> [{ 'EXECUTED' if ok else 'FAILED' }] {msg}")
            _finish_latency(latency)
            return

    # 5. Single Statement Execution
    _execute_single_statement(sentence, latency=latency, has_wake=has_wake)


def _execute_single_statement(sentence: str, latency=None, has_wake: bool = False):
    # A. Fast Intent Router (Sub-second direct path)
    t_rout = time.time()
    parsed: Optional[ParsedIntent] = fast_router.route(sentence, is_typing_mode=context.typing_mode)
    if latency:
        latency.router_ms = (time.time() - t_rout) * 1000.0

    # B. If unhandled and LLM is ready, ask Qwen3.5
    if parsed is None and not context.typing_mode and llm_client.is_ready():
        if not has_wake and not is_potential_command(sentence):
            print(f"[CHATTER / ROOM NOISE IGNORED]: '{sentence}'")
            _finish_latency(latency)
            return

        _safe_log(f"--> [LLM] Analyzing intent with Qwen3.5: '{sentence}'...")
        t_llm = time.time()
        ctx_ref = context.get_referenced_target()
        ctx_str = f"Target: {ctx_ref['path']}" if ctx_ref else ""
        raw_json = llm_client.generate_json(sentence, context_str=ctx_str)
        if latency:
            latency.llm_ms = (time.time() - t_llm) * 1000.0
        if raw_json:
            parsed = parse_llm_json(raw_json)

    # C. Handle Clarification
    if parsed and parsed.intent == CapabilityType.CLARIFICATION_REQUIRED:
        _safe_log(f"--> [CLARIFY] {parsed.question}")
        _finish_latency(latency)
        return

    # D. Execute Actions
    if parsed and parsed.actions:
        for a in parsed.actions:
            if a.capability == CapabilityType.NO_ACTION and a.text == "TYPING_MODE_ON":
                _safe_log("--> [TYPING MODE] ON - everything you say will be typed. Say 'stop typing' to turn it off.")
            elif a.capability == CapabilityType.NO_ACTION and a.text == "TYPING_MODE_OFF":
                _safe_log("--> [TYPING MODE] OFF - back to command mode.")
        t_exec = time.time()
        results = dispatcher.dispatch_plan(parsed.actions)
        if latency:
            latency.executor_ms = (time.time() - t_exec) * 1000.0
        for ok, msg in results:
            _safe_log(f"--> [{ 'EXECUTED' if ok else 'FAILED' }] {msg}")
        _finish_latency(latency)
        return

    # E. Fallback: If in typing mode, type out; else report not understood
    if context.typing_mode:
        t_exec = time.time()
        result = dispatcher.dispatch(ActionItem(capability=CapabilityType.TYPE_TEXT, text=sentence))
        if latency:
            latency.executor_ms = (time.time() - t_exec) * 1000.0
        if isinstance(result, tuple) and len(result) == 2:
            ok, msg = result
            _safe_log(f"--> [{ 'TYPED' if ok else 'TYPE FAILED' }]: {sentence} | {msg}")
        else:
            _safe_log(f"--> [TYPED]: {sentence}")
    else:
        if has_wake or is_potential_command(sentence):
            _safe_log(f"--> [NOT UNDERSTOOD] '{sentence}'. Please say again or say 'type ...'.")
        else:
            print(f"[BACKGROUND CONVERSATION IGNORED]: '{sentence}'")

    _finish_latency(latency)


# ------------------------------------------------------------------
# SPEECH WORKER THREAD
# ------------------------------------------------------------------
def speech_worker():
    while True:
        try:
            if audio_q.qsize() > 1:
                while audio_q.qsize() > 1:
                    try:
                        audio_q.get_nowait()
                    except queue.Empty:
                        break

            gen, audio = audio_q.get()
            if not is_system_active:
                continue

            seg_id = duplicate_detector.next_segment_id()
            sess = latency_tracker.new_session(seg_id)

            t0 = time.time()
            text, lang, conf = speech_recognizer.transcribe(audio)
            sess.stt_ms = (time.time() - t0) * 1000.0
            duration_sec = len(audio) / AUDIO_RATE

            if not text:
                continue

            # Reject noise, breathing, hallucinations, non-English scripts, and rapid duplicates
            if is_noise_or_hallucination(text, conf, duration_sec):
                print(f"[NOISE REJECTED] conf={conf:.2f}: '{text}'")
                continue

            if duplicate_detector.is_duplicate(text):
                print(f"[DUPLICATE REJECTED]: '{text}'")
                continue

            print(f"--> [SPEECH #{seg_id}] ({lang.upper()}) '{text}' (conf={conf:.2f}, stt={sess.stt_ms:.0f}ms)")
            ui.send_status(f"[{lang.upper()}] {text}")

            process_command(text, latency=sess)

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"[WORKER ERROR]: {e}")
            ui.send_status("An error occurred processing speech.")


# ------------------------------------------------------------------
# EEL EXPOSED JS APIS
# ------------------------------------------------------------------
@eel.expose
def toggle_system(status: bool):
    global is_system_active
    is_system_active = bool(status)
    ui.set_loop(gevent.get_hub().loop)
    print(f"--> [SYSTEM] System Active: {is_system_active}")

    if is_system_active:
        recorder.start()
        if not llm_client.is_ready():
            ui.send_status("AI model not loaded, using basic rules only")
        else:
            ui.send_status("SYSTEM ACTIVE 🎯 (English Voice Control)")
    else:
        recorder.stop()
        confirmation.clear()
        ui.send_status("AI PAUSED & CAMERA OFF")


@eel.expose
def control_system(data: dict):
    """Bridge for webcam-based face/eye tracking events from index.js."""
    try:
        action_type = data.get("type")
        if action_type == "move":
            vision.handle_move(float(data.get("x", 0.5)), float(data.get("y", 0.5)))
        elif action_type == "click":
            vision.handle_click()
        elif action_type == "right_click":
            vision.handle_right_click()
    except Exception as e:
        print(f"[VISION ERROR]: {e}")


@eel.expose
def get_vision_config() -> dict:
    """Passes vision and gaze configuration parameters to index.js."""
    return {
        "smooth_factor": MOUSE_SMOOTH_FACTOR,
        "multiplier_x": MOUSE_MULTIPLIER_X,
        "multiplier_y": MOUSE_MULTIPLIER_Y,
        "double_blink_window_ms": DOUBLE_BLINK_WINDOW_MS,
    }


def _warmup_and_check_llm():
    """Warms up local LLM and notifies UI if model is unavailable."""
    llm_client.warmup()
    if not llm_client.is_ready():
        msg = "AI model not loaded, using basic rules only"
        print(f"[LLM] {msg}")
        ui.send_status(msg)


# ------------------------------------------------------------------
# APPLICATION ENTRY POINT
# ------------------------------------------------------------------
if __name__ == "__main__":
    print("==================================================")
    print("   SecureGaze AI - Hands-Free AI Interface       ")
    print("==================================================")

    # Initialize Eel web directory
    eel.init(str(WEB_DIR))

    # Start speech worker thread
    threading.Thread(target=speech_worker, daemon=True, name="SpeechWorkerThread").start()

    # Warmup LLM in background thread and report status
    threading.Thread(target=_warmup_and_check_llm, daemon=True, name="LLMWarmupThread").start()

    # Pre-index apps in background thread
    from src.executor.apps import build_app_index
    threading.Thread(target=build_app_index, daemon=True, name="AppIndexerThread").start()

    print("[SYSTEM] Starting Desktop UI...")
    eel.start(
        "index.html",
        size=(1000, 700),
        cmdline_args=[
            "--disable-http-cache",
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
        ],
    )
