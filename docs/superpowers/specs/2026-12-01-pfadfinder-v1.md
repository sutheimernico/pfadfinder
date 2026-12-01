# pfadfinder v1 — spec (2026-12-01)

## Goal
A browser agent that takes a natural-language goal and navigates web pages until the goal is met,
running **only on a local model via Ollama on a CPU laptop** (16 threads, 19 GB RAM, no GPU),
with a reproducible offline evaluation, ablations and a trace viewer.

## Non-goals
Vision-first agents, coordinate clicking, canvas/drag tasks, logins to real sites, RL/fine-tuning,
any paid API. No `claude -p` at runtime.

## Evidence that shapes the design (research 2026-12-01, links in README)
- CPU prefill (~25 tok/s for a 7B) is the bottleneck → compact **text** observation ≤ ~1k tokens.
- Target elements by ID, never coordinates (Grounding Vocabulary, NeurIPS 2026).
- Lean observation/action space beats elaborate prompting (AgentOccam).
- Report what changed after each action (Agent-E "change observation").
- Success is checked by environment state, not by an LLM judge (WebArena; AgentRewardBench shows
  judges at ~70 % precision). The model's own verifier is an agent component, not the metric.
- Anchor: Qwen3.5-4B/9B reach 61.1 / 63.2 % on MiniWoB in BrowserGym (arXiv 2604.07776; GenericAgent,
  65k-token budget — not 1:1 comparable).

## Design

```
goal ─► [planner: 1 call → 2-5 subgoals] ─► loop ≤ max_steps:
          observe(page) → render ≤80 elements + ≤1500 chars text
          prompt = SYSTEM (stable prefix, KV-cache friendly) + goal + subgoals
                   + last 6 actions with results + change sentence + observation
          LLM(format = JSON schema with id ∈ visible ids) → Action
          execute (loud failures) → change observation → stop_when()? 
          on done: verifier call (goal + final observation) → accept | reject → note + continue (≤2)
          loop guard: same action 3× → warning note; again → outcome "loop"
```

### Modules (all under `src/pfadfinder/`; contracts in `types.py` — do not change them without
updating both sides)
- `llm.py` — `class LLM(Protocol): complete(system: str, prompt: str, schema: dict | None) -> LLMResult`.
  `OllamaLLM(model, host="http://127.0.0.1:11434", num_ctx=8192, temperature=0.0, think=False,
  keep_alive="15m", timeout=300)` via `POST /api/chat` (`stream: false`, `format: schema`,
  `think: false`, `options`); token counts from `prompt_eval_count` / `eval_count`.
  `FakeLLM(responses: list[str | Callable[[str, str], str]])` for tests.
- `observe.py` — `observe(page, max_elements=80, text_chars=1500) -> Observation` using one
  `page.evaluate` JS snippet: interactive elements (a[href], button, input, select, textarea,
  [role=button|link|tab|checkbox|radio|option|menuitem|treeitem|combobox|textbox], [onclick],
  [tabindex>=0], [contenteditable]), visible (non-zero box, not hidden/aria-hidden, in or near the
  viewport), accessible name (aria-label → aria-labelledby → <label> → text → placeholder → title →
  value), states, select options. IDs: assign `data-pf` once per DOM node from a page-level counter
  so ids stay stable across steps. `render(obs) -> str` lines like
  `[12] button "Submit"`, `[3] textbox "Username" value=""`, `[5] checkbox "Bob" (checked)`,
  `[7] combobox "Size" options=[S|M|L]`. Plus `TEXT:` block (visible innerText, whitespace-collapsed).
- `actions.py` — `action_schema(obs) -> dict` (JSON schema: `thought` ≤ 200 chars, `kind` enum,
  `id` enum of visible ids or null, `text`). `parse_action(raw, obs) -> Action` raising
  `InvalidAction(reason)` for unknown ids / missing fields. `execute(page, action) -> ActionResult`:
  click → `[data-pf="N"]` click (timeout 3 s); type → fill (fallback: click + keyboard type);
  select → select_option(label); scroll → mouse wheel ±600; back → go_back. Never raises for
  page-level failures — returns `ActionResult(ok=False, error=...)` so the model sees the error.
