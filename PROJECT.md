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
## Status (2026-12-01 18:30)
- v1.1 on `feat/v1` (gate: 89 tests + ruff). Results committed in `results/`:
  MiniWoB-core seeds 0–1: v1 34/48 = 71 % [57–82] → v1.1 39/48 = 81 % [68–90] (paired 5 wins,
  0 losses); seed 2: 18/24 → 21/24 (4 wins, 1 loss); kiosk 0/8 → 3/8 (post hoc).
- Demo GIF (`docs/media/demo-kiosk.gif`, `scripts/record_demo.py`); trace viewers redact local
  paths; history secret-scanned (gitleaks: clean), commit e-mails noreply.
- Missing: ablation without change observation (v1.1: 15/24) and Qwen3.5-9B — both cut by host
  memory pressure from other local jobs. Resume with `scripts/finish-eval.sh all` when ≥ 9 GB free.

## Roadmap
1. Finish ablation + 9B (`scripts/finish-eval.sh all`, resumable).
2. Guard the `text` field against leaked JSON (seen once on seed 2).
3. Kiosk: a stronger verifier (9B) against premature `done` — new hypothesis, new run.
4. Agent Workflow Memory (reuse successful action sequences).

## §Decisions
- 2026-12-01: text observation, no screenshots (CPU prefill bottleneck).
- 2026-12-01: Ollama `/api/generate` + ordered schema with maxLength (chat+think=false ignores format in 0.30.5).
- 2026-12-01: MiniWoB without planner/verifier (advisor: one wrong click ends the episode).
- 2026-12-01: v1.1 stayed a branch until a fresh-seed run compared it against frozen v1 numbers;
  2026-12-01 evening: v1.1 merged into `feat/v1` after seed 2 (21/24 vs 18/24) and seeds 0–1 (39/48 vs 34/48).

## §Open inputs (Needs Nico)
- Remote + visibility (GitHub public for the CV?).
- Go to finish ablation + 9B (≈ 1.5 h CPU, needs ≥ 9 GB free RAM).
- Ollama upgrade 0.30.5 → current (fixes `format` with chat; needs a backend restart → your call).
