"""Render a run directory into summary.md and a single-file trace.html viewer."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from pfadfinder.eval import (
    FAILURE_CLASSES,
    INFRA_CLASSES,
    config_key,
    config_labels,
    newcombe_diff_ci,
    read_rows,
    summarize,
)


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def _rate(s: dict) -> str:
    return f"{_pct(s['rate'])} [{_pct(s['ci_low'])}-{_pct(s['ci_high'])}]"


def _rate_clean(s: dict) -> str:
    if not s["n_non_infra"]:
        return "-"
    return (
        f"{_pct(s['rate_non_infra'])} "
        f"[{_pct(s['ci_low_non_infra'])}-{_pct(s['ci_high_non_infra'])}]"
    )


def _group(rows: list[dict]) -> dict[tuple[str, str], list[dict]]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["suite"], config_key(r["config"]))].append(r)
    return groups


def label_map(rows: list[dict]) -> dict[tuple[str, str], str]:
    """(suite, config_key) -> label naming every config key that differs within the suite."""
    out: dict[tuple[str, str], str] = {}
    for suite in dict.fromkeys(r["suite"] for r in rows):
        cfgs: dict[str, dict] = {}
        for r in rows:
            if r["suite"] == suite:
                cfgs.setdefault(config_key(r["config"]), r["config"])
        for k, lab in zip(cfgs, config_labels(list(cfgs.values())), strict=True):
            out[(suite, k)] = lab
    return out


def _delta(grp: list[dict], base: list[dict]) -> str:
    sg, sb = sum(r["success"] for r in grp), sum(r["success"] for r in base)
    d = sg / len(grp) - sb / len(base)
    lo, hi = newcombe_diff_ci(sg, len(grp), sb, len(base))
    txt = f"{100 * d:+.0f} pp [{100 * lo:+.0f}, {100 * hi:+.0f}]"
    if lo <= 0 <= hi:
        txt += " n.s."
    bmap = {(r["task"], r["seed"]): r["success"] for r in base}
    pairs = [
        (r["success"], bmap[(r["task"], r["seed"])]) for r in grp if (r["task"], r["seed"]) in bmap
    ]
    if pairs:
        wins = sum(1 for a, b in pairs if a and not b)
        losses = sum(1 for a, b in pairs if b and not a)
        txt += f"; paired n={len(pairs)}: {wins} wins / {losses} losses"
    return txt


def build_summary(
    rows: list[dict], title: str = "pfadfinder run", baseline: str | None = None
) -> str:
    out = [
        f"# {title}",
        "",
        f"{len(rows)} episodes. Success = environment state, never an LLM judge.",
        "",
    ]
    groups = _group(rows)
    labels = label_map(rows)
    for suite in sorted({k[0] for k in groups}):
        keys = [k for k in groups if k[0] == suite]
        names = {k: labels[k] for k in keys}
        base_key = next((k for k in keys if names[k] == baseline), None)
        note = ""
        if baseline and base_key is None:
            note = f" Baseline label {baseline!r} not found in this suite; using the default."
        if base_key is None:
            base_key = max(keys, key=lambda k: len(groups[k]))  # most rows; first wins ties
        out += [
            f"## Suite: {suite}",
            "",
            f"Baseline for deltas: **{names[base_key]}** ({len(groups[base_key])} episodes).{note}",
            "",
            "### Configurations",
            "",
            "| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] "
            "| rate, non-infra episodes [95% CI] | median steps | s/episode | s/success "
            "| uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success "
            "| invalid rate | truncated calls | delta vs baseline (95% CI) |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        sums: dict[str, dict] = {}
        over = 0
        for k in keys:
            s = summarize(groups[k])
            sums[k[1]] = s
            over += s["over_deadline"]
            delta = "baseline" if k == base_key else _delta(groups[k], groups[base_key])
            out.append(
                f"| {names[k]} | {s['n']} ({s['unique_tasks']}) | {s['infra']} | {s['successes']} "
                f"| {_rate(s)} | {_rate_clean(s)} | {s['median_steps']:g} "
                f"| {s['mean_seconds']:.1f} | {s['mean_seconds_success']:.1f} "
                f"| {s['mean_prompt_tokens']:.0f} | {s['mean_completion_tokens']:.0f} "
                f"| {s['mean_prompt_tokens_success']:.0f} "
                f"| {_pct(s['invalid_rate'])} | {s['truncated_calls']} | {delta} |"
            )
        out.append("")
        for k in keys:
            out += [
                f"### Per task: {names[k]}",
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
        label_row = [names[k] for k in keys]
        out += ["| failure class | " + " | ".join(label_row) + " |", "|---|" + "---|" * len(keys)]
        for cls in FAILURE_CLASSES:
            counts = [sums[k[1]]["failures"].get(cls, 0) for k in keys]
            if any(counts):
                tag = f"{cls} (infra)" if cls in INFRA_CLASSES else cls
                out.append(f"| {tag} | " + " | ".join(str(c) for c in counts) + " |")
        if not any(sums[k[1]]["failures"] for k in keys):
            out.append("| (none) | " + " | ".join("0" for _ in keys) + " |")
        out.append("")
        if over:
            out += [
                f"{over} episode(s) ran past the deadline (env state still decides success).",
                "",
            ]
    out += [
        "## How to read this",
        "",
        "- **n counts episodes over a fixed task set** (the number of unique tasks is shown in "
        "brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats "
        "are not independent draws of the model. The 95% CI therefore describes **these tasks "
        "only**; it does not generalise to unseen tasks.",
        "- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, "
        "timeout). The success rate is given over all episodes and over non-infra episodes.",
        "- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the "
        "difference of two proportions; `n.s.` means the interval spans 0. Paired counts use "
        "(task, seed) pairs both groups ran.",
        "- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, "
        "which excludes prefix tokens served from the KV cache. It understates the true prompt "
        "size; do not read it as total prompt length.",
        "- **truncated calls**: model calls whose output was cut off at the token limit "
        "(`done_reason == length`).",
        "",
    ]
    return "\n".join(out)


_TEMPLATE = Path(__file__).with_name("trace_template.html")


def _meta(run_name: str, rows: list[dict]) -> dict:
    """Header data for the viewer: overall headline plus one entry per configuration."""
    labels = label_map(rows)
    keys = list(dict.fromkeys((r["suite"], config_key(r["config"])) for r in rows))
    configs = []
    for k in keys:
        grp = [r for r in rows if (r["suite"], config_key(r["config"])) == k]
        configs.append({"label": labels[k], "config": grp[0]["config"]}
                       | summarize(grp))  # fmt: skip
    return {
        "run": run_name,
        "overall": summarize(rows),
        "configs": configs,
        "failure_classes": list(FAILURE_CLASSES),
    }


_LOCAL_FILE_URL = re.compile(r"file://[^\"\s]*?/(\.cache|sites)/")


def redact_local_paths(text: str) -> str:
    """Trace viewers get published; file:// URLs would leak the local home directory."""
    return _LOCAL_FILE_URL.sub(r"file://$REPO/\1/", text)


def build_trace_html(run_dir: Path, rows: list[dict]) -> str:
    data = []
    labels = label_map(rows)
    for r in rows:
        item = dict(r)
        item["label"] = labels[(r["suite"], config_key(r["config"]))]
        tp = run_dir / r.get("trace", "")
        if r.get("trace") and tp.exists():
            item["trace_data"] = json.loads(tp.read_text(encoding="utf-8"))
        data.append(item)
    payload = json.dumps({"meta": _meta(run_dir.name, rows), "rows": data}, default=str)
    payload = redact_local_paths(payload).replace("<", "\\u003c")
    return _TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload)


def render_report(run_dir: str | Path, baseline: str | None = None) -> tuple[Path, Path]:
    run = Path(run_dir)
    rows = read_rows(run / "results.jsonl")
    if not rows:
        raise FileNotFoundError(f"no results in {run / 'results.jsonl'}")
    summary = run / "summary.md"
    summary.write_text(
        build_summary(rows, title=f"pfadfinder run: {run.name}", baseline=baseline),
        encoding="utf-8",
    )
    trace = run / "trace.html"
    trace.write_text(build_trace_html(run, rows), encoding="utf-8")
    return summary, trace
