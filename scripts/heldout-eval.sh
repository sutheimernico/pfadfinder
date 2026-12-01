#!/usr/bin/env bash
# Held-out check of the observe fix: v1 vs v1.1 on fresh seed 2 (never seen during development).
set -u
# Two checkouts: V1_DIR at the frozen v1 commit, V11_DIR at v1.1 (e.g. a git worktree).
V1_DIR="${V1_DIR:?checkout of v1}"
V11_DIR="${V11_DIR:?checkout of v1.1}"
# Restart of the runs cut by the host OOM at 04:02 on 2026-12-01. Needs ~1.5-2 h CPU, ~8 GB RAM free.
echo "=== $(date +%H:%M) v1 seed 2"
(cd "$V1_DIR" && uv run pfadfinder eval --suite miniwob --seeds 2 --model qwen3.5:4b --out results/heldout-seed2-v1)
echo "=== $(date +%H:%M) v1.1 seed 2"
(cd "$V11_DIR" && uv run pfadfinder eval --suite miniwob --seeds 2 --model qwen3.5:4b --out results/heldout-seed2-v1.1)
echo "=== $(date +%H:%M) kiosk v1.1 (post-hoc: same 8 tasks)"
(cd "$V11_DIR" && uv run pfadfinder eval --suite kiosk --seeds 0 --model qwen3.5:4b --out results/kiosk-v1.1-posthoc)
echo "=== $(date +%H:%M) 9b seed 0 (v1)"
(cd "$V1_DIR" && uv run pfadfinder eval --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b)
echo "=== $(date +%H:%M) heldout done"
