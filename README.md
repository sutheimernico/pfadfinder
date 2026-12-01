# pfadfinder

**A browser agent that runs on a laptop CPU.** You give it a goal in plain language. It reads the
page as a compact list of interactive elements, picks one action at a time and keeps going until
the goal is met. The model is a local Ollama model (Qwen3.5-4B). It runs with no API key, no GPU
and no cloud. Every number below comes from a reproducible offline eval with confidence intervals
and a failure taxonomy.

## Results (night of 2026-12-01, qwen3.5:4b on a laptop CPU, code `feat/v1`)

| Suite | Episodes | Success [Wilson 95 %] | Median steps | s / episode | s / step |
|---|---|---|---|---|---|
| **MiniWoB++ `miniwob-core`** (24 tasks × seeds 0, 1) | 48 | **34 / 48 = 71 % [57–82 %]** | 2 | 56.7 | 16.7 |
| **`kiosk`**, our multi-step shop (8 tasks, planner + verifier on) | 8 | **0 / 8 = 0 % [0–32 %]** | 7.5 | 259.7 | 27.3 |
| MiniWoB++ `miniwob-core`, **held-out seed 2** (run 2026-12-01 afternoon) | 24 | **18 / 24 = 75 % [55–88 %]** | 2 | 93.5 | 26.1 |

The held-out run used a CPU capped at 50 % and a host short on memory, so its timings are not
comparable to the night's; success rates are.

![Trace viewer: run header with success rate, Wilson CI and failure taxonomy; every episode step by step](docs/media/trace-viewer.png)

**What the failures say.** MiniWoB failures (14): `invalid_action` 4, `env_fail` 3, `loop` 2,
`premature_done` 2, `gave_up` 2, `max_steps` 1. 35 % of all actions were invalid. Most came from
`click-link`, `navigate-tree` and `click-tab-2-easy`: their targets are `<span>`s whose click
handlers are attached in JavaScript, so they match no interactive selector and **never appeared
in the observation**. The model could only pick wrong ids. On kiosk, all 8 tasks failed. The
model clicks a `<select>` instead of using the `select` action. The planner, without seeing the
page, planned generic browsing ("open a search engine"). And the verifier accepted a `done`
while its own reason admitted that a part was missing. The kiosk checker is not the problem:
`tests/test_kiosk.py` solves all 8 tasks with scripted Playwright sequences.

### v1.1: fixes from that analysis (this branch, `feat/clickable-detection`)
Four changes: detect JS-handler clickables by their pointer cursor, show the planner the start
page, make the verifier check every part of the goal, and turn a click on a `<select>` into a loud
error that lists the options. Evaluated on 2026-12-01 afternoon against the frozen v1 code:

| Run | v1 | v1.1 |
|---|---|---|
| MiniWoB++ `miniwob-core`, **held-out seed 2** (never used in development) | 18 / 24 = 75 % [55–88 %] | **21 / 24 = 88 % [69–96 %]** |
| invalid actions (share of all steps) | 35 % | **16 %** |
| `kiosk`, same 8 tasks (**post hoc**: these tasks drove the failure analysis) | 0 / 8 = 0 % [0–32 %] | 3 / 8 = 38 % [14–69 %] |

- **What the held-out run shows.** Paired by task, v1.1 wins 4 (`click-link`, `click-tab-2-easy`,
  `navigate-tree`, `use-autocomplete-nodelay`) and loses 1 (`enter-text`). The three tasks whose
  targets v1 could not see are exactly the ones the observe fix targets, and all three flipped to
  one-step successes. The delta of +12.5 pp has a Newcombe 95 % CI of **[−10, +34] pp**, so it is
  **not statistically significant** at n = 24. Read it as consistent with the diagnosis, not as
  proof.
- **The one loss** is not caused by the fix: the model leaked part of its JSON into the typed
  text (`Dannie\nthought": ...`). That is a structured-output failure, and the `text` field
  doesn't guard against it yet.
- **Kiosk** went from 0/8 to 3/8 (`add-jacket`, `search-boots`, `remove-jacket`), but this is not
  a held-out result. Two of the five failures are still `premature_done`: the 4B model, acting as
  its own verifier, still accepts a `done` too early. The other three are 2 timeouts (600 s) and
  1 `max_steps`.
- **Conditions:** CPU capped at 50 % and a host with ~1 GB free RAM, which crashed one episode
  (rerun) and likely caused the two kiosk timeouts. Timings are not comparable to the night run.

**Incomplete.** The ablation without change observation (5/24 episodes, cut by a host OOM at 04:02)
and the Qwen3.5-9B run are still missing. The 9B run needs ~7 GB more free RAM than the host had.
No claim is derived from the partial ablation.

**Not a 1:1 comparison:** a published Qwen3.5-4B score on MiniWoB (61.1 %, arXiv 2604.07776) uses
BrowserGym's GenericAgent with a 65k-token budget on the full task set. We run a 24-task,
text-only subset. Don't read 71 % as "beats the paper".


## Quickstart
```bash
uv sync && uv run playwright install chromium
ollama pull qwen3.5:4b
git clone https://github.com/Farama-Foundation/miniwob-plusplus .cache/miniwob-plusplus   # MIT

uv run pfadfinder run --url "file://$PWD/sites/kiosk/index.html" \
  --goal "Add one Trail Jacket in size M to the cart" --headed
uv run pfadfinder eval --suite miniwob --seeds 0 1 --out results/my-run    # resumable
uv run pfadfinder report results/my-run                                    # summary.md + trace.html
```

