import json

import pytest

from pfadfinder.envs import kiosk, miniwob
from pfadfinder.eval import classify_failure, read_rows, run_suite, summarize, wilson_ci
from pfadfinder.report import build_summary, render_report
from pfadfinder.types import Action, ActionResult, Episode, Step


def test_wilson_known_values():
    lo, hi = wilson_ci(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)
    lo, hi = wilson_ci(0, 10)
    assert lo == 0.0 and hi == pytest.approx(0.2775, abs=1e-3)
    lo, hi = wilson_ci(10, 10)
    assert lo == pytest.approx(0.7225, abs=1e-3) and hi == 1.0
    lo, hi = wilson_ci(61, 100)
    assert lo == pytest.approx(0.5124, abs=1e-3) and hi == pytest.approx(0.7003, abs=1e-3)
    assert wilson_ci(0, 0) == (0.0, 1.0)


def _step(valid=True):
    return Step(
        0, "obs", Action("click", 1) if valid else None, ActionResult(True) if valid else None
    )


def _ep(outcome, steps=None, **meta):
    return Episode(goal="g", outcome=outcome, steps=steps or [_step()], meta=meta)


@pytest.mark.parametrize(
    "ep, success, reward, env_done, expected",
    [
        (_ep("done"), True, 1.0, True, ""),
        (_ep("env_done"), False, -1.0, True, "env_fail"),
        (_ep("env_done"), False, 0.0, True, "env_fail"),
        (_ep("done"), False, 0.0, False, "premature_done"),
        (_ep("fail"), False, 0.0, False, "gave_up"),
        (_ep("loop"), False, 0.0, False, "loop"),
        (_ep("max_steps"), False, 0.0, False, "max_steps"),
        (
            _ep("max_steps", [_step(), _step(False), _step(False)]),
            False,
            0.0,
            False,
            "invalid_action",
        ),
        (_ep("max_steps", [_step(False), _step()]), False, 0.0, False, "max_steps"),
        (_ep("error"), False, 0.0, False, "env_error"),
        (_ep("error", failure_hint="llm_error"), False, 0.0, False, "llm_error"),
        (_ep("error", failure_hint="timeout"), False, 0.0, False, "timeout"),
    ],
)
def test_classify_failure(ep, success, reward, env_done, expected):
    assert classify_failure(ep, success, reward, env_done) == expected


def test_summarize_metrics():
    base = dict(
        prompt_tokens=100, completion_tokens=20, invalid_actions=0, failure_class="", success=True
    )
    rows = [
        {**base, "steps": 2, "seconds": 10.0},
        {**base, "steps": 4, "seconds": 20.0},
        {**base, "steps": 10, "seconds": 30.0, "success": False, "failure_class": "loop",
         "invalid_actions": 2},
    ]  # fmt: skip
    s = summarize(rows)
    assert (s["n"], s["successes"], s["median_steps"]) == (3, 2, 4)
    assert s["mean_seconds"] == pytest.approx(20.0) and s["mean_seconds_success"] == 15.0
    assert s["mean_tokens"] == 120 and s["invalid_rate"] == pytest.approx(2 / 16)
    assert s["failures"] == {"loop": 1}


class ClickTestAgent:
    """Stub with Agent's run signature: solves MiniWoB click-test by clicking the button."""

    calls = 0

    def run(self, page, goal, stop_when=None):
        type(self).calls += 1
        page.click("#subbtn")
        assert stop_when is not None and stop_when()
        return Episode(goal=goal, outcome="env_done", steps=[_step()], llm_calls=1,
                       prompt_tokens=50, completion_tokens=5, seconds=0.5)  # fmt: skip


class LazyAgent:
    def run(self, page, goal, stop_when=None):
        return Episode(goal=goal, outcome="done", steps=[_step()], answer="x")


