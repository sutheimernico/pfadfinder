"""Evaluation harness: run an agent over a suite, write results.jsonl + traces, compute metrics."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import subprocess
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from pfadfinder.envs import kiosk, miniwob
from pfadfinder.types import Episode

FAILURE_CLASSES = [
    "env_fail", "premature_done", "invalid_action", "loop", "max_steps", "gave_up",
    "env_error", "llm_error", "agent_error", "timeout",
]  # fmt: skip


INFRA_CLASSES = ("llm_error", "env_error", "agent_error", "timeout")  # not the agent's fault
_REPO = Path(__file__).resolve().parents[2]


def _git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=_REPO, capture_output=True, text=True, timeout=10, check=False
        )
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def llm_options(agent: Any) -> dict:
    """Generation options of the agent's LLM (empty for stubs); part of the resume key."""
    llm = getattr(agent, "llm", None)
    llm = getattr(llm, "inner", llm)
    return {
        k: getattr(llm, k)
        for k in ("num_ctx", "num_predict", "temperature", "think")
        if hasattr(llm, k)
    }


def code_version(opts: dict | None = None) -> str:
    """Short hash over everything that changes agent behaviour but is not a CLI flag.

    The committed trees of src/ and sites/ (not HEAD: a docs-only commit must not force a rerun)
    plus their uncommitted diff (so edits between commits count),
    the three prompts, the frozen kiosk tasks, observation limits and LLM options.
    """
    import inspect

    from pfadfinder import agent as agent_mod
    from pfadfinder.observe import observe

    sig = inspect.signature(observe).parameters
    parts = [
        _git("rev-parse", "HEAD:src", "HEAD:sites").strip(),
        _git("diff", "HEAD", "--", "src", "sites"),
        agent_mod.SYSTEM_PROMPT,
        agent_mod.PLANNER_SYSTEM,
        agent_mod.VERIFIER_SYSTEM,
        kiosk.TASKS_FILE.read_text(encoding="utf-8"),
        f"max_elements={sig['max_elements'].default} text_chars={sig['text_chars'].default}",
        json.dumps(opts or {}, sort_keys=True),
    ]
    return hashlib.sha1("\x00".join(parts).encode()).hexdigest()[:10]


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n <= 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def newcombe_diff_ci(s1: int, n1: int, s2: int, n2: int, z: float = 1.96) -> tuple[float, float]:
    """Newcombe hybrid score interval (method 10) for p1 - p2."""
    if n1 <= 0 or n2 <= 0:
        return (-1.0, 1.0)
    p1, p2 = s1 / n1, s2 / n2
    l1, u1 = wilson_ci(s1, n1, z)
    l2, u2 = wilson_ci(s2, n2, z)
    d = p1 - p2
    return (
        d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2),
        d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2),
    )


def _last_steps_invalid(ep: Episode) -> bool:
    steps = ep.steps
    if not steps or steps[-1].action is not None:
        return False
    return len(steps) < 2 or steps[-2].action is None


def classify_failure(
    ep: Episode, success: bool, raw_reward: float | None = None, env_done: bool = False
) -> str:
    """Rule-based failure class; empty string for successful episodes."""
    if success:
        return ""
    hint = ep.meta.get("failure_hint")
    if hint in ("timeout", "llm_error", "env_error"):
        return hint
    if ep.outcome == "error":
        # The agent records why it stopped; only unknown errors fall back to env_error.
        return {"llm": "llm_error", "agent": "agent_error"}.get(
            ep.meta.get("error_kind", ""), "env_error"
        )
    if env_done and raw_reward is not None and raw_reward <= 0:
        return "env_fail"
    if ep.outcome == "done":
        return "premature_done"
    if ep.outcome == "fail":
        return "gave_up"
    if ep.outcome == "loop":
        return "loop"
    if _last_steps_invalid(ep):
        return "invalid_action"
    if ep.outcome == "env_done":
        return "env_fail"
    return "max_steps"


