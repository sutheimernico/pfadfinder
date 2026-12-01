# pfadfinder

**A browser agent that runs on a laptop CPU.** You give it a goal in plain language. It reads the
page as a compact list of interactive elements, picks one action at a time and keeps going until
the goal is met. The model is a local Ollama model (Qwen3.5-4B). It runs with no API key, no GPU
and no cloud. Every number below comes from a reproducible offline eval with confidence intervals,
ablations and a failure taxonomy.

<!-- RESULTS -->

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
  validated checkout) with 8 frozen tasks. Each task checks the end state *and* an append-only
  event log in `localStorage`, so shortcuts don't pass. Every episode gets a fresh browser context.
- **Hygiene:** prompts were developed on dev seeds ≥ 100; reported numbers use seeds 0–1. The kiosk
  tasks were frozen and committed before the first real run. A `code_version` hash over prompts,
  tasks and LLM options keys every result row, and resume never mixes versions. Infrastructure
  failures (Ollama down, timeouts) are rerun instead of counted.
- **Metrics:** success rate with a Wilson 95 % CI, median steps, seconds per episode, uncached
  prompt tokens, invalid-action rate, truncated model outputs, and a rule-based failure taxonomy
  (`env_fail`, `premature_done`, `invalid_action`, `loop`, `max_steps`, `gave_up`, plus infra
  classes). Ablation deltas come with a Newcombe 95 % CI.
- **Trace viewer:** `trace.html` is one self-contained file. It shows every episode step by step:
  observation, thought, action, result, change, verifier verdict.

## Honest limits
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

Built in one night through [agent-factory](../agent-factory): the work moved through a Sonnet
builder, a Haiku gate auditor in a worktree, a Sonnet reviewer, and an Opus advisor at its
checkpoints.

## Gate
`uv run pytest -q` · `uv run ruff check .`

MIT © Nico Sutheimer
