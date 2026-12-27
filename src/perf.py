import time
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class PipelineLatency:
    utterance_id: int = 0
    t_start: float = field(default_factory=time.time)
    vad_ms: float = 0.0
    stt_ms: float = 0.0
    validation_ms: float = 0.0
    router_ms: float = 0.0
    llm_ms: float = 0.0
    json_ms: float = 0.0
    safety_ms: float = 0.0
    executor_ms: float = 0.0
    total_ms: float = 0.0

    def finish(self) -> "PipelineLatency":
        self.total_ms = (time.time() - self.t_start) * 1000.0
        return self

    def summary(self) -> str:
        parts = []
        if self.stt_ms > 0:
            parts.append(f"STT: {self.stt_ms:.0f}ms")
        if self.router_ms > 0:
            parts.append(f"Router: {self.router_ms:.0f}ms")
        if self.llm_ms > 0:
            parts.append(f"LLM: {self.llm_ms:.0f}ms")
        if self.executor_ms > 0:
            parts.append(f"Exec: {self.executor_ms:.0f}ms")
        parts.append(f"Total: {self.total_ms:.0f}ms")
        return " | ".join(parts)


class LatencyTracker:
    """Tracks latency through each stage of the voice automation pipeline."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.history = []
        return cls._instance

    def new_session(self, utterance_id: int = 0) -> PipelineLatency:
        sess = PipelineLatency(utterance_id=utterance_id, t_start=time.time())
        self.history.append(sess)
        if len(self.history) > 100:
            self.history.pop(0)
        return sess

    def get_latest(self) -> Optional[PipelineLatency]:
        return self.history[-1] if self.history else None