def summarize(rows: list[dict]) -> dict[str, Any]:
    n = len(rows)
    ok = [r for r in rows if r["success"]]
    lo, hi = wilson_ci(len(ok), n)
    infra = [r for r in rows if r.get("failure_class") in INFRA_CLASSES]
    n_clean = n - len(infra)
    clo, chi = wilson_ci(len(ok), n_clean)

    def mean(xs: list[float]) -> float:
        return sum(xs) / len(xs) if xs else 0.0

    def tokens(r: dict) -> int:
        return r["prompt_tokens"] + r["completion_tokens"]

    total_steps = sum(r["steps"] for r in rows)
    return {
        "n": n,
        "successes": len(ok),
        "rate": len(ok) / n if n else 0.0,
        "ci_low": lo,
        "ci_high": hi,
        "unique_tasks": len({r.get("task") for r in rows}),
        "infra": len(infra),
        "n_non_infra": n_clean,
        "rate_non_infra": len(ok) / n_clean if n_clean else 0.0,
        "ci_low_non_infra": clo,
        "ci_high_non_infra": chi,
        "truncated_calls": sum(r.get("truncated_calls", 0) for r in rows),
        "over_deadline": sum(1 for r in rows if r.get("over_deadline")),
        "mean_prompt_tokens": mean([r["prompt_tokens"] for r in rows]),
        "mean_prompt_tokens_success": mean([r["prompt_tokens"] for r in ok]),
        "mean_completion_tokens": mean([r["completion_tokens"] for r in rows]),
        "median_steps": statistics.median([r["steps"] for r in rows]) if rows else 0,
        "mean_seconds": mean([r["seconds"] for r in rows]),
        "mean_seconds_success": mean([r["seconds"] for r in ok]),
        "mean_tokens": mean([tokens(r) for r in rows]),
        "mean_tokens_success": mean([tokens(r) for r in ok]),
        "invalid_rate": sum(r["invalid_actions"] for r in rows) / total_steps
        if total_steps
        else 0.0,
        "failures": dict(Counter(r["failure_class"] for r in rows if r["failure_class"])),
    }


def config_key(config: dict) -> str:
    return json.dumps(config, sort_keys=True)


def config_label(config: dict) -> str:
    parts = [str(config["model"])] if "model" in config else []
    for k in ("plan", "change_obs", "verify"):
        if k in config:
            parts.append(f"{k}={'on' if config[k] else 'off'}")
    return " ".join(parts) or "default"


