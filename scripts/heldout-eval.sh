#!/usr/bin/env bash
# Held-out check of the observe fix: v1 vs v1.1 on fresh seed 2 (never seen during development).
set -u
# Restart of the runs cut by the host OOM at 04:02 on 2026-12-01. Needs ~1.5-2 h CPU, ~8 GB RAM free.
echo "=== $(date +%H:%M) v1 seed 2"
(cd ~/private/pfadfinder && uv run pfadfinder eval --suite miniwob --seeds 2 --model qwen3.5:4b --out results/heldout-seed2-v1)
echo "=== $(date +%H:%M) v1.1 seed 2"
(cd ~/private/.worktrees/pfadfinder-clickable && uv run pfadfinder eval --suite miniwob --seeds 2 --model qwen3.5:4b --out results/heldout-seed2-v1.1)
echo "=== $(date +%H:%M) kiosk v1.1 (post-hoc: same 8 tasks)"
(cd ~/private/.worktrees/pfadfinder-clickable && uv run pfadfinder eval --suite kiosk --seeds 0 --model qwen3.5:4b --out results/kiosk-v1.1-posthoc)
echo "=== $(date +%H:%M) 9b seed 0 (v1)"
(cd ~/private/pfadfinder && uv run pfadfinder eval --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b)
echo "=== $(date +%H:%M) heldout done"