## How it works
```
goal ─► [planner: 2-5 subgoals]* ─► loop ≤ max_steps
          observe   one page.evaluate(): visible interactive elements → "[12] button "Submit""
                    + ≤1500 chars of visible text; ids stay stable per DOM node
          decide    Ollama /api/generate, JSON schema with id ∈ {visible ids}  → can't invent ids
          act       click | type | select | scroll | back | done | fail  (failures returned, not raised)
          observe   change sentence: "[4] now checked; URL → /cart"
          stop?     environment says done → stop at once
          done?     verifier call checks the final page*; a rejection sends it back to work
          guard     same action 3× → warning; 4× → stop ("loop")
* planner and verifier: on for multi-step kiosk tasks, off for MiniWoB (one wrong click ends a
  MiniWoB episode, so the extra calls would only cost time).
```

### Why it is built this way (sources checked 2026-12-01)
| Decision | Evidence |
|---|---|
| Text observation of ~400–1,000 tokens, no screenshots | Measured here: prefill is the CPU bottleneck (qwen2.5:7b ≈ 25 tok/s prefill vs 7 tok/s generation) |
| Target elements by id, never by pixel coordinates | "Grounding Vocabulary", NeurIPS 2026 ([listing](https://neurips.cc/virtual/2026/158008); summary from the research pass, paper not read in full): switching from ids to coordinates hurts 1.8–7× more than dropping the largest input channel |
| Lean observation and action space instead of elaborate prompting | AgentOccam ([2410.13825](https://arxiv.org/abs/2410.13825)): +29 % relative on WebArena from shrinking the obs/action space alone |
| One sentence of "what changed" after each action | Agent-E ([2407.13032](https://arxiv.org/abs/2407.13032)): change observation |
| Element shortlist instead of the raw DOM | Mind2Web/MindAct ([2306.06070](https://arxiv.org/abs/2306.06070)) |
| Success = environment state, not an LLM judge | WebArena ([2307.13854](https://arxiv.org/abs/2307.13854)); AgentRewardBench ([2504.08942](https://arxiv.org/abs/2504.08942)): best judges ≈ 70 % precision |
| `/api/generate` + schema with properties in a fixed order and `maxLength` | Measured with Ollama 0.30.5: `/api/chat` with `think:false` ignores `format` for qwen3.5 ([ollama#14645](https://github.com/ollama/ollama/issues/14645)); without `maxLength` the model rambles inside `thought` |

## Evaluation
- **MiniWoB++, `miniwob-core`:** 24 text-solvable tasks, static files over `file://` and no
  Docker. The seed goes into `Math.seedrandom` and the episode timer is disabled, because a CPU
  model needs 10–20 s per step. Success means the environment's raw reward is > 0.
  **Excluded on purpose:** canvas, drag, colour and shape perception, and time-pressure tasks.
  They need vision or speed, which this text agent doesn't have.
- **`kiosk`:** our own multi-page shop (search, pagination, product variants, cart edits, a
  validated checkout) with 8 frozen tasks. Checks read the end state in `localStorage`, plus an
  append-only event log where order matters (`tote-qty-edit`, `remove-jacket`). Every episode
  gets a fresh browser context.
- **Hygiene:** prompts were developed on dev seeds ≥ 100; reported numbers use seeds 0–1. The kiosk
  tasks were frozen and committed before the first real run. A `code_version` hash over prompts,
  tasks and LLM options keys every result row, and resume never mixes versions. Infrastructure
  failures (Ollama down, timeouts) are rerun instead of counted.
- **Metrics:** success rate with a Wilson 95 % CI, median steps, seconds per episode, uncached
  prompt tokens, invalid-action rate, truncated model outputs, and a rule-based failure taxonomy
  (`env_fail`, `premature_done`, `invalid_action`, `loop`, `max_steps`, `gave_up`, plus infra
  classes). When a run has several configs, the report adds deltas with a Newcombe 95 % CI.
  This night produced no completed ablation.
- **Trace viewer:** `trace.html` is one self-contained file. It shows every episode step by step:
  observation, thought, action, result, change, verifier verdict.

## Honest limits
- Planner and verifier on kiosk are a design choice. No measurement shows they help: the kiosk run
  had both on and scored 0/8.
- 35 % of MiniWoB actions were invalid (see Results, mostly unobservable targets).
- n is small (24 tasks × 2 seeds). The CIs say how small, and they describe *these* tasks, not
  browsing in general.
- The anchor of 61–63 % for Qwen3.5-4B/9B on MiniWoB (arXiv 2604.07776) used BrowserGym's
  GenericAgent with a 65k-token budget and the full task set, so the comparison is not 1:1.
- Not supported: iframes, canvas, drag and drop, file uploads, logins to real sites.
- Ollama reports prompt tokens without the cached prefix, so token columns are a lower bound.

## Layout
`src/pfadfinder/` — `types` (contracts) · `observe` · `actions` · `change` · `llm` · `agent` ·
`envs/{miniwob,kiosk}` · `eval` · `report` · `cli` · `trace_template.html` ·
`sites/kiosk/` (shop + `tasks.json`) · `docs/superpowers/specs/` (spec incl. the advisor's
revision) · `results/` (summaries; traces are git-ignored).

Built in one night through [agent-factory](https://github.com/sutheimernico/agent-factory): the work moved through a Sonnet
builder, a Haiku gate auditor in a worktree, a Sonnet reviewer, and an Opus advisor at its
checkpoints.

## Gate
`uv run pytest -q` · `uv run ruff check .`

MIT © Nico Sutheimer
