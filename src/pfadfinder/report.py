"""Render a run directory into summary.md and a single-file trace.html viewer."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from pfadfinder.eval import FAILURE_CLASSES, config_key, config_label, read_rows, summarize


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _rate(s: dict) -> str:
    return f"{_pct(s['rate'])} [{_pct(s['ci_low'])}-{_pct(s['ci_high'])}]"


def _group(rows: list[dict]) -> dict[tuple[str, str], list[dict]]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["suite"], config_key(r["config"]))].append(r)
    return groups


def build_summary(rows: list[dict], title: str = "pfadfinder run") -> str:
    out = [
        f"# {title}",
        "",
        f"{len(rows)} episodes. Success = environment state, never an LLM judge.",
        "",
    ]
    groups = _group(rows)
    for suite in sorted({k[0] for k in groups}):
        keys = [k for k in groups if k[0] == suite]
        out += [f"## Suite: {suite}", "", "### Configurations", ""]
        out += [
            "| config | n | success | rate [95% CI] | median steps | s/episode | s/success "
            "| tokens/episode | tokens/success | invalid rate | delta vs first |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        base: dict | None = None
        sums: dict[str, dict] = {}
        for k in keys:
            s = summarize(groups[k])
            sums[k[1]] = s
            label = config_label(groups[k][0]["config"])
            delta = "" if base is None else f"{100 * (s['rate'] - base['rate']):+.0f} pp"
            if base is None:
                base = s
            out.append(
                f"| {label} | {s['n']} | {s['successes']} | {_rate(s)} | {s['median_steps']:g} "
                f"| {s['mean_seconds']:.1f} | {s['mean_seconds_success']:.1f} "
                f"| {s['mean_tokens']:.0f} | {s['mean_tokens_success']:.0f} "
                f"| {_pct(s['invalid_rate'])} | {delta} |"
            )
        out.append("")
        for k in keys:
            label = config_label(groups[k][0]["config"])
            out += [
                f"### Per task: {label}",
                "",
                "| task | n | success | rate [95% CI] | median steps | s/episode | main failure |",
                "|---|---|---|---|---|---|---|",
            ]
            by_task: dict[str, list[dict]] = defaultdict(list)
            for r in groups[k]:
                by_task[r["task"]].append(r)
            for task, trs in by_task.items():
                s = summarize(trs)
                main = max(s["failures"], key=s["failures"].get) if s["failures"] else "-"
                out.append(
                    f"| {task} | {s['n']} | {s['successes']} | {_rate(s)} | {s['median_steps']:g} "
                    f"| {s['mean_seconds']:.1f} | {main} |"
                )
            out.append("")
        out += ["### Failure taxonomy", ""]
        labels = [config_label(groups[k][0]["config"]) for k in keys]
        out += ["| failure class | " + " | ".join(labels) + " |", "|---|" + "---|" * len(keys)]
        for cls in FAILURE_CLASSES:
            counts = [sums[k[1]]["failures"].get(cls, 0) for k in keys]
            if any(counts):
                out.append(f"| {cls} | " + " | ".join(str(c) for c in counts) + " |")
        if not any(sums[k[1]]["failures"] for k in keys):
            out.append("| (none) | " + " | ".join("0" for _ in keys) + " |")
        out.append("")
    return "\n".join(out)


_TEMPLATE = Path(__file__).with_name("trace_template.html")


def _meta(run_name: str, rows: list[dict]) -> dict:
    """Header data for the viewer: overall headline plus one entry per configuration."""
    keys = list(dict.fromkeys(config_key(r["config"]) for r in rows))
    configs = []
    for k in keys:
        grp = [r for r in rows if config_key(r["config"]) == k]
        configs.append({"label": config_label(grp[0]["config"]), "config": grp[0]["config"]}
                       | summarize(grp))  # fmt: skip
    return {
        "run": run_name,
        "overall": summarize(rows),
        "configs": configs,
        "failure_classes": list(FAILURE_CLASSES),
    }


def build_trace_html(run_dir: Path, rows: list[dict]) -> str:
    data = []
    for r in rows:
        item = dict(r)
        item["label"] = config_label(r["config"])
        tp = run_dir / r.get("trace", "")
        if r.get("trace") and tp.exists():
            item["trace_data"] = json.loads(tp.read_text(encoding="utf-8"))
        data.append(item)
    payload = json.dumps({"meta": _meta(run_dir.name, rows), "rows": data}, default=str).replace(
        "<", "\\u003c"
    )
    return _TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload)


def render_report(run_dir: str | Path) -> tuple[Path, Path]:
    run = Path(run_dir)
    rows = read_rows(run / "results.jsonl")
    if not rows:
        raise FileNotFoundError(f"no results in {run / 'results.jsonl'}")
    summary = run / "summary.md"
    summary.write_text(build_summary(rows, title=f"pfadfinder run: {run.name}"), encoding="utf-8")
    trace = run / "trace.html"
    trace.write_text(build_trace_html(run, rows), encoding="utf-8")
    return summary, trace
