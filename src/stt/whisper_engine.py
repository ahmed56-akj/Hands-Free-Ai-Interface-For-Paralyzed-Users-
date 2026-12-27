import os
import sys
from typing import Optional, Tuple
import numpy as np

from src.config import (
    STT_MODEL_NAME,
    STT_CPU_THREADS,
    MODELS_DIR,
)

ENGLISH_INITIAL_PROMPT = "Open Chrome, YouTube, create folder, search, type text, settings."


class SpeechRecognizer:
    """Persistent Faster-Whisper offline transcription engine for English speech recognition."""

    def __init__(self, model_name: str = STT_MODEL_NAME, download_root: str = str(MODELS_DIR)):
        self.model_name = model_name
        self.download_root = download_root
        self.model = None
        self._load_model()

    def _load_model(self) -> None:
        from faster_whisper import WhisperModel

        # Try offline first
        try:
            self.model = WhisperModel(
                self.model_name,
                device="cpu",
                compute_type="int8",
                cpu_threads=STT_CPU_THREADS,
                download_root=self.download_root,
                local_files_only=True,
            )
        except Exception:
            # Fall back to online download if missing
            self.model = WhisperModel(
                self.model_name,
                device="cpu",
                compute_type="int8",
                cpu_threads=STT_CPU_THREADS,
                download_root=self.download_root,
                local_files_only=False,
            )

    def transcribe(
        self, audio: np.ndarray, language: Optional[str] = "en"
    ) -> Tuple[str, str, float]:
        """Transcribes PCM float32 audio.
        Configured for English speech recognition only."""
        if self.model is None:
            return "", "en", -9.0

        # Enforce English transcription
        target_lang = "en"

        kw = dict(
            language=target_lang,
            initial_prompt=ENGLISH_INITIAL_PROMPT,
            beam_size=1,
            task="transcribe",
            without_timestamps=True,
            temperature=0.0,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=250, threshold=0.55),
            no_speech_threshold=0.6,
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.2,
            condition_on_previous_text=False,
        )

        try:
            segments, info = self.model.transcribe(audio, no_repeat_ngram_size=4, **kw)
        except TypeError:
            segments, info = self.model.transcribe(audio, **kw)

        segs = [s for s in segments if getattr(s, "no_speech_prob", 0.0) < 0.6]
        text = " ".join(s.text.strip() for s in segs).strip()
        lps = [getattr(s, "avg_logprob", -0.5) for s in segs]
        conf = (sum(lps) / len(lps)) if lps else -9.0

        return text, target_lang, conf
