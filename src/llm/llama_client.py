import os
import threading
import time
from typing import Optional

from src.config import (
    LLAMA_MODEL_PATH,
    LLAMA_N_CTX,
    LLAMA_N_THREADS,
    LLAMA_N_GPU_LAYERS,
    LLAMA_MAX_TOKENS,
    LLAMA_TIMEOUT_SEC,
    LLAMA_VERBOSE,
)
from src.llm.prompt import COMPACT_SYSTEM_PROMPT, LLM_ACTION_SCHEMA, get_system_prompt


class LlamaClient:
    """Thread-safe persistent local llama.cpp LLM engine."""

    _instance = None
    _init_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._init_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(
        self,
        model_path: str = LLAMA_MODEL_PATH,
    ):
        if self._initialized:
            return
        self.model_path = model_path
        self.llm = None
        self.active_model_name = ""
        self._infer_lock = threading.Lock()
        self._load_model()
        self._initialized = True

    def _load_model(self) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as e:
            print(f"[LLM] llama-cpp-python not available: {e}")
            return

        target = self.model_path if os.path.isfile(self.model_path) else None

        if not target:
            print(f"[LLM] Model file not found at {self.model_path}")
            return

        kw = dict(
            model_path=target,
            n_ctx=LLAMA_N_CTX,
            n_gpu_layers=LLAMA_N_GPU_LAYERS,
            verbose=LLAMA_VERBOSE,
        )
        if LLAMA_N_THREADS > 0:
            kw["n_threads"] = LLAMA_N_THREADS

        try:
            self.llm = Llama(**kw)
            self.active_model_name = os.path.basename(target)
            print(f"[LLM] Model '{self.active_model_name}' loaded and ready.")
        except Exception as e:
            print(f"[LLM] Failed loading '{target}': {e}")

    def is_ready(self) -> bool:
        return self.llm is not None

    def warmup(self) -> None:
        """Runs one quick warm-up prompt so llama.cpp caches the prompt."""
        if not self.is_ready():
            return
        try:
            self.generate_json("hello", timeout_sec=2.0)
        except Exception:
            pass

    def generate_json(self, user_sentence: str, context_str: str = "", timeout_sec: float = LLAMA_TIMEOUT_SEC) -> Optional[str]:
        if not self.is_ready():
            return None

        messages = [{"role": "system", "content": get_system_prompt()}]
        user_content = f"[{context_str}] {user_sentence}" if context_str else user_sentence
        messages.append({"role": "user", "content": user_content})

        deadline = time.monotonic() + timeout_sec
        with self._infer_lock:
            try:
                stream = self.llm.create_chat_completion(
                    messages=messages,
                    temperature=0.0,
                    top_k=1,
                    seed=1,
                    max_tokens=LLAMA_MAX_TOKENS,
                    response_format={"type": "json_object", "schema": LLM_ACTION_SCHEMA},
                    stream=True,
                )
                chunks = []
                for chunk in stream:
                    if time.monotonic() > deadline:
                        raise TimeoutError(f"LLM generation exceeded {timeout_sec}s")
                    text = chunk["choices"][0]["delta"].get("content")
                    if text:
                        chunks.append(text)
                return "".join(chunks)
            except Exception as e:
                print(f"[LLM] Inference error: {e}")
                return None
