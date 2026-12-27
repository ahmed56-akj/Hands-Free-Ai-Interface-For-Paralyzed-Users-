import os
import sys
from pathlib import Path

# Base Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_ROOT / "models"
WEB_DIR = PROJECT_ROOT / "web"

# Audio & VAD
AUDIO_RATE = 16000
AUDIO_CHUNK = 480  # 30 ms
CHUNK_SEC = AUDIO_CHUNK / AUDIO_RATE
VAD_MIN_SPEECH_SEC = 0.22
VAD_END_SILENCE_SEC = 0.24
VAD_MAX_LEN_SEC = 4.5
VAD_PREROLL_SEC = 0.30
VAD_SOFT_LEN_SEC = 2.6
VAD_SOFT_SILENCE_SEC = 0.16

# Speech-to-Text (STT) - English Only
STT_MODEL_NAME = "base"
STT_CPU_THREADS = 0
STT_MIN_CONFIDENCE = -1.45

# Local LLM (llama.cpp) - Qwen3.5 Only
LLAMA_MODEL_PATH = str(MODELS_DIR / "Qwen3.5-0.8B-Q4_K_M.gguf")
LLAMA_N_CTX = 1024
LLAMA_N_THREADS = 4
LLAMA_N_GPU_LAYERS = 0
LLAMA_MAX_TOKENS = 64
LLAMA_TIMEOUT_SEC = 30.0
LLAMA_VERBOSE = False

# Command Router & Context
COMMAND_MODE = "auto"  # "auto" or "wake_word"
WAKE_WORDS = ["jarvis", "securegaze", "computer", "hey jarvis"]
AUTO_MAX_COMMAND_WORDS = 8
DUPLICATE_WINDOW_SEC = 3.0
CONTEXT_EXPIRY_SEC = 300.0
CONFIRMATION_TIMEOUT_SEC = 15.0

# Vision & Gaze Tracking (connected to web frontend via Eel)
DOUBLE_BLINK_WINDOW_MS = 350
MOUSE_SMOOTH_FACTOR = 0.22
MOUSE_MULTIPLIER_X = 3.0
MOUSE_MULTIPLIER_Y = 3.0

# Safe Execution
SAFE_NAME_REGEX = r"^[\w .\-]{1,80}$"
NEW_ITEMS_FOLDER = ""  # empty = user's Desktop
