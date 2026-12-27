from collections import deque
from typing import List, Optional
import numpy as np
from src.config import (
    AUDIO_RATE,
    AUDIO_CHUNK,
    CHUNK_SEC,
    VAD_MIN_SPEECH_SEC,
    VAD_END_SILENCE_SEC,
    VAD_MAX_LEN_SEC,
    VAD_PREROLL_SEC,
    VAD_SOFT_LEN_SEC,
    VAD_SOFT_SILENCE_SEC,
)


class Segmenter:
    """Adaptive VAD segmenter robust to ambient noise and background multi-speaker chatter."""

    def __init__(
        self,
        min_speech: float = VAD_MIN_SPEECH_SEC,
        end_silence: float = VAD_END_SILENCE_SEC,
        max_len: float = VAD_MAX_LEN_SEC,
        preroll: float = VAD_PREROLL_SEC,
        soft_len: float = VAD_SOFT_LEN_SEC,
        soft_silence: float = VAD_SOFT_SILENCE_SEC,
    ):
        self.min_speech = min_speech
        self.end_silence = end_silence
        self.max_len = max_len
        self.soft_len = soft_len
        self.soft_silence = soft_silence

        self.pre = deque(maxlen=max(1, int(preroll / CHUNK_SEC)))
        self.calib: List[float] = []
        self.noise: Optional[float] = None
        self.thr: float = 0.016
        self.peak_rms: float = 0.0
        self._hp_prev_x: float = 0.0
        self._hp_prev_y: float = 0.0
        self.reset()

    def reset(self) -> None:
        self.in_speech = False
        self.buf: List[np.ndarray] = []
        self.pre_len = 0
        self.silence_blocks = 0
        self.peak_rms = 0.0
        self.pre.clear()

    def _filter_block(self, block: np.ndarray) -> np.ndarray:
        """Lightweight 1-pole high-pass filter (>100 Hz) to remove fan rumble and DC offset."""
        if len(block) == 0:
            return block
        filtered = np.empty_like(block)
        y = self._hp_prev_y
        x_prev = self._hp_prev_x
        alpha = 0.95
        for i in range(len(block)):
            x = float(block[i])
            y = alpha * (y + x - x_prev)
            filtered[i] = y
            x_prev = x
        self._hp_prev_x = x_prev
        self._hp_prev_y = y
        return filtered

    def feed(self, block: np.ndarray) -> Optional[np.ndarray]:
        """Processes one 30ms PCM block. Returns full utterance np.ndarray when speech ends, else None."""
        filtered_block = self._filter_block(block)
        rms = float(np.sqrt(np.mean(filtered_block * filtered_block)))

        # Ambient noise calibration during the first ~1 second
        if self.noise is None:
            self.calib.append(rms)
            if len(self.calib) >= int(1.0 / CHUNK_SEC):
                # Clamp baseline noise so loud talking during calibration does not deafen the mic
                calib_med = float(np.median(self.calib))
                self.noise = max(0.004, min(0.022, calib_med))
                self.thr = max(0.014, min(0.034, self.noise * 1.7 + 0.005))
            return None

        # Outside speech: track noise floor with asymmetric filter
        if not self.in_speech:
            self.pre.append(block)
            if rms > self.thr:
                self.in_speech = True
                self.buf = list(self.pre)
                self.pre_len = len(self.buf)
                self.silence_blocks = 0
                self.peak_rms = rms
            else:
                # Fast downward tracking to find quiet pauses, very slow upward drift
                if rms < self.noise:
                    self.noise = 0.88 * self.noise + 0.12 * rms
                else:
                    self.noise = 0.996 * self.noise + 0.004 * rms
                self.noise = max(0.003, min(0.024, self.noise))
                self.thr = max(0.014, min(0.034, self.noise * 1.7 + 0.005))
            return None

        # Inside speech
        self.buf.append(block)
        if rms > self.peak_rms:
            self.peak_rms = rms

        # Speech pause condition:
        # Either absolute silence (rms <= thr) OR relative drop from speaker peak (pause amidst background chatter)
        is_pause = (rms <= self.thr)
        if not is_pause and len(self.buf) * CHUNK_SEC > 0.4:
            # If the user spoke louder than ambient noise, detect pause when volume drops relative to their peak
            pause_floor = max(self.thr * 1.15, self.peak_rms * 0.45)
            if rms < pause_floor:
                is_pause = True

        if is_pause:
            self.silence_blocks += 1
        else:
            self.silence_blocks = 0

        total = len(self.buf) * CHUNK_SEC
        silent = self.silence_blocks * CHUNK_SEC

        if (
            silent >= self.end_silence
            or total >= self.max_len
            or (total >= self.soft_len and silent >= self.soft_silence)
        ):
            audio = np.concatenate(self.buf)
            speech_len = total - silent - self.pre_len * CHUNK_SEC
            self.reset()
            return audio if speech_len >= self.min_speech else None

        return None