def _flatten(config: dict, prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for k, v in config.items():
        if isinstance(v, dict):
            flat.update(_flatten(v, f"{prefix}{k}."))
        else:
            flat[f"{prefix}{k}"] = v
    return flat


def config_labels(configs: list[dict]) -> list[str]:
    """One label per config: the model plus every key whose value differs between them."""
    if len(configs) <= 1:
        return [config_label(c) for c in configs]
    flats = [_flatten(c) for c in configs]
    keys = list(dict.fromkeys(k for f in flats for k in f))
    varying = [k for k in keys if len({json.dumps(f.get(k), sort_keys=True) for f in flats}) > 1]
    labels = []
    for f in flats:
        parts = [str(f["model"])] if "model" in f else []
        for k in varying:
            if k == "model":
                continue
            v = f.get(k, "-")
            parts.append(f"{k}={'on' if v is True else 'off' if v is False else v}")
        labels.append(" ".join(parts) or "default")
    return labels


def read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _trace_path(traces: Path, task: str, seed: Any, config: dict) -> Path:
    plain = traces / f"{task}__{seed}.json"
    if plain.exists():
        try:
            if config_key(json.loads(plain.read_text())["config"]) != config_key(config):
                digest = hashlib.sha1(config_key(config).encode()).hexdigest()[:6]
                return traces / f"{task}__{seed}__{digest}.json"
        except (ValueError, KeyError):
            pass
    return plain


def _failure_hint(exc: Exception) -> str:
    name = f"{type(exc).__module__}.{type(exc).__name__}".lower()
    return "llm_error" if ("httpx" in name or "llm" in name or "ollama" in name) else "env_error"


def run_episode(
    browser, suite: str, task: str, seed: Any, agent, timeout: float
) -> tuple[Episode, bool, float, bool]:
    """Returns (episode, success, raw_reward, env_done)."""
    ctx = browser.new_context(viewport={"width": 1024, "height": 768})
    page = ctx.new_page()
    t0 = time.monotonic()
    deadline = t0 + timeout
    timed_out = {"v": False}
    # The LLM wrapper caps each HTTP call at the time left, so one slow call cannot overrun.
    llm = getattr(agent, "llm", None)
    if llm is not None and hasattr(llm, "deadline"):
        llm.deadline = deadline
        llm.deadline_hit = False
    goal = task
    success, reward, env_done = False, 0.0, False
    try:
        if suite == "miniwob":
            goal = miniwob.reset(page, task, seed)
            kt = None
        else:
            kt = kiosk.get_task(task)
            goal = kiosk.reset(page, kt)

        def stop_when() -> bool:
            if time.monotonic() > deadline:
                timed_out["v"] = True
                return True
            return suite == "miniwob" and miniwob.done(page)

        try:
            ep = agent.run(page, goal, stop_when=stop_when)
        except Exception as exc:  # noqa: BLE001 - classify instead of crashing the whole run
            ep = Episode(goal=goal, outcome="error")
            ep.meta["error"] = f"{type(exc).__name__}: {exc}"
            ep.meta["failure_hint"] = _failure_hint(exc)
        try:
            if suite == "miniwob":
                env_done = miniwob.done(page)
                reward = miniwob.raw_reward(page) if env_done else 0.0
                success = env_done and reward > 0
            else:
                success = kiosk.success(page, kt)
                reward = 1.0 if success else 0.0
        except Exception as exc:  # noqa: BLE001
            ep.meta.setdefault("error", f"env check failed: {exc}")
            ep.meta.setdefault("failure_hint", "env_error")
    except Exception as exc:  # noqa: BLE001 - reset failures
        ep = Episode(goal=goal, outcome="error")
        ep.meta["error"] = f"{type(exc).__name__}: {exc}"
        ep.meta["failure_hint"] = "env_error"
    finally:
        ctx.close()
        if llm is not None and hasattr(llm, "deadline"):
            llm.deadline = None
    elapsed = time.monotonic() - t0
    if not ep.seconds:
        ep.seconds = elapsed
    ep.meta["agent_outcome"] = ep.outcome  # what the agent itself concluded, before any relabel
    fired = timed_out["v"] or bool(getattr(llm, "deadline_hit", False))
    if fired or elapsed > timeout:
        ep.meta["over_deadline"] = True
    # Env state is the truth: success stays success. `timeout` only if the deadline really fired.
    if not success and fired:
        ep.outcome = "error"
        ep.meta["failure_hint"] = "timeout"
    return ep, success, reward, env_done


def run_suite(
    suite: str,
    tasks: list[str],
    seeds: list[int],
    agent_factory: Callable[[], Any],
    out_dir: str | Path,
    config: dict | None = None,
    timeout: float = 600.0,
    headless: bool = True,
    on_episode: Callable[[dict], None] | None = None,
    use_task_max_steps: bool = False,
    browser: Any = None,
) -> list[dict]:
    """Run every (task, seed); append one JSONL row per episode; skip rows already done.

    Pass an existing Playwright `browser` to reuse it (tests); otherwise Chromium is launched once.
    """
    if suite not in ("miniwob", "kiosk"):
        raise ValueError(f"unknown suite: {suite}")
    config = dict(config or {})
    out = Path(out_dir)
    (out / "traces").mkdir(parents=True, exist_ok=True)
    results = out / "results.jsonl"
    probe = agent_factory()
    llm_opts = llm_options(probe)
    if llm_opts:
        config["llm"] = llm_opts
    config["code_version"] = code_version(llm_opts)
    key = config_key(config)
    wanted = {(t, s) for t in tasks for s in seeds}
    existing: dict[tuple, dict] = {}
    kept: list[dict] = []
    dropped = False
    for r in read_rows(results):
        same = r["suite"] == suite and config_key(r["config"]) == key
        if same and r.get("failure_class") in INFRA_CLASSES and (r["task"], r["seed"]) in wanted:
            dropped = True  # infrastructure failure: rerun instead of freezing it
            continue
        kept.append(r)
        if same:
            existing[(r["task"], r["seed"])] = r
    if dropped:
        results.write_text("".join(json.dumps(r) + "\n" for r in kept), encoding="utf-8")
    rows: list[dict] = []
    pw_ctx = None
    if browser is None:
        pw_ctx = sync_playwright().start()
        browser = pw_ctx.chromium.launch(headless=headless)
    try:
        for task in tasks:
            for seed in seeds:
                if (task, seed) in existing:
                    rows.append(existing[(task, seed)])
                    continue
                agent = agent_factory()
                if use_task_max_steps and suite == "kiosk" and hasattr(agent, "max_steps"):
                    agent.max_steps = kiosk.get_task(task)["max_steps"]
                ep, ok, reward, env_done = run_episode(browser, suite, task, seed, agent, timeout)
                row = {
                    "task": task, "seed": seed, "suite": suite, "config": config,
                    "outcome": ep.outcome, "success": ok, "raw_reward": reward,
                    "steps": len(ep.steps), "seconds": round(ep.seconds, 2),
                    "llm_calls": ep.llm_calls, "prompt_tokens": ep.prompt_tokens,
                    "completion_tokens": ep.completion_tokens,
                    "invalid_actions": ep.invalid_actions,
                    "verifier_rejections": ep.verifier_rejections,
                    "failure_class": classify_failure(ep, ok, reward, env_done),
                    "truncated_calls": ep.meta.get("truncated_calls", 0),
                    "agent_outcome": ep.meta.get("agent_outcome", ep.outcome),
                    "over_deadline": bool(ep.meta.get("over_deadline")),
                }  # fmt: skip
                tpath = _trace_path(out / "traces", task, seed, config)
                row["trace"] = f"traces/{tpath.name}"
                if ep.meta.get("error"):
                    row["error"] = ep.meta["error"]
                tpath.write_text(
                    json.dumps({"task": task, "seed": seed, "suite": suite, "config": config,
                                "success": ok, "failure_class": row["failure_class"],
                                "episode": asdict(ep)}, indent=1, default=str),
                    encoding="utf-8",
                )  # fmt: skip
                with results.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row) + "\n")
                rows.append(row)
                if on_episode:
                    on_episode(row)
    finally:
        if pw_ctx is not None:
            browser.close()
            pw_ctx.stop()
    return rows
