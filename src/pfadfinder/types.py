"""Shared data contracts. Agent, environments, eval and report all speak these types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

ActionKind = Literal["click", "type", "select", "scroll", "back", "done", "fail"]
Outcome = Literal["done", "fail", "max_steps", "loop", "env_done", "error"]


@dataclass(frozen=True)
class Element:
    id: int  # stable for the life of the DOM node (stored as data-pf attribute)
    role: str  # button, link, textbox, checkbox, radio, combobox, option, tab, ...
    name: str  # accessible name (aria-label, label, text, placeholder, title)
    tag: str
    value: str = ""
    states: tuple[str, ...] = ()  # checked, disabled, expanded, selected, focused
    options: tuple[str, ...] = ()  # for <select>


@dataclass(frozen=True)
class Observation:
    url: str
    title: str
    elements: tuple[Element, ...]
    text: str  # visible page text, truncated to a budget
    omitted: int = 0  # visible interactive elements beyond the max_elements cap

    def ids(self) -> list[int]:
        return [e.id for e in self.elements]


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    id: int | None = None
    text: str = ""  # for type: the text; for select: the option label; for done: the answer
    thought: str = ""


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    error: str = ""


@dataclass(frozen=True)
class LLMResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0
    done_reason: str = ""  # Ollama done_reason; "length" = output cut off at num_predict


@dataclass
class Step:
    index: int
    observation: str  # rendered observation exactly as the model saw it
    action: Action | None
    result: ActionResult | None
    change: str = ""  # one-sentence change observation after the action
    raw: str = ""  # raw model output (kept for debugging invalid actions)
    llm_seconds: float = 0.0
    note: str = ""  # verifier verdicts, loop warnings, invalid-action errors


@dataclass
class Episode:
    goal: str
    steps: list[Step] = field(default_factory=list)
    outcome: Outcome = "error"
    answer: str = ""
    plan: list[str] = field(default_factory=list)
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0
    invalid_actions: int = 0
    verifier_rejections: int = 0
    meta: dict[str, Any] = field(default_factory=dict)
