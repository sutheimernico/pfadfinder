"""Command line: pfadfinder run | eval | report."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from pfadfinder.envs import kiosk, miniwob


def _build_agent(args: argparse.Namespace, suite: str | None, llm=None):
    # Imported lazily so report/eval-helpers work without a running Ollama or agent module.
    from pfadfinder.agent import Agent
    from pfadfinder.llm import OllamaLLM

    llm = llm or OllamaLLM(args.model, host=args.host)
    flags = _flags(args, suite)
    return Agent(
        llm, max_steps=args.max_steps, plan=flags["plan"], change_obs=flags["change_obs"],
        verify=flags["verify"],
    )  # fmt: skip


def _flags(args: argparse.Namespace, suite: str | None) -> dict[str, bool]:
    default = suite != "miniwob"  # v1.1: planner and verifier only pay off on multi-page tasks
    pick = lambda v, d: d if v is None else v  # noqa: E731
    return {
        "plan": pick(args.plan, default),
        "change_obs": pick(args.change_obs, True),
        "verify": pick(args.verify, default),
    }


def _add_agent_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--host", default="http://127.0.0.1:11434")
    p.add_argument("--max-steps", type=int, default=None)
    for name, dest in (("plan", "plan"), ("change", "change_obs"), ("verify", "verify")):
        p.add_argument(f"--{name}", dest=dest, action="store_true", default=None)
        p.add_argument(f"--no-{name}", dest=dest, action="store_false")


class _PrintingLLM:
    """Wraps an LLM and prints every model answer as it arrives (live view for `run`)."""

    def __init__(self, inner):
        self.inner = inner
        self.n = 0

    def complete(self, system, prompt, schema=None):
        res = self.inner.complete(system, prompt, schema)
        self.n += 1
        text = res.text.strip().replace("\n", " ")
        print(f"[call {self.n}, {res.seconds:.1f}s] {text[:300]}", flush=True)
        return res


def cmd_run(args: argparse.Namespace) -> int:
    from playwright.sync_api import sync_playwright

    from pfadfinder.llm import OllamaLLM

    if args.max_steps is None:
        args.max_steps = 12
    llm = _PrintingLLM(OllamaLLM(args.model, host=args.host))
    agent = _build_agent(args, None, llm)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        page = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
        page.goto(args.url)

        def stop_when() -> bool:
            print(f"  -> {page.url}", flush=True)
            return False

        ep = agent.run(page, args.goal, stop_when=stop_when)
        browser.close()
    for s in ep.steps:
        a = s.action
        act = f"{a.kind} id={a.id} text={a.text!r}" if a else "INVALID"
        res = "" if s.result is None else (" ok" if s.result.ok else f" FAILED: {s.result.error}")
        print(f"step {s.index}: {act}{res} | {s.change} {s.note}")
    print(f"\noutcome: {ep.outcome} | steps: {len(ep.steps)} | {ep.seconds:.0f}s")
    print(f"answer: {ep.answer}")
    return 0 if ep.outcome == "done" else 1


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-")


def cmd_eval(args: argparse.Namespace) -> int:
    from pfadfinder.eval import config_label, run_suite, summarize
    from pfadfinder.report import render_report

    suite = args.suite
    default_tasks = list(miniwob.MINIWOB_CORE) if suite == "miniwob" else kiosk.task_ids()
    tasks = args.tasks or default_tasks
    flags = _flags(args, suite)
    explicit = args.max_steps is not None
    args.max_steps = args.max_steps if explicit else 10 if suite == "miniwob" else 12
    per_task = suite == "kiosk" and not explicit
    config = {"model": args.model, **flags, "max_steps": "per-task" if per_task else args.max_steps,
              "history": 6}  # fmt: skip
    out = Path(args.out or f"results/{suite}-{_slug(args.model)}")

    def on_episode(r: dict) -> None:
        mark = "OK  " if r["success"] else "FAIL"
        extra = "" if r["success"] else f" ({r['failure_class']})"
        print(f"{mark} {r['task']} seed={r['seed']} {r['outcome']}{extra} {r['seconds']:.0f}s "
              f"{r['steps']} steps", flush=True)  # fmt: skip

    rows = run_suite(
        suite, tasks, args.seeds, lambda: _build_agent(args, suite), out, config=config,
        timeout=args.timeout, headless=not args.headed, on_episode=on_episode,
        use_task_max_steps=per_task,
    )  # fmt: skip
    s = summarize(rows)
    print(f"\n{config_label(config)}: {s['successes']}/{s['n']} = {100 * s['rate']:.0f}% "
          f"[{100 * s['ci_low']:.0f}-{100 * s['ci_high']:.0f}]")  # fmt: skip
    render_report(out, baseline=args.baseline)
    print(f"report: {out / 'summary.md'}, {out / 'trace.html'}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from pfadfinder.report import render_report

    summary, trace = render_report(args.run_dir, baseline=args.baseline)
    print(f"wrote {summary}\nwrote {trace}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pfadfinder", description="Local-first browser agent")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the agent on one URL and goal")
    r.add_argument("--url", required=True)
    r.add_argument("--goal", required=True)
    r.add_argument("--headed", action="store_true")
    _add_agent_flags(r)
    r.set_defaults(func=cmd_run)

    e = sub.add_parser("eval", help="evaluate on a suite")
    e.add_argument("--suite", choices=["miniwob", "kiosk"], required=True)
    e.add_argument("--tasks", nargs="*")
    e.add_argument("--seeds", nargs="*", type=int, default=[0, 1])
    e.add_argument("--out")
    e.add_argument("--timeout", type=float, default=600.0)
    e.add_argument("--headed", action="store_true")
    e.add_argument("--baseline", help="config label to use as delta baseline in the report")
    _add_agent_flags(e)
    e.set_defaults(func=cmd_eval)

    p = sub.add_parser("report", help="render summary.md and trace.html for a run dir")
    p.add_argument("run_dir")
    p.add_argument("--baseline", help="config label to use as delta baseline")
    p.set_defaults(func=cmd_report)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
