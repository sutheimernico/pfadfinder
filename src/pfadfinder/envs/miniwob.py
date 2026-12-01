"""MiniWoB++ via static HTML files served over file://."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page

ROOT = Path(__file__).resolve().parents[3] / ".cache/miniwob-plusplus/miniwob/html/miniwob"

MINIWOB_CORE = [
    "click-button", "click-button-sequence", "click-link", "click-option", "click-checkboxes",
    "click-dialog", "click-dialog-2", "click-tab", "click-tab-2-easy", "click-test", "click-test-2",
    "click-widget", "click-collapsible-nodelay", "enter-text", "enter-text-2", "enter-password",
    "focus-text", "focus-text-2", "login-user", "navigate-tree", "choose-list",
    "use-autocomplete-nodelay", "email-inbox-delete", "search-engine",
]  # fmt: skip

# Episode timers would end the task while a slow CPU model is still thinking.
_START = (
    "(seed) => { Math.seedrandom(String(seed)); core.EPISODE_MAX_TIME = 3600000;"
    " core.startEpisodeReal();"
    " var u = core.getUtterance();"
    " return (u && typeof u === 'object') ? (u.utterance || '') : (u || ''); }"
)


def task_url(task: str) -> str:
    path = ROOT / f"{task}.html"
    if not path.exists():
        raise FileNotFoundError(f"MiniWoB task file missing: {path}")
    return path.as_uri()


def reset(page: Page, task: str, seed: int | str) -> str:
    """Load the task, seed its RNG, start the episode; returns the goal text."""
    page.goto(task_url(task))
    goal = page.evaluate(_START, str(seed))
    if not goal:
        goal = page.evaluate("() => (document.getElementById('query')||{}).innerText || ''")
    return " ".join(str(goal).split())


def done(page: Page) -> bool:
    return bool(page.evaluate("() => WOB_DONE_GLOBAL"))


def raw_reward(page: Page) -> float:
    return float(page.evaluate("() => WOB_RAW_REWARD_GLOBAL"))
