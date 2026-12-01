# pfadfinder — Project (Source of Truth)

Local-first browser agent for Nico's AI-engineer portfolio: natural-language goal in, page actions
out, local Ollama model on a CPU laptop. Honest framing: small-n offline eval with CIs.

# Part I — Specification
Spec: `docs/superpowers/specs/2026-12-01-pfadfinder-v1.md` (incl. v1.1 advisor revision).
Non-negotiables: local Ollama only (no API key, no `claude -p` at runtime); success measured by
environment state; reported numbers only from seeds 0–1 (dev seeds ≥100 for development); kiosk
tasks frozen; nothing mocked in reported numbers.

## Acceptance criteria
See spec §Acceptance criteria. Status per criterion in §Status.

# Part II — Plan & working method
## Status (2026-12-01 05:00)
- v1 complete on `feat/v1` (gate: 81 tests + ruff). Results committed in `results/`:
  MiniWoB-core 34/48 = 71 % [57–82]; kiosk 0/8 [0–32].
- v1.1 fixes from failure analysis on `feat/clickable-detection` (worktree
  `~/private/.worktrees/pfadfinder-clickable`, 85 tests) — NOT evaluated.
- Night eval cut at 04:02 (host low memory, unrelated job) → ablation 5/24, held-out v1 vs v1.1
  and Qwen3.5-9B not run. Script for the missing runs: see Roadmap.

## Roadmap
1. Held-out check: v1 vs v1.1 on MiniWoB seed 2 (paired), then kiosk with v1.1 (post-hoc label).
2. Ablation without change observation (24 tasks, seed 0) — finish the run.
3. Qwen3.5-9B vs 4B on seed 0. 4. Agent Workflow Memory (reuse successful action sequences).

## §Decisions
- 2026-12-01: text observation, no screenshots (CPU prefill bottleneck).
- 2026-12-01: Ollama `/api/generate` + ordered schema with maxLength (chat+think=false ignores format in 0.30.5).
- 2026-12-01: MiniWoB without planner/verifier (advisor: one wrong click ends the episode).
- 2026-12-01: v1.1 stays a branch until a fresh-seed run compares it against frozen v1 numbers.

## §Open inputs (Needs Nico)
- Remote + visibility (GitHub public for the CV?).
- Go to rerun the cut eval (≈ 1.5 h CPU) — next night or on demand.
- Ollama upgrade 0.30.5 → current (fixes `format` with chat; needs a backend restart → your call).
