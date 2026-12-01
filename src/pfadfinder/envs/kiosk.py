"""Kiosk: our own multi-page static shop with frozen tasks checked against localStorage state."""

from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import Page

SITE = Path(__file__).resolve().parents[3] / "sites/kiosk"
TASKS_FILE = SITE / "tasks.json"


def load_tasks() -> list[dict]:
    return json.loads(TASKS_FILE.read_text(encoding="utf-8"))


def task_ids() -> list[str]:
    return [t["id"] for t in load_tasks()]


def get_task(task_id: str) -> dict:
    for t in load_tasks():
        if t["id"] == task_id:
            return t
    raise KeyError(f"unknown kiosk task: {task_id}")


def start_url(task: dict) -> str:
    return (SITE / task["start"]).as_uri()


def reset(page: Page, task: dict) -> str:
    """Navigate to the task's start page. Use a fresh browser context per episode."""
    page.goto(start_url(task))
    return task["goal"]


def success(page: Page, task: dict) -> bool:
    return bool(page.evaluate(f"() => !!({task['check']})"))
