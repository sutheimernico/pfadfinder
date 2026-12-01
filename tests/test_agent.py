import json
import re

import pytest

from pfadfinder.agent import Agent
from pfadfinder.llm import FakeLLM, LLMError
from pfadfinder.observe import observe

MINIWOB = ".cache/miniwob-plusplus/miniwob/html/miniwob"


def act(kind, id=None, text="", thought="t"):
    return json.dumps({"thought": thought, "kind": kind, "id": id, "text": text})


def ids_of(page):
    return {e.name: e.id for e in observe(page).elements}


def verdict(v, reason="r"):
    return json.dumps({"verdict": v, "reason": reason})


@pytest.mark.browser
def test_success_via_done(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    llm = FakeLLM(
        [
            json.dumps({"subgoals": ["type", "submit"]}),
            act("type", ids["Username"], "ann"),
            act("click", ids["Submit"]),
            act("done", text="ok"),
            verdict("accept"),
        ]
    )
    ep = Agent(llm).run(page, "Sign up as ann")
    assert ep.outcome == "done" and ep.answer == "ok"
    assert ep.plan == ["type", "submit"]
    assert ep.llm_calls == 5 and len(ep.steps) == 3
    assert ep.steps[0].change and "ann" in ep.steps[0].change
    assert page.inner_text("#out") == "sent ann"


@pytest.mark.browser
def test_system_prompt_is_stable_prefix(page, form_url):
    page.goto(form_url)
    llm = FakeLLM([act("scroll", text="down"), act("done")])
    Agent(llm, plan=False, verify=False).run(page, "g")
    systems = {c[0] for c in llm.calls}
    assert len(systems) == 1 and "GOAL" not in systems.pop()


@pytest.mark.browser
def test_invalid_id_recorded_then_recovery(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    llm = FakeLLM([act("click", 9999), act("click", ids["Submit"]), act("done")])
    ep = Agent(llm, plan=False, verify=False).run(page, "g")
    assert ep.invalid_actions == 1
    assert ep.steps[0].action is None and "9999" in ep.steps[0].note
    assert "INVALID" in llm.calls[1][1] and "9999" in llm.calls[1][1]
    assert ep.outcome == "done" and len(ep.steps) == 3


@pytest.mark.browser
def test_verifier_rejection_continues(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    llm = FakeLLM(
        [
            act("done"),
            verdict("reject", "nothing submitted"),
            act("click", ids["Submit"]),
            act("done"),
            verdict("accept"),
        ]
    )
    ep = Agent(llm, plan=False).run(page, "g")
    assert ep.verifier_rejections == 1 and ep.outcome == "done"
    assert "nothing submitted" in llm.calls[2][1]


@pytest.mark.browser
def test_verifier_off_and_max_rejections(page, form_url):
    page.goto(form_url)
    llm = FakeLLM([act("done")])
    ep = Agent(llm, plan=False, verify=False).run(page, "g")
    assert ep.outcome == "done" and ep.llm_calls == 1
    page.goto(form_url)
    llm = FakeLLM([act("done"), verdict("reject"), act("done"), verdict("reject"), act("done")])
    ep = Agent(llm, plan=False, max_rejections=2).run(page, "g")
    assert ep.outcome == "done" and ep.verifier_rejections == 2


@pytest.mark.browser
def test_loop_guard(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    llm = FakeLLM([act("click", ids["Submit"])] * 6)
    ep = Agent(llm, plan=False, verify=False, max_steps=10).run(page, "g")
    assert ep.outcome == "loop" and len(ep.steps) == 4
    assert "repeated" in llm.calls[3][1]


@pytest.mark.browser
def test_max_steps_and_llm_error(page, form_url):
    page.goto(form_url)
    llm = FakeLLM([act("scroll", text="down"), act("scroll", text="up")] * 2)
    ep = Agent(llm, plan=False, verify=False, max_steps=2).run(page, "g")
    assert ep.outcome == "max_steps" and len(ep.steps) == 2
    ep = Agent(FakeLLM([]), plan=False).run(page, "g")
    assert ep.outcome == "error" and ep.meta["error_kind"] == "llm"
    assert issubclass(LLMError, RuntimeError)


@pytest.mark.browser
def test_stop_when_ends_immediately(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    llm = FakeLLM([act("click", ids["Submit"]), act("done")])
    calls = []

    def stop():
        calls.append(1)
        return True

    ep = Agent(llm, plan=False).run(page, "g", stop_when=stop)
    assert ep.outcome == "env_done" and len(ep.steps) == 1 and len(llm.calls) == 1
    assert len(calls) == 1


@pytest.mark.browser
def test_miniwob_click_button(page):
    from pathlib import Path

    f = Path(MINIWOB) / "click-button.html"
    if not f.exists():
        pytest.skip("MiniWoB++ not cached")
    page.goto(f.resolve().as_uri())
    page.evaluate("Math.seedrandom('100'); core.EPISODE_MAX_TIME=3600000; core.startEpisodeReal();")

    def pick(system, prompt):
        want = re.search(r'Click on the "(.+?)" button', page.inner_text("#query")).group(1)
        m = re.search(r'\[(\d+)\] button "' + re.escape(want) + '"', prompt)
        return act("click", int(m.group(1)))

    llm = FakeLLM([pick])
    ep = Agent(llm, plan=False, verify=False).run(
        page, "click", stop_when=lambda: bool(page.evaluate("WOB_DONE_GLOBAL"))
    )
    assert ep.outcome == "env_done"
    assert page.evaluate("WOB_RAW_REWARD_GLOBAL") > 0
    assert "Click on" not in llm.calls[0][1]


@pytest.mark.browser
def test_unparseable_verifier_counts_as_rejection(page, form_url):
    page.goto(form_url)
    llm = FakeLLM([act("done"), "not json at all", act("done"), verdict("accept")])
    ep = Agent(llm, plan=False).run(page, "g")
    assert ep.outcome == "done" and ep.verifier_rejections == 1
    assert "unparseable" in ep.steps[0].note


@pytest.mark.browser
def test_stop_when_polled_after_later_actions(page, form_url):
    page.goto(form_url)
    ids = ids_of(page)
    calls = {"n": 0}

    def stop():
        calls["n"] += 1
        return calls["n"] >= 2  # environment ends after the second action

    llm = FakeLLM([act("type", ids["Username"], "ann"), act("click", ids["Submit"]), act("done")])
    ep = Agent(llm, plan=False, verify=False).run(page, "g", stop_when=stop)
    assert ep.outcome == "env_done" and len(ep.steps) == 2 and ep.llm_calls == 2


@pytest.mark.browser
def test_planner_sees_the_start_page(page, form_url):
    page.goto(form_url)
    llm = FakeLLM([json.dumps({"subgoals": ["a"]}), act("done"), verdict("accept")])
    Agent(llm).run(page, "Sign up")
    planner_prompt = llm.calls[0][1]
    assert "CURRENT PAGE" in planner_prompt and "Username" in planner_prompt
