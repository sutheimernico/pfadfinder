"""Action schema, parsing and execution."""

from __future__ import annotations

import json
import re

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from .types import Action, ActionResult, Observation

KINDS = ["click", "type", "select", "scroll", "back", "done", "fail"]
_NEEDS_ID = {"click", "type", "select"}
_TIMEOUT_MS = 3000


class InvalidAction(ValueError):
    """The model output is not a usable action; the message goes back to the model."""


def action_schema(obs: Observation) -> dict:
    ids: list[int | None] = [*obs.ids(), None]
    # Property order matters: the grammar follows it, so thought comes last and is capped.
    return {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": KINDS},
            "id": {"type": ["integer", "null"], "enum": ids},
            "text": {"type": "string", "maxLength": 200},
            "thought": {"type": "string", "maxLength": 160},
        },
        "required": ["kind", "id", "text", "thought"],
    }


def _extract_json(raw: str) -> dict:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text[m.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    raise InvalidAction("output is not a JSON object")


def parse_action(raw: str, obs: Observation) -> Action:
    data = _extract_json(raw)
    kind = data.get("kind")
    if kind not in KINDS:
        raise InvalidAction(f"unknown kind {kind!r}; use one of {', '.join(KINDS)}")
    raw_id = data.get("id")
    action_id: int | None = None
    if raw_id is not None:
        try:
            action_id = int(raw_id)
        except (TypeError, ValueError):
            raise InvalidAction(f"id {raw_id!r} is not a number") from None
    if kind in _NEEDS_ID:
        if action_id is None:
            raise InvalidAction(f"{kind} needs an id from the ELEMENTS list")
        if action_id not in obs.ids():
            raise InvalidAction(f"id {action_id} is not in the ELEMENTS list")
    text = data.get("text")
    if kind in ("type", "select") and text is None:
        raise InvalidAction(f"{kind} needs a text")
    return Action(
        kind=kind,
        id=action_id if kind in _NEEDS_ID else None,
        text="" if text is None else str(text),
        thought=str(data.get("thought") or "")[:200],
    )


def _norm(s: str) -> str:
    return " ".join(s.split())


def _select_target(loc, text: str) -> dict:
    """Exact label first, then a whitespace-normalised match over the element's options."""
    try:
        labels = loc.evaluate(
            "el => el.options ? Array.from(el.options).map(o => o.label || o.textContent) : []",
            timeout=_TIMEOUT_MS,
        )
    except PlaywrightError:
        return {"label": text}
    if text in labels:
        return {"label": text}
    wanted = _norm(text)
    for i, lab in enumerate(labels):
        if _norm(lab) == wanted:
            return {"index": i}
    return {"label": text}


def execute(page: Page, action: Action) -> ActionResult:
    try:
        kind = action.kind
        if kind in _NEEDS_ID:
            loc = page.locator(f'[data-pf="{action.id}"]').first
            if kind == "click":
                if loc.evaluate("e => e.tagName") == "SELECT":
                    # Clicking a native <select> does nothing visible in headless Chromium; say so
                    # loudly so the model switches to the select action instead of looping.
                    options = loc.evaluate("e => [...e.options].map(o => o.label).slice(0, 12)")
                    return ActionResult(
                        False, f"this is a dropdown: use select with one of {options}"
                    )
                loc.click(timeout=_TIMEOUT_MS)
            elif kind == "type":
                try:
                    loc.fill(action.text, timeout=_TIMEOUT_MS)
                except PlaywrightError:  # not fillable (e.g. contenteditable): type keys
                    loc.click(timeout=_TIMEOUT_MS)
                    page.keyboard.type(action.text)
            else:
                loc.select_option(**_select_target(loc, action.text), timeout=_TIMEOUT_MS)
        elif kind == "scroll":
            page.mouse.wheel(0, -600 if action.text.strip().lower() == "up" else 600)
        elif kind == "back":
            page.go_back(timeout=_TIMEOUT_MS * 3)
        return ActionResult(ok=True)
    except Exception as exc:  # noqa: BLE001 - page-level failures go back to the model
        msg = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        return ActionResult(ok=False, error=msg[:200])