@pytest.mark.browser
def test_run_suite_row_trace_and_resume(tmp_path, browser):
    ClickTestAgent.calls = 0
    cfg = {"model": "stub", "plan": False}
    rows = run_suite(
        "miniwob", ["click-test"], [0, 1], ClickTestAgent, tmp_path, config=cfg, browser=browser
    )
    assert len(rows) == 2 and ClickTestAgent.calls == 2
    r = rows[0]
    assert r["success"] and r["raw_reward"] > 0 and r["failure_class"] == ""
    assert r["steps"] == 1 and r["llm_calls"] == 1 and r["prompt_tokens"] == 50
    trace = json.loads((tmp_path / r["trace"]).read_text())
    assert trace["episode"]["goal"] and cfg.items() <= trace["config"].items()
    assert trace["config"]["code_version"] == r["config"]["code_version"]
    assert (tmp_path / "traces/click-test__0.json").exists()
    # resume: nothing re-run, file unchanged
    rows2 = run_suite(
        "miniwob", ["click-test"], [0, 1], ClickTestAgent, tmp_path, config=cfg, browser=browser
    )
    assert ClickTestAgent.calls == 2 and len(rows2) == 2
    assert len(read_rows(tmp_path / "results.jsonl")) == 2
    # a different config is a different key
    run_suite(
        "miniwob",
        ["click-test"],
        [0],
        ClickTestAgent,
        tmp_path,
        config={**cfg, "plan": True},
        browser=browser,
    )
    assert ClickTestAgent.calls == 3 and len(read_rows(tmp_path / "results.jsonl")) == 3
    assert (tmp_path / "traces/click-test__0.json").exists()
    assert len(list((tmp_path / "traces").glob("click-test__0__*.json"))) == 1


@pytest.mark.browser
def test_premature_done_and_timeout(tmp_path, browser):
    rows = run_suite("miniwob", ["click-test"], [0], LazyAgent, tmp_path / "a", browser=browser)
    assert not rows[0]["success"] and rows[0]["failure_class"] == "premature_done"

    class Polling:
        def run(self, page, goal, stop_when=None):
            stop_when()
            return Episode(goal=goal, outcome="env_done", steps=[_step()])

    rows = run_suite(
        "miniwob", ["click-test"], [0], Polling, tmp_path / "b", timeout=-1, browser=browser
    )
    assert rows[0]["failure_class"] == "timeout" and rows[0]["outcome"] == "error"


@pytest.mark.browser
def test_agent_exception_becomes_llm_error(tmp_path, browser):
    import httpx

    class Boom:
        def run(self, page, goal, stop_when=None):
            raise httpx.ConnectError("ollama down")

    rows = run_suite("kiosk", ["add-jacket"], [0], Boom, tmp_path, browser=browser)
    assert rows[0]["failure_class"] == "llm_error" and "ollama down" in rows[0]["error"]


def _synthetic_rows():
    def row(task, seed, ok, fc, plan):
        return {
            "task": task, "seed": seed, "suite": "kiosk", "config": {"model": "m", "plan": plan},
            "outcome": "done" if ok else "max_steps", "success": ok, "raw_reward": float(ok),
            "steps": 5, "seconds": 12.0, "llm_calls": 5, "prompt_tokens": 900,
            "completion_tokens": 80, "invalid_actions": 1, "verifier_rejections": 0,
            "failure_class": fc, "trace": f"traces/{task}__{seed}.json",
        }  # fmt: skip

    return [row("a", 0, True, "", True), row("b", 0, False, "loop", True),
            row("a", 0, False, "max_steps", False)]  # fmt: skip


