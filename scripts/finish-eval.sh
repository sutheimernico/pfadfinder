#!/usr/bin/env bash
# Finishing eval for v1.1 (night of 2026-12-02). Resumable: rerunning skips finished episodes.
# Two phases around equity-scout's memory-heavy night jobs (~03:55-05:00):
#   phase1  02:00-03:50  v1.1 4B on the reported seeds 0-1, then 9B on seed 0
#   phase2  05:00-05:50  9B leftovers, then the change-observation ablation on seed 0
# Every phase stops hard at its deadline; a killed episode is rerun on the next start.
set -u
cd "$(dirname "$0")/.."

PHASE="${1:?phase1|phase2|all}"
case "$PHASE" in
  phase1) DEADLINE="03:50" ;;
  phase2) DEADLINE="05:50" ;;
  all) DEADLINE="now + 6 hours" ;;  # daytime: one pass, no equity-scout night window to avoid
  *) echo "unknown phase $PHASE"; exit 2 ;;
esac
END=$(date -d "$DEADLINE" +%s)

left() { echo $(( END - $(date +%s) )); }
free_gb() { awk '/MemAvailable/ {printf "%d", $2 / 1048576}' /proc/meminfo; }

unload() {  # `ollama stop` returns before the memory is freed; wait so the RAM floor is real
  for m in qwen3.5:4b qwen3.5:9b; do ollama stop "$m" >/dev/null 2>&1; done
  for _ in $(seq 30); do [ "$(ollama ps | wc -l)" -le 1 ] && return; sleep 2; done
}

run() {  # run <min free GB> <eval args...>
  local need="$1"; shift
  unload
  local secs; secs=$(left)
  if [ "$secs" -le 120 ]; then echo "=== $(date +%H:%M) deadline $DEADLINE reached, skip: $*"; return; fi
  if [ "$(free_gb)" -lt "$need" ]; then
    echo "=== $(date +%H:%M) only $(free_gb) GB free (< $need), skip: $*"; return
  fi
  echo "=== $(date +%H:%M) [$(free_gb) GB free, ${secs}s left] $*"
  timeout --signal=INT --kill-after=60 "$secs" uv run pfadfinder eval "$@"
}

if [ "$PHASE" = all ]; then
  run 6 --suite miniwob --seeds 0 1 --model qwen3.5:4b --out results/miniwob-qwen3.5-4b-v1.1
  run 6 --suite miniwob --seeds 0 --model qwen3.5:4b --no-change --out results/ablation-miniwob-4b-nochange-v1.1
  run 9 --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b-v1.1
elif [ "$PHASE" = phase1 ]; then
  run 6 --suite miniwob --seeds 0 1 --model qwen3.5:4b --out results/miniwob-qwen3.5-4b-v1.1
  run 9 --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b-v1.1
else
  run 9 --suite miniwob --seeds 0 --model qwen3.5:9b --out results/miniwob-qwen3.5-9b-v1.1
  run 6 --suite miniwob --seeds 0 --model qwen3.5:4b --no-change --out results/ablation-miniwob-4b-nochange-v1.1
fi
unload
echo "=== $(date +%H:%M) $PHASE done"