- `change.py` — `describe_change(before: Observation, after: Observation) -> str`: URL/title change,
  elements appeared/disappeared (names, max 3), values/states changed. One sentence, ≤ 200 chars.
- `agent.py` — `Agent(llm, max_steps=12, plan=True, change_obs=True, verify=True, max_rejections=2,
  history=6)`. `run(page, goal, stop_when: Callable[[], bool] | None = None) -> Episode`. Counts
  llm calls, tokens, seconds, invalid actions (an invalid action costs a step and its reason goes
  into the history), verifier rejections.
- `envs/miniwob.py` — static MiniWoB++ files from `.cache/miniwob-plusplus/miniwob/html/miniwob/`
  via `file://`. `reset(page, task, seed) -> goal`: goto, then evaluate
  `Math.seedrandom(seed); core.EPISODE_MAX_TIME = 3600000; core.startEpisodeReal();`, goal from
  `core.getUtterance()` (string or `{utterance}`) or `#query` innerText. `done(page)` =
  `WOB_DONE_GLOBAL`; `reward(page)` = `WOB_RAW_REWARD_GLOBAL`; success ⇔ raw reward > 0.
  The interactive area is `#wrap`; observe the whole page but MiniWoB chrome (`#reward-display`,
  `#sync-task-cover`) must not appear in the element list.
- `envs/kiosk/` — our own multi-page static mini shop (`sites/kiosk/*.html`, plain JS, state in
  `localStorage`): search with pagination, product pages, size select, cart, checkout form with
  validation, order confirmation. `tasks.json`: 10–12 multi-step tasks, each
  `{id, goal, start, check}` where `check` is a JS expression evaluated on the final page/state.
- `eval.py` — `run_suite(suite, seeds, agent_factory, out_dir)` → one JSONL row per episode
  (task, seed, config, outcome, success, steps, seconds, tokens, invalid, rejections, failure
  class) + trace JSON per episode. Metrics: success rate with **Wilson 95 % CI**, median steps,
  mean seconds and tokens per episode and per success, invalid-action rate. **Failure taxonomy**
  (rule-based): `premature_done` (agent done, env not solved), `invalid_action`, `loop`,
  `max_steps`, `gave_up` (fail action), `env_error`, `llm_error`.
- `report.py` — `results/<run>/summary.md` (tables per suite and config, ablation deltas) and a
  single-file `trace.html` viewer (per episode: goal, plan, each step's observation, thought,
  action, result, change, verifier note; filter by outcome).
- `cli.py` — `pfadfinder run --url URL --goal "…" [--headed]`, `pfadfinder eval --suite
  miniwob|kiosk --tasks … --seeds 0 1 --model … [--no-plan --no-change --no-verify]`,
  `pfadfinder report RUN_DIR`.

### Suites
- `miniwob-core` (text-solvable, 24 tasks): click-button, click-button-sequence, click-link,
  click-option, click-checkboxes, click-dialog, click-dialog-2, click-tab, click-tab-2-easy,
  click-test, click-test-2, click-widget, click-collapsible-nodelay, enter-text, enter-text-2,
  enter-password, focus-text, focus-text-2, login-user, navigate-tree, choose-list,
  use-autocomplete-nodelay, email-inbox-delete, search-engine.
  Excluded and named in README: canvas, drag, colour/shape perception, time-pressure tasks.
- `kiosk` (multi-step, ours): 10–12 tasks.

## Acceptance criteria
1. `uv run pytest -q` and `uv run ruff check .` green; unit tests use FakeLLM + local HTML fixtures
   (browser tests marked `browser`, still run in the gate — Chromium is installed).
2. Observation of a fixture page lists every visible interactive element once, ids stable across
   two observations, hidden elements absent.
3. Hallucinated id → InvalidAction recorded, episode continues; page errors surface as
   `ActionResult(ok=False)`.
4. Verifier rejection keeps the episode running with the reason in history; loop guard ends a
   3×-repeated action loop.
