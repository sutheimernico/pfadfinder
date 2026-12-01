"""Smoke episodes on dev seeds (>=100) with the real local model. Not reported numbers."""

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from pfadfinder.agent import Agent
from pfadfinder.llm import OllamaLLM

ROOT = Path(__file__).resolve().parents[1] / ".cache/miniwob-plusplus/miniwob/html/miniwob"
model = sys.argv[1] if len(sys.argv) > 1 else "qwen3.5:4b"
tasks = sys.argv[2:] or ["click-button", "enter-text"]
with sync_playwright() as p:
    browser = p.chromium.launch()
    for task in tasks:
        page = browser.new_page()
        page.goto(f"file://{ROOT}/{task}.html")
        page.evaluate(
            "Math.seedrandom('100'); core.EPISODE_MAX_TIME=3600000; core.startEpisodeReal();"
        )
        goal = page.evaluate("core.getUtterance()")
        t = time.time()
        ep = Agent(OllamaLLM(model), plan=False, verify=False).run(
            page, goal, stop_when=lambda pg=page: pg.evaluate("WOB_DONE_GLOBAL")
        )
        reward = page.evaluate("WOB_RAW_REWARD_GLOBAL")
        print(
            f"{task}: outcome={ep.outcome} reward={reward} steps={len(ep.steps)} "
            f"{time.time() - t:.1f}s calls={ep.llm_calls} ptok={ep.prompt_tokens} "
            f"ctok={ep.completion_tokens} goal={goal!r}"
        )
        for s in ep.steps:
            print("   ", s.action, s.result, s.note[:80], f"{s.llm_seconds:.1f}s")
        page.close()
    browser.close()
