# ruff: noqa: E501 - prompt strings are kept on long lines on purpose
"""The agent loop: observe -> prompt -> parse -> execute -> change observation."""

from __future__ import annotations

import json
import time
from collections.abc import Callable

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from .actions import InvalidAction, action_schema, execute, parse_action
from .change import describe_change
from .llm import LLM, LLMError
from .observe import observe, render
from .types import Action, Episode, LLMResult, Observation, Step

# Stable prefix: everything goal- or page-specific goes into the user message.
SYSTEM_PROMPT = """You control a web browser to reach a goal. Each turn you see the page as a list of \
elements like [12] button "Submit" and the visible TEXT. Reply with ONE JSON object:
{"kind": "<click|type|select|scroll|back|done|fail>", "id": <number or null>, "text": "<string>", "thought": "<short reason>"}

Rules:
- Use ONLY ids that appear in the ELEMENTS list. Never invent an id.
- click: set id. type: set id of a textbox and text to type. select: set id of a combobox and text to the exact option label.
- To fill a form, type into the textbox first, then click the submit button.
- scroll: text is "down" or "up". back: go to the previous page.
- When the goal is satisfied, answer kind "done". If the goal asks a question, put the answer in text.
- Use fail only if the goal is impossible.
- Do not repeat an action that had no effect; try something different.
- If an earlier step reports an error, fix it instead of repeating it."""

PLANNER_SYSTEM = """You break a browser goal into 2 to 5 short, concrete subgoals, in order, \
using only controls visible on the CURRENT PAGE or reachable from it. A dropdown (combobox) is set \
with a select action, not by clicking it. Reply with ONE JSON object: {"subgoals": ["...", "..."]}."""

VERIFIER_SYSTEM = """You check whether a browser goal has been reached, using only the final page \
shown. Reply with ONE JSON object: {"verdict": "accept" or "reject", "reason": "<one short sentence>"}. \
Check EVERY part of the goal (item, quantity, size, colour, category, address...). Accept only if \
the page shows evidence for all of them; if any part is unconfirmed or contradicted, reject and \
say what is still missing."""

PLAN_SCHEMA = {
    "type": "object",
    "properties": {"subgoals": {"type": "array", "items": {"type": "string"}}},
    "required": ["subgoals"],
}
VERIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["accept", "reject"]},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "reason"],
}


def _loads(raw: str) -> dict:
    start = raw.find("{")
    if start < 0:
        return {}
    try:
        obj, _ = json.JSONDecoder().raw_decode(raw[start:])
    except json.JSONDecodeError:
        return {}
    return obj if isinstance(obj, dict) else {}


def _fmt_action(a: Action) -> str:
    parts = [a.kind]
    if a.id is not None:
        parts.append(f"id={a.id}")
    if a.text:
        parts.append(f'text="{a.text[:60]}"')
    return " ".join(parts)