def test_report_rendering(tmp_path):
    rows = _synthetic_rows()
    (tmp_path / "traces").mkdir()
    ep = Episode(
        goal="Do </script> things", plan=["one", "two"], outcome="done",
        steps=[
            Step(0, "[1] button Go", Action("click", 1, thought="press go"), ActionResult(True),
                 change="URL changed", note="verifier: ok")
        ],
    )  # fmt: skip
    from dataclasses import asdict

    (tmp_path / "traces/a__0.json").write_text(
        json.dumps({"task": "a", "seed": 0, "episode": asdict(ep)}), encoding="utf-8"
    )
    (tmp_path / "results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    summary, trace = render_report(tmp_path)
    md = summary.read_text()
    assert (
        "Suite: kiosk" in md and "| loop |" in md and "delta vs baseline" in md and "-50 pp" in md
    )
    assert "m plan=on" in md and "m plan=off" in md and "Baseline for deltas: **m plan=on**" in md
    html = trace.read_text()
    assert "press go" in html and "</script> things" not in html  # escaped inside JSON payload
    assert "Observation" in html
    assert "https://" not in html and "cdn" not in html.lower()
    assert "Per task" in build_summary(rows)


@pytest.mark.browser
def test_miniwob_env(page):
    goal = miniwob.reset(page, "click-test", 0)
    assert goal and not miniwob.done(page) and miniwob.raw_reward(page) == 0
    assert miniwob.reset(page, "click-test", 0) == goal
    page.click("#subbtn")
    assert miniwob.done(page) and miniwob.raw_reward(page) == 1.0
    miniwob.reset(page, "click-test", 1)
    page.click("#wrap", position={"x": 1, "y": 1})  # miss the button
    assert not miniwob.done(page)


def test_miniwob_core_tasks_exist():
    assert len(miniwob.MINIWOB_CORE) == 24
    for t in miniwob.MINIWOB_CORE:
        assert (miniwob.ROOT / f"{t}.html").exists(), t


def test_kiosk_tasks_frozen_shape():
    tasks = kiosk.load_tasks()
    assert len(tasks) == 8 and len({t["id"] for t in tasks}) == 8
    for t in tasks:
        assert {"id", "goal", "start", "check", "max_steps"} <= set(t)


def test_agent_recorded_error_kind_drives_failure_class():
    from pfadfinder.eval import classify_failure
    from pfadfinder.types import Episode

    for kind, expected in [("llm", "llm_error"), ("agent", "agent_error"), ("env", "env_error")]:
        ep = Episode(goal="g", outcome="error", meta={"error_kind": kind})
        assert classify_failure(ep, success=False) == expected


# --- review round 2 -------------------------------------------------------------------------


@pytest.mark.browser
def test_resume_key_includes_code_version(tmp_path, browser, monkeypatch):
    from pfadfinder import agent as agent_mod
    from pfadfinder.eval import code_version

    ClickTestAgent.calls = 0
    cfg = {"model": "stub"}
    run_suite("miniwob", ["click-test"], [0], ClickTestAgent, tmp_path, config=cfg, browser=browser)
    assert ClickTestAgent.calls == 1
    v1 = code_version()
    monkeypatch.setattr(agent_mod, "SYSTEM_PROMPT", agent_mod.SYSTEM_PROMPT + " changed")
    assert code_version() != v1
    run_suite("miniwob", ["click-test"], [0], ClickTestAgent, tmp_path, config=cfg, browser=browser)
    assert ClickTestAgent.calls == 2  # prompt change: old row is not reused
    versions = {r["config"]["code_version"] for r in read_rows(tmp_path / "results.jsonl")}
    assert len(versions) == 2


def test_code_version_covers_llm_options_and_tasks(monkeypatch):
    from pfadfinder.eval import code_version

    assert code_version({"num_ctx": 8192}) != code_version({"num_ctx": 4096})
    assert code_version({"temperature": 0.0}) != code_version({"temperature": 0.7})
    monkeypatch.setattr(kiosk.TASKS_FILE.__class__, "read_text", lambda self, **kw: "x")
    assert code_version() != ""


@pytest.mark.browser
def test_infra_failures_are_rerun_on_resume(tmp_path, browser):
    import httpx

    class Boom:
        def run(self, page, goal, stop_when=None):
            raise httpx.ConnectError("down")

    cfg = {"model": "stub"}
    rows = run_suite("miniwob", ["click-test"], [0], Boom, tmp_path, config=cfg, browser=browser)
    assert rows[0]["failure_class"] == "llm_error"
    ClickTestAgent.calls = 0
    rows = run_suite(
        "miniwob", ["click-test"], [0], ClickTestAgent, tmp_path, config=cfg, browser=browser
    )
    assert ClickTestAgent.calls == 1 and rows[0]["success"]
    on_disk = read_rows(tmp_path / "results.jsonl")
    assert len(on_disk) == 1 and on_disk[0]["success"]  # the infra row was dropped, not kept


def test_summarize_separates_infra():
    base = dict(prompt_tokens=10, completion_tokens=1, invalid_actions=0, steps=1, seconds=1.0)
    rows = [
        {**base, "task": "a", "success": True, "failure_class": ""},
        {**base, "task": "b", "success": False, "failure_class": "loop"},
        {**base, "task": "b", "success": False, "failure_class": "timeout"},
        {**base, "task": "c", "success": False, "failure_class": "llm_error",
         "truncated_calls": 2},
    ]  # fmt: skip
    s = summarize(rows)
    assert (s["n"], s["infra"], s["n_non_infra"], s["unique_tasks"]) == (4, 2, 2, 3)
    assert s["rate"] == 0.25 and s["rate_non_infra"] == 0.5 and s["truncated_calls"] == 2


def test_newcombe_ci_known_value():
    from pfadfinder.eval import newcombe_diff_ci

    lo, hi = newcombe_diff_ci(56, 70, 48, 80)  # Newcombe 1998 example 1: 0.2 [0.0524, 0.3339]
    assert lo == pytest.approx(0.0524, abs=2e-3) and hi == pytest.approx(0.3339, abs=2e-3)
    lo, hi = newcombe_diff_ci(5, 10, 5, 10)
    assert lo < 0 < hi


def test_config_labels_name_every_differing_key():
    from pfadfinder.eval import config_labels

    a = {"model": "m", "plan": True, "max_steps": 10, "history": 6}
    b = {**a, "max_steps": 12}
    c = {**a, "history": 3, "verify": False}
    la, lb, lc = config_labels([a, b, c])
    assert "max_steps=10" in la and "max_steps=12" in lb and "history=3" in lc
    assert "verify=off" in lc and len({la, lb, lc}) == 3
    assert "plan" not in la  # identical across groups: not part of the label


def _grp(label_cfg, results):
    return [
        {
            "task": f"t{i}",
            "seed": 0,
            "suite": "kiosk",
            "config": label_cfg,
            "outcome": "done",
            "success": ok,
            "raw_reward": 0.0,
            "steps": 3,
            "seconds": 1.0,
            "llm_calls": 3,
            "prompt_tokens": 10,
            "completion_tokens": 2,
            "invalid_actions": 0,
            "verifier_rejections": 0,
            "failure_class": "" if ok else "loop",
            "truncated_calls": 1,
            "trace": "",
        }  # fmt: skip
        for i, ok in enumerate(results)
    ]


def test_summary_baseline_delta_ci_and_pairs():
    base = _grp({"model": "m", "max_steps": 8}, [True, False, True, False, False])
    other = _grp({"model": "m", "max_steps": 12}, [True, True, True, False])
    md = build_summary(base + other)
    assert "Baseline for deltas: **m max_steps=8** (5 episodes)" in md
    assert "m max_steps=12" in md and "n.s." in md  # tiny n: interval spans 0
    assert "paired n=4: 1 wins / 0 losses" in md
    assert "fixed task set" in md and "temperature 0" in md and "uncached prompt tokens" in md
    md2 = build_summary(base + other, baseline="m max_steps=12")
    assert "Baseline for deltas: **m max_steps=12**" in md2
    # strong effect: CI excludes 0, no n.s.
    big = _grp({"model": "m", "max_steps": 12}, [True] * 40)
    weak = _grp({"model": "m", "max_steps": 8}, [False] * 40)
    row = [
        ln
        for ln in build_summary(big + weak, baseline="m max_steps=8").splitlines()
        if "m max_steps=12 |" in ln
    ][0]
    assert "n.s." not in row and "+100 pp" in row


@pytest.mark.browser
def test_deadline_semantics(tmp_path, browser):
    # success stays success after the deadline; flagged, not relabelled
    rows = run_suite(
        "miniwob", ["click-test"], [0], ClickTestAgent, tmp_path / "a", timeout=-1, browser=browser
    )
    assert rows[0]["success"] and rows[0]["failure_class"] == "" and rows[0]["over_deadline"]
    assert rows[0]["agent_outcome"] == "env_done"
    # slow agent that never polls stop_when: real outcome kept, not labelled timeout
    rows = run_suite(
        "miniwob", ["click-test"], [0], LazyAgent, tmp_path / "b", timeout=-1, browser=browser
    )
    assert rows[0]["failure_class"] == "premature_done" and rows[0]["over_deadline"]
    assert rows[0]["agent_outcome"] == "done"


def test_ollama_http_timeout_capped_by_deadline(monkeypatch):
    import time

    import httpx

    from pfadfinder.llm import LLMError, OllamaLLM

    seen = {}

    def fake_post(url, json, timeout):
        seen["timeout"] = timeout
        return httpx.Response(
            200, request=httpx.Request("POST", url),
            json={"response": "{}", "done_reason": "length"},
        )  # fmt: skip

    monkeypatch.setattr(httpx, "post", fake_post)
    llm = OllamaLLM("m", timeout=900)
    res = llm.complete("s", "p", None)
    assert seen["timeout"] == 300 and res.done_reason == "length"
    llm.deadline = time.monotonic() + 20
    llm.complete("s", "p", None)
    assert 0 < seen["timeout"] <= 20
    llm.deadline = time.monotonic() - 1
    with pytest.raises(LLMError):
        llm.complete("s", "p", None)
    assert llm.deadline_hit


@pytest.mark.browser
def test_deadline_hit_by_llm_is_labelled_timeout(tmp_path, browser):
    from pfadfinder.agent import Agent
    from pfadfinder.llm import OllamaLLM

    llm = OllamaLLM("m")
    rows = run_suite(
        "kiosk", ["add-jacket"], [0], lambda: Agent(llm, plan=False, verify=False), tmp_path,
        timeout=-1, browser=browser,
    )  # fmt: skip
    assert rows[0]["failure_class"] == "timeout" and rows[0]["over_deadline"]
    assert rows[0]["agent_outcome"] == "error"
    assert rows[0]["config"]["llm"]["num_predict"] == 320


@pytest.mark.browser
def test_agent_counts_truncated_calls(page, form_url):
    from pfadfinder.agent import Agent
    from pfadfinder.types import LLMResult

    class Cut:
        def complete(self, system, prompt, schema):
            return LLMResult(
                text='{"kind":"fail","id":null,"text":"x","thought":""}', done_reason="length"
            )

    page.goto(form_url)
    ep = Agent(Cut(), plan=False, verify=False).run(page, "g")
    assert ep.meta["truncated_calls"] == 1


def test_trace_viewer_redacts_local_file_paths():
    from pfadfinder.report import redact_local_paths

    obs = '"observation": "URL: file:///home/someone/private/pfadfinder/.cache/miniwob/x.html"'
    kiosk = "file:///tmp/wt/pfadfinder-clickable/sites/kiosk/index.html"
    assert redact_local_paths(obs) == '"observation": "URL: file://$REPO/.cache/miniwob/x.html"'
    assert redact_local_paths(kiosk) == "file://$REPO/sites/kiosk/index.html"
    assert redact_local_paths("https://en.wikipedia.org/wiki/X") == "https://en.wikipedia.org/wiki/X"


def test_code_version_ignores_commits_outside_src_and_sites(monkeypatch):
    from pfadfinder import eval as eval_mod

    calls = []

    def fake_git(*args):
        calls.append(args)
        return "tree-hash\n" if args[0] == "rev-parse" else ""

    monkeypatch.setattr(eval_mod, "_git", fake_git)
    eval_mod.code_version()
    assert ("rev-parse", "HEAD:src", "HEAD:sites") in calls
    assert ("rev-parse", "HEAD") not in calls
