"""Synthetic transport for exercising the production local provider methods in tests."""

import json
from collections import deque
from contextlib import contextmanager
from pathlib import Path

from persianasr.meeting_local import (
    LlamaMeetingProvider,
    LocalInferenceError,
    LocalLLMConfig,
    OwnedLlamaServer,
)
from persianasr.meeting_resources import MIN_AVAILABLE_RAM


class ReplayProvider(LlamaMeetingProvider):
    def __init__(self, frames, *, on_completion=None, samples=None, token_cost=None, **settings):
        defaults = {
            "executable": Path("synthetic-runtime.exe"),
            "model_file": Path("synthetic.gguf"),
            "model_id": "synthetic-provider-replay",
            "model_sha256": "0" * 64,
            "runtime_sha256": "0" * 64,
            "pipeline": "evidence_first",
            "max_regions_per_batch": 4,
            "output_tokens": 768,
            "safety_tokens": 128,
        }
        super().__init__(LocalLLMConfig(**(defaults | settings)))
        self.identity = self.identity.model_copy(update={"simulated": True})
        self.frames = deque(frames)
        self.on_completion = on_completion
        self.samples = (
            samples
            if samples is not None
            else {
                "minimum_system_available_bytes": MIN_AVAILABLE_RAM,
                "peak_gpu_mib": 0,
                "peak_ram_bytes": 0,
                "peak_private_bytes": 0,
            }
        )
        self.token_cost = token_cost
        self.requests = []
        self.completions = []
        self.opens = self.closes = 0

    @contextmanager
    def runtime(self):
        self.opens += 1
        server = OwnedLlamaServer(self.config, self.cancel)
        server.deadline = self.total_deadline
        server.request = self._request
        server.placement = []
        try:
            yield server
        finally:
            self.closes += 1
            server.resource_metrics = self.samples

    def _request(self, route, body):
        self.requests.append((route, body))
        if route == "/apply-template":
            return {"prompt": json.dumps(body, ensure_ascii=False)}
        if route == "/tokenize":
            size = (
                self.token_cost(body["content"]) if self.token_cost else len(body["content"]) // 5
            )
            return {"tokens": [1] * (size + 1)}
        assert route == "/completion"
        payload = json.loads(json.loads(body["prompt"])["messages"][1]["content"])
        self.completions.append(payload)
        if self.on_completion:
            self.on_completion(self, payload)
        if not self.frames:
            raise LocalInferenceError("Synthetic replay is missing a response")
        frame = self.frames.popleft()
        if frame.get("error"):
            raise LocalInferenceError("Synthetic provider failure")
        return {
            "content": frame.get("raw", json.dumps(frame.get("body"), ensure_ascii=False)),
            "truncated": frame.get("truncated", False),
            "stop_type": frame.get("stop_type", "eos"),
            "timings": {"prompt_ms": 0, "predicted_ms": 0, "predicted_n": 0},
        }