class Agent:
    def __init__(
        self,
        llm: LLM,
        max_steps: int = 12,
        plan: bool = True,
        change_obs: bool = True,
        verify: bool = True,
        max_rejections: int = 2,
        history: int = 6,
    ) -> None:
        self.llm = llm
        self.max_steps = max_steps
        self.plan = plan
        self.change_obs = change_obs
        self.verify = verify
        self.max_rejections = max_rejections
        self.history = history

    def _call(self, ep: Episode, system: str, prompt: str, schema: dict | None) -> LLMResult:
        res = self.llm.complete(system, prompt, schema)
        ep.llm_calls += 1
        ep.prompt_tokens += res.prompt_tokens
        ep.completion_tokens += res.completion_tokens
        if res.done_reason == "length":
            ep.meta["truncated_calls"] = ep.meta.get("truncated_calls", 0) + 1
        return res

    def _user_prompt(
        self, goal: str, plan: list[str], hist: list[str], notes: list[str], rendered: str
    ) -> str:
        lines = [f"GOAL: {goal}"]
        if plan:
            lines.append("PLAN: " + " | ".join(f"{i + 1}. {s}" for i, s in enumerate(plan)))
        if hist:
            lines.append("RECENT ACTIONS:")
            lines.extend(hist[-self.history :])
        lines.extend(f"NOTE: {n}" for n in notes)
        lines.append("")
        lines.append(rendered)
        lines.append("")
        lines.append("Next action (JSON):")
        return "\n".join(lines)

    def _make_plan(self, ep: Episode, goal: str, rendered: str = "") -> list[str]:
        prompt = f"GOAL: {goal}" + (f"\n\nCURRENT PAGE:\n{rendered}" if rendered else "")
        try:
            res = self._call(ep, PLANNER_SYSTEM, prompt, PLAN_SCHEMA)
        except LLMError as exc:
            ep.meta["plan_error"] = str(exc)
            return []
        subs = _loads(res.text).get("subgoals")
        if not isinstance(subs, list):
            return []
        return [str(s) for s in subs if str(s).strip()][:5]

    def _verify(self, ep: Episode, goal: str, answer: str, rendered: str) -> tuple[bool, str]:
        prompt = f"GOAL: {goal}\nAGENT SAYS: done" + (f' with answer "{answer}"' if answer else "")
        prompt += f"\n\n{rendered}\n\nIs the goal reached? (JSON)"
        res = self._call(ep, VERIFIER_SYSTEM, prompt, VERIFY_SCHEMA)
        data = _loads(res.text)
        if "verdict" not in data:
            # An unreadable verdict is not a pass; it counts as a rejection (capped by
            # max_rejections), so the episode cannot be "verified" by a parse failure.
            return False, "verifier output unparseable"
        accepted = str(data["verdict"]).lower() != "reject"
        return accepted, str(data.get("reason") or "")[:200]

    def run(self, page: Page, goal: str, stop_when: Callable[[], bool] | None = None) -> Episode:
        ep = Episode(goal=goal)
        ep.meta.update(
            max_steps=self.max_steps,
            plan=self.plan,
            change_obs=self.change_obs,
            verify=self.verify,
            truncated_calls=0,
        )
        t0 = time.monotonic()
        try:
            self._loop(ep, page, goal, stop_when)
        except LLMError as exc:
            ep.outcome = "error"
            ep.meta.update(error=str(exc), error_kind="llm")
        except PlaywrightError as exc:
            ep.outcome = "error"
            ep.meta.update(error=f"{type(exc).__name__}: {exc}"[:300], error_kind="env")
        except Exception as exc:  # noqa: BLE001 - one buggy episode must not kill an eval suite
            ep.outcome = "error"
            ep.meta.update(error=f"{type(exc).__name__}: {exc}"[:300], error_kind="agent")
        ep.seconds = time.monotonic() - t0
        return ep

    def _loop(
        self, ep: Episode, page: Page, goal: str, stop_when: Callable[[], bool] | None
    ) -> None:
        obs: Observation = observe(page)
        if self.plan:
            # The planner sees the start page; without it a small model plans generic browsing
            # ("open a search engine") instead of steps on this site.
            ep.plan = self._make_plan(ep, goal, render(obs))
        hist: list[str] = []
        notes: list[str] = []
        rejections = 0
        last_sig: tuple | None = None
        streak = 0
        ep.outcome = "max_steps"

        for index in range(self.max_steps):
            rendered = render(obs)
            prompt = self._user_prompt(goal, ep.plan, hist, notes, rendered)
            notes = []
            res = self._call(ep, SYSTEM_PROMPT, prompt, action_schema(obs))
            step = Step(
                index=index,
                observation=rendered,
                action=None,
                result=None,
                raw=res.text,
                llm_seconds=res.seconds,
            )
            ep.steps.append(step)
            try:
                action = parse_action(res.text, obs)
            except InvalidAction as exc:
                ep.invalid_actions += 1
                step.note = f"invalid action: {exc}"
                hist.append(f"{index + 1}. INVALID ACTION: {exc}. Choose a valid one.")
                continue
            step.action = action

            sig = (action.kind, action.id, action.text)
            streak = streak + 1 if sig == last_sig else 1
            last_sig = sig
            if streak >= 4:
                step.note = "loop: same action 4 times"
                ep.outcome = "loop"
                return
            if streak == 3:
                warning = "You repeated the same action 3 times. Try something different."
                notes.append(warning)
                step.note = warning

            step.result = execute(page, action)
            if stop_when is not None and stop_when():
                ep.outcome = "env_done"
                return

            if action.kind == "fail":
                ep.outcome = "fail"
                ep.answer = action.text
                return
            if action.kind == "done":
                if self.verify and rejections < self.max_rejections:
                    accepted, reason = self._verify(ep, goal, action.text, rendered)
                    if not accepted:
                        rejections += 1
                        ep.verifier_rejections += 1
                        step.note = f"verifier rejected: {reason}"
                        hist.append(
                            f"{index + 1}. done -> REJECTED by verifier: {reason} "
                            "Keep working on the goal."
                        )
                        continue
                    step.note = f"verifier accepted: {reason}".strip()
                ep.outcome = "done"
                ep.answer = action.text
                return

            new_obs = observe(page)
            line = f"{index + 1}. {_fmt_action(action)} -> "
            line += "ok" if step.result.ok else f"ERROR: {step.result.error}"
            if self.change_obs:
                step.change = describe_change(obs, new_obs)
                line += f". {step.change}"
            hist.append(line)
            obs = new_obs
