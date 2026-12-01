# pfadfinder — Arbeitsweise & Locked Decisions

Globale Regeln (`~/.claude/CLAUDE.md`) gelten. Source of Truth: `PROJECT.md`.

## Locked decisions (2026-12-01) — Register in PROJECT.md §Decisions
- Nur lokales Ollama zur Laufzeit; Erfolg = Env-Zustand, nie LLM-Judge.
- Berichtete Zahlen nur Seeds 0–1; Entwicklung nur auf Dev-Seeds ≥ 100; Kiosk-Tasks eingefroren.
- Neue Agent-/Prompt-Änderung ⇒ neuer `code_version` ⇒ neuer Lauf; nie alte Zeilen mischen.

## Conventions
- Gate: `uv run pytest -q` + `uv run ruff check .` (Browser-Tests brauchen Chromium).
- Lange Evals nur mit `scripts/night-eval.sh`-Muster (resumable) und nie parallel zu anderen RAM-Fressern.
- Factory-Personas sind per Symlink in `.claude/agents/` (git-excluded).