5. `pfadfinder eval` on 2 MiniWoB tasks with FakeLLM scripted answers yields a correct JSONL row,
   Wilson CI and failure class; report renders summary.md + trace.html.
6. Real run: qwen3.5:4b on `miniwob-core` (≥ 2 seeds) + `kiosk`, plus ablations; numbers in README
   with CIs, per-step latency, failure taxonomy. Nothing mocked in reported numbers.

## Tasks
T1 (builder A) llm, observe, actions, change, agent + tests · T2 (builder B) envs (miniwob, kiosk),
eval, report, cli + tests · T3 (lead) real eval runs, ablations, README with results, trace demo.

## Risks
CPU latency (mitigate: compact obs, think=false, keep_alive); Ollama 0.30.5 vs qwen3.5 `format`
bugs (mitigate: test early, fallback qwen2.5:7b); MiniWoB timers (EPISODE_MAX_TIME override).

## v1.1 — after advisor checkpoint "before a plan" (verdict REVISE, 02:16)
- **MiniWoB runs with `plan=False, verify=False`** (a wrong click/submit ends the episode at once;
  extra calls only cost time). Kiosk runs with planner + verifier on. Both are `Agent` flags.
- **`stop_when` is polled after every action**; MiniWoB `WOB_DONE_GLOBAL` → outcome `env_done`.
  New failure class **`env_fail`**: env ended with raw reward ≤ 0 (wrong click/submit). After an
  env end MiniWoB re-shows `#sync-task-cover` — never observe after `done`.
- Filter `#query`, `#reward-display`, `#sync-task-cover` out of the element list **and** the
  `TEXT:` block (goal is already in the prompt; the countdown wastes tokens).
- Kiosk: **fresh browser context per episode** (file:// pages share localStorage); `check` is a JS
  expression over `localStorage` state, not over the final page.
- Budget: time 2 smoke episodes first, then `miniwob-core` 24 tasks × seeds {0,1} + 6 kiosk tasks ×
  1 seed. Ablations only if time remains, reported as underpowered (n=24, CI ≈ ±20 pp).
- Hygiene: prompt tuning only on dev seeds ≥ 100; reported numbers on seeds 0–1; kiosk tasks are
  frozen (committed) before the first real run. The 61 % anchor is cited with its disclaimer.

## Outcome (2026-12-01 night run)
- Built: all modules of the spec + trace viewer polish; 81 tests on `feat/v1`.
- Process: advisor REVISE before plan (scope/budget), Haiku auditor (4 findings), Sonnet reviewer
  (3 blockers → eval stopped after 4 episodes and restarted on fixed code), advisor REVISE before
  done (README framing).
- Results: MiniWoB-core 34/48 = 71 % [57–82]; kiosk 0/8. Acceptance criterion 6 partly met:
  ablations not completed (host OOM at 04:02 killed the run).
- Deviations: `/api/generate` instead of `/api/chat` (Ollama bug); `code_version` resume keys,
  infra-failure reruns, deadline-aware LLM calls added after review.
- Open: v1.1 fixes (`feat/clickable-detection`) unevaluated; held-out run, ablation, 9B comparison.

## Outcome (2026-12-01 afternoon/evening, v1.1)
- Held-out seed 2: v1 18/24 → v1.1 21/24 (4 wins, 1 loss); then seeds 0–1: 34/48 → 39/48
  (5 wins, 0 losses), invalid actions 35 % → 7 %. Kiosk 0/8 → 3/8 (post hoc). v1.1 merged into
  `feat/v1`.
- Added: demo GIF recorder, trace-viewer path redaction, `scripts/finish-eval.sh`.
- Still open: ablation (15/24) and 9B, cut by host memory pressure from other local jobs; JSON
  leak into `text` (one case); premature `done` on kiosk.
- 2026-12-01 evening, completed: ablation without change observation 20/24 = 4B default 20/24
  (identical per task); Qwen3.5-9B 20/24 (2 wins, 2 losses, 0 % invalid, 1.7× slower). Live
  Wikipedia demo recorded as an illustration.
