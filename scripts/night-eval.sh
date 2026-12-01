#!/usr/bin/env bash
# Night eval sequence (2026-12-01). Resumable: rerunning skips finished episodes.
set -u
cd "$(dirname "$0")/.."
run() { echo "=== $(date +%H:%M) $*"; uv run pfadfinder eval "$@"; }
run --suite miniwob --seeds 0 1 --model qwen3.5:4b --out results/miniwob-qwen3.5-4b
run --suite kiosk --seeds 0 --model qwen3.5:4b --out results/kiosk-qwen3.5-4b
run --suite miniwob --seeds 0 --model qwen3.5:4b --no-change --out results/ablation-miniwob-4b-nochange
ollama list | grep -q "qwen3.5:9b" && run --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b
run --suite miniwob --seeds 0 --model qwen2.5:7b --out results/miniwob-qwen2.5-7b
echo "=== $(date +%H:%M) all done"
