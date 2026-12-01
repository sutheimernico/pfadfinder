# pfadfinder

**A browser agent that runs on a laptop CPU.** You give it a goal in plain language. It reads the
page as a compact list of interactive elements, picks one action at a time and keeps going until
the goal is met. The model is a local Ollama model (Qwen3.5-4B). It runs with no API key, no GPU
and no cloud. Every number below comes from a re-runnable offline eval with confidence intervals
and a failure taxonomy.

**See it without installing anything:** [sutheimernico.github.io/pfadfinder](https://sutheimernico.github.io/pfadfinder/)
has every eval run as a clickable trace viewer (each episode, step by step) and the
[test shop](https://sutheimernico.github.io/pfadfinder/sites/kiosk/index.html) the agent is graded on.

## Results (qwen3.5:4b on a laptop CPU)

| Suite | v1 (night of 2026-12-01) | **v1.1 (current code)** |
|---|---|---|
| **MiniWoB++ `miniwob-core`**, 24 tasks × seeds 0, 1 (the reported numbers) | 34 / 48 = 71 % [57–82 %] | **39 / 48 = 81 % [68–90 %]** |
| MiniWoB++ `miniwob-core`, seed 2 (instances never seen in development) | 18 / 24 = 75 % [55–88 %] | 21 / 24 = 88 % [69–96 %] |
| invalid actions, share of all steps (seeds 0, 1 / seed 2) | 35 % / 35 % | **7 % / 16 %** |
| `kiosk`, our multi-step shop, 8 tasks (v1.1: post hoc, see below) | 0 / 8 = 0 % [0–32 %] | 3 / 8 = 38 % [14–69 %] |
| seconds per episode / per step (seeds 0, 1) | 56.7 / 16.7 | 48.8 / 18.9 |

Success rates with a Wilson 95 % CI. Median steps per MiniWoB episode: 2 in both versions.
v1.1 ran twice on seeds 0–1, because `code_version` then included the git commit and a docs-only
commit started a second pass (fixed since). Both passes had identical per-episode outcomes
(39/48, temperature 0); the committed rows are the second pass, the first is in the git history.

![Demo: the agent adds a Trail Jacket in size M to the cart in five steps; step 2 clicks the size dropdown, gets an error and selects M in step 3](docs/media/demo-kiosk.gif)

*Real run of v1.1 (`scripts/record_demo.py --task add-jacket`): step 2 clicks the size dropdown,
gets a loud error from the action layer, and fixes it with a `select` in step 3. Success is read
from the shop's state, not from the model.*

![Trace viewer: run header with success rate, Wilson CI and failure taxonomy; every episode step by step](docs/media/trace-viewer.png)

### From v1 to v1.1: failure analysis, fix, re-measure
**What v1's failures said.** MiniWoB failures (14): `invalid_action` 4, `env_fail` 3, `loop` 2,
`premature_done` 2, `gave_up` 2, `max_steps` 1. 35 % of all actions were invalid, and 56 of the
57 invalid actions came from four tasks: `email-inbox-delete` (20 of 20 steps), `navigate-tree`
(15/16), `click-link` (13/14) and `click-collapsible-nodelay` (8/14). In `click-link`,
`navigate-tree` and `click-tab-2-easy` the targets are `<span>`s whose click handlers are
attached in JavaScript, so they match no interactive selector and **never appeared in the
observation**. The model could only pick wrong ids. On kiosk, all 8 tasks failed. The
model clicked a `<select>` instead of using the `select` action. The planner, without seeing the
page, planned generic browsing ("open a search engine"). And the verifier accepted a `done`
while its own reason admitted that a part was missing. The kiosk checker is not the problem:
`tests/test_kiosk.py` solves all 8 tasks with scripted Playwright sequences.

**The four fixes (v1.1).** Detect JS-handler clickables by their pointer cursor, show the planner
the start page, make the verifier check every part of the goal, and turn a click on a `<select>`
into a loud error that lists the options.

**What the re-measurement shows.**
- **Paired by episode, v1.1 wins 5 and loses 0 on seeds 0–1** (`click-link` ×2,
  `click-tab-2-easy` ×2, `navigate-tree`), and wins 4, loses 1 on seed 2. Eight of the nine wins
  are tasks whose targets v1 could not see; the ninth (`use-autocomplete-nodelay`, seed 2) was a
  v1 `premature_done` and is likely noise. Invalid actions drop from 35 % to 7 % on seeds 0–1 and
  from 35 % to 16 % on seed 2. `email-inbox-delete` still fails in both versions.
- **How sure is it?** The unpaired Newcombe 95 % CI of the delta includes zero (seeds 0–1:
  +10 pp [−7, +27]; seed 2: +12.5 pp [−10, +34]). Paired, v1.1 wins 9 of the 10 episodes where
  the versions disagree (two-sided sign test p ≈ 0.02), but those 10 episodes come from only 5
  tasks run at temperature 0 on different seeds, so they are not independent and the effective n
  is about 5. Treat the p-value as optimistic. The failure analysis also read the seeds 0–1 runs,
  so seed 2 is the cleaner check, and on its own it is too small to be conclusive.
- **The one loss** (`enter-text`, seed 2) is not caused by the fix: the model leaked part of its
  JSON into the typed text (`Dannie\nthought": ...`). That is a structured-output failure the
  `text` field doesn't guard against yet.
- **Kiosk** went from 0/8 to 3/8 (`add-jacket`, `search-boots`, `remove-jacket`). This is
  post hoc: these 8 tasks drove the failure analysis. Two of the five failures are still
  `premature_done` (the 4B model, as its own verifier, accepts `done` too early), plus 2 timeouts
  (600 s) and 1 `max_steps`. The timeouts are infrastructure failures that a resumed run would
  rerun; this run was not resumed, so they count as failures here (3/6 = 50 % [19–81 %] among
  the episodes that finished). The run had a CPU capped at 50 % and ~1 GB free RAM, so its timings
  are not comparable to v1's.

### Two design checks (v1.1, MiniWoB core, seed 0, 24 episodes each)
| Config | Success [Wilson 95 %] | vs. 4B with change observation | invalid actions | s / episode |
|---|---|---|---|---|
| **4B, change observation on** (the default) | 20 / 24 = 83 % [64–93 %] | – | 8 % | 49.7 |
| 4B, change observation **off** (ablation) | 20 / 24 = 83 % [64–93 %] | ±0, identical per task | 7 % | 51.3 |
| **9B** (Qwen3.5-9B), change observation on | 20 / 24 = 83 % [64–93 %] | ±0 (2 wins, 2 losses) | **0 %** | 82.6 |

- **The change sentence after each action does not pay off here.** With and without it, every
  task ends the same way. MiniWoB episodes take a median of 2 steps, so there is little history to
  summarise. Whether it helps on longer multi-page tasks (kiosk) is untested. It stays in because
  it costs nothing measurable, not because it was shown to help.
- **A bigger model is not better on this suite.** 9B makes no invalid actions at all, but it wins
  `click-collapsible-nodelay` and `search-engine` and loses `click-dialog` and `click-dialog-2`.
  It is 1.7× slower per episode. On a laptop CPU, 4B is the better trade-off for these tasks.
- Both checks have n = 24 (the 95 % CI of each delta is ±22 pp), so "no difference" means "no
  difference this eval can see". An earlier partial v1 ablation (`results/ablation-miniwob-4b-nochange`,
  5/24 episodes) is superseded.

![Live demo on Wikipedia: the agent searches for Osnabrück, opens the article and answers "Lower Saxony"](docs/media/demo-live.gif)

*Illustration, not part of the eval: the same agent on live Wikipedia ("in which German state does
Osnabrück lie?"). It types the query, picks the suggestion and answers correctly. The donation banner
in the last frame is Wikipedia's. Live sites change, so this run is not reproducible.*


**Not a 1:1 comparison:** a published Qwen3.5-4B score on MiniWoB (61.1 %, arXiv 2604.07776) uses
BrowserGym's GenericAgent with a 65k-token budget on the full task set. We run a 24-task,
text-only subset. Don't read 71 % or 81 % as "beats the paper".


## Quickstart
Requirements: Python ≥ 3.11, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) (tested with
0.30.5; the structured-output workaround above is version-specific) running locally, and about
6 GB of free RAM for the 4B model plus Chromium. Run the commands from a source checkout.
```bash
uv sync && uv run playwright install chromium
ollama pull qwen3.5:4b
git clone https://github.com/Farama-Foundation/miniwob-plusplus .cache/miniwob-plusplus   # MIT
git -C .cache/miniwob-plusplus checkout d7bbc1738789                                       # tested commit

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
| One sentence of "what changed" after each action | Agent-E ([2407.13032](https://arxiv.org/abs/2407.13032)): change observation. Our ablation shows no effect on MiniWoB (see Results) |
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
  failures (Ollama down, timeouts) are rerun when a run is resumed, never mixed with other versions.
- **Metrics:** success rate with a Wilson 95 % CI, median steps, seconds per episode, uncached
  prompt tokens, invalid-action rate, truncated model outputs, and a rule-based failure taxonomy
  (`env_fail`, `premature_done`, `invalid_action`, `loop`, `max_steps`, `gave_up`, plus infra
  classes). When a run has several configs, the report adds deltas with a Newcombe 95 % CI.
- **Trace viewer:** `trace.html` is one self-contained file. It shows every episode step by step:
  observation, thought, action, result, change, verifier verdict.

## Honest limits
- Planner and verifier on kiosk are a design choice. No ablation shows they help: both kiosk runs
  (0/8, then 3/8) had them on, and the verifier still lets premature `done`s through.
- v1 had 35 % invalid actions on MiniWoB, v1.1 7 % (see Results).
- n is small (24 tasks × 2 seeds). The CIs say how small, and they describe *these* tasks, not
  browsing in general.
- The published MiniWoB anchor (see "Not a 1:1 comparison" under Results) is not comparable 1:1.
- Not supported: iframes, canvas, drag and drop, file uploads, logins to real sites.
- Ollama reports prompt tokens without the cached prefix, so token columns are a lower bound.

## Layout
`src/pfadfinder/` — `types` (contracts) · `observe` · `actions` · `change` · `llm` · `agent` ·
`envs/{miniwob,kiosk}` · `eval` · `report` · `cli` · `demo` · `trace_template.html` ·
`sites/kiosk/` (shop + `tasks.json`) · `docs/superpowers/specs/` (spec incl. the advisor's
revision) · `results/` (`summary.md`, `results.jsonl` and the `trace.html` viewer per run; the
per-episode JSON traces are git-ignored) · `scripts/` (eval sequences, demo recorder) ·
`index.html` (GitHub Pages landing page).

Built in one night through agent-factory, my role-based Claude Code team (separate repo): the
work moved through a Sonnet builder, a Haiku gate auditor in a worktree, a Sonnet reviewer, and an Opus advisor at its
checkpoints.

## Gate
`uv run pytest -q` · `uv run ruff check .`

MIT © Nico Sutheimer
