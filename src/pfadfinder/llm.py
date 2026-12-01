"""LLM backends: Ollama over HTTP and a scripted fake for tests.

Uses /api/generate, not /api/chat: with think=false /api/chat ignores `format`
(ollama#14645, seen on 0.30.5 with qwen3.5).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, Protocol

import httpx

from .types import LLMResult


class LLMError(RuntimeError):
    """The model backend failed (network, HTTP status, malformed response)."""


class LLM(Protocol):
    def complete(self, system: str, prompt: str, schema: dict | None) -> LLMResult: ...


class OllamaLLM:
    def __init__(
        self,
        model: str,
        host: str = "http://127.0.0.1:11434",
        num_ctx: int = 8192,
        temperature: float = 0.0,
        think: bool = False,
        keep_alive: str = "15m",
        timeout: float = 300,
        num_predict: int = 320,
    ) -> None:
        self.num_predict = num_predict
        self.model = model
        self.host = host.rstrip("/")
        self.num_ctx = num_ctx
        self.temperature = temperature
        self.think = think
        self.keep_alive = keep_alive
        self.timeout = timeout
        # Monotonic episode deadline, set by eval; caps each HTTP call at the time left.
        self.deadline: float | None = None
        self.deadline_hit = False

    def complete(self, system: str, prompt: str, schema: dict | None = None) -> LLMResult:
        body: dict[str, Any] = {
            "model": self.model,
            "system": system,
            "prompt": prompt,
            "stream": False,
            "think": self.think,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
                "seed": 0,
            },
        }
        if schema is not None:
            body["format"] = schema
        t0 = time.monotonic()
        timeout = min(self.timeout, 300)
        if self.deadline is not None:
            remaining = self.deadline - t0
            if remaining <= 0:
                self.deadline_hit = True
                raise LLMError("episode deadline reached before the model call")
            timeout = min(timeout, remaining)
        try:
            resp = httpx.post(f"{self.host}/api/generate", json=body, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            text = data["response"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            if self.deadline is not None and time.monotonic() >= self.deadline - 0.5:
                self.deadline_hit = True
            raise LLMError(f"ollama request failed: {exc!r}") from exc
        wall = time.monotonic() - t0
        total_ns = data.get("total_duration")
        return LLMResult(
            text=text,
            prompt_tokens=int(data.get("prompt_eval_count") or 0),
            completion_tokens=int(data.get("eval_count") or 0),
            seconds=total_ns / 1e9 if total_ns else wall,
            done_reason=str(data.get("done_reason") or ""),
        )


class FakeLLM:
    """Returns scripted responses in order; callables get (system, prompt)."""

    def __init__(self, responses: list[str | Callable[[str, str], str]]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, str, dict | None]] = []

    def complete(self, system: str, prompt: str, schema: dict | None = None) -> LLMResult:
        self.calls.append((system, prompt, schema))
        if not self._responses:
            raise LLMError("FakeLLM exhausted")
        item = self._responses.pop(0)
        text = item(system, prompt) if callable(item) else item
        return LLMResult(
            text=text, prompt_tokens=len(prompt) // 4, completion_tokens=len(text) // 4
        )
