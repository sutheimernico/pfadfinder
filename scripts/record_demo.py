"""Record a README demo GIF: run the agent on one kiosk task (or any URL) and capture every step.

    uv run python scripts/record_demo.py --task add-jacket --out docs/media/demo-kiosk.gif
    uv run python scripts/record_demo.py --url https://en.wikipedia.org --goal "..." --out x.gif

A live-site recording is an illustration, not an eval result: the page can change any day.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

import pfadfinder.agent as agent_mod
from pfadfinder.agent import Agent
from pfadfinder.demo import compose_gif, step_caption
from pfadfinder.envs import kiosk
from pfadfinder.llm import OllamaLLM


def main() -> int:
    p = argparse.ArgumentParser()
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--task", help="kiosk task id")
    src.add_argument("--url")
    p.add_argument("--goal", help="required with --url")
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--max-steps", type=int, default=12)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.url and not args.goal:
        p.error("--url needs --goal")

    frames: list[bytes] = []
    captions: list[str] = []
    original_execute = agent_mod.execute

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
        task = kiosk.get_task(args.task) if args.task else None
        if task:
            goal, max_steps = kiosk.reset(page, task), task["max_steps"]
        else:
            page.goto(args.url)
            goal, max_steps = args.goal, args.max_steps
        frames.append(page.screenshot())
        captions.append(f"Goal: {goal}")

        def recording_execute(pg, action):
            result = original_execute(pg, action)
            pg.wait_for_timeout(300)  # let the page settle so the frame shows the effect
            frames.append(pg.screenshot())
            captions.append(step_caption(len(frames) - 1, action, result.ok, result.error))
            return result

        agent_mod.execute = recording_execute
        try:
            agent = Agent(OllamaLLM(args.model), max_steps=max_steps, plan=True, verify=True)
            ep = agent.run(page, goal)
        finally:
            agent_mod.execute = original_execute
        if task:
            ok = kiosk.success(page, task)
            verdict = "SUCCESS (checked in the shop's state)" if ok else "FAILED"
        else:
            verdict = f"agent outcome: {ep.outcome}" + (f' "{ep.answer[:40]}"' if ep.answer else "")
        browser.close()

    captions[-1] = f"{captions[-1]}  ->  {verdict}"
    compose_gif(frames, captions, args.out)
    print(f"{args.out}: {len(frames)} frames, {ep.outcome}, {verdict}, {ep.seconds:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
