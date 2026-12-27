import queue
import threading
import time
from typing import Callable, Optional
import numpy as np
import pyaudio

from src.config import AUDIO_RATE, AUDIO_CHUNK
from src.audio.vad import Segmenter


class AudioRecorder:
    """Thread-safe PyAudio streaming recorder feeding discrete utterances into a processing queue
    with pause/resume ingestion controls to prevent audio feedback and repeat commands during execution."""

    def __init__(self, audio_queue: queue.Queue, on_status: Optional[Callable[[str], None]] = None):
        self.audio_queue = audio_queue
        self.on_status = on_status or (lambda _: None)
        self.is_recording = False
        self.is_paused = False
        self._gen = 0
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._seg: Optional[Segmenter] = None

    def start(self) -> None:
        with self._lock:
            self._gen += 1
            self.is_recording = True
            self.is_paused = False
            current_gen = self._gen
            self._thread = threading.Thread(
                target=self._record_loop,
                args=(current_gen,),
                daemon=True,
                name="AudioRecorderThread",
            )
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            self.is_recording = False
            self.is_paused = False
            self._gen += 1

    def pause_ingestion(self) -> None:
        """Temporarily pauses sending audio utterances to the queue while a command executes."""
        self.is_paused = True

    def resume_ingestion(self) -> None:
        """Resumes sending audio utterances after command execution and verification have cleared."""
        self.is_paused = False

    def reset_segmenter(self) -> None:
        """Clears partial speech audio buffers in the VAD segmenter to start fresh."""
        if self._seg is not None:
            self._seg.reset()

    def drain_queue(self) -> None:
        """Purges any lingering audio chunks in the processing queue."""
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    def _record_loop(self, gen: int) -> None:
        p = pyaudio.PyAudio()
        stream = None
        try:
            stream = p.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=AUDIO_RATE,
                input=True,
                frames_per_buffer=AUDIO_CHUNK,
            )
        except Exception as e:
            self.on_status(f"Error opening microphone: {e}")
            p.terminate()
            return

        seg = Segmenter()
        self._seg = seg
        self.on_status("Calibrating mic ambient noise... please stay quiet.")
        calibrated = False

        try:
            while self.is_recording and gen == self._gen:
                try:
                    data = stream.read(AUDIO_CHUNK, exception_on_overflow=False)
                except Exception:
                    time.sleep(0.01)
                    continue

                block = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                utterance = seg.feed(block)

                if not calibrated and seg.noise is not None:
                    calibrated = True
                    self.on_status("Listening... Speak naturally.")

                if utterance is not None:
                    # Do not queue utterance if ingestion is paused during active command execution
                    if not self.is_paused:
                        self.audio_queue.put((gen, utterance))
                    else:
                        seg.reset()
        finally:
            if stream is not None:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            p.terminate()
