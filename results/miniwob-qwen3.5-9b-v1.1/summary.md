# pfadfinder run: miniwob-qwen3.5-9b-v1.1

24 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:9b plan=off change_obs=on verify=off** (24 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:9b plan=off change_obs=on verify=off | 24 (24) | 0 | 20 | 83% [64%-93%] | 83% [64%-93%] | 2 | 82.6 | 71.5 | 945 | 105 | 823 | 0% | 0 | baseline |

### Per task: qwen3.5:9b plan=off change_obs=on verify=off

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 1 | 1 | 100% [21%-100%] | 1 | 37.1 | - |
| click-button-sequence | 1 | 1 | 100% [21%-100%] | 2 | 53.4 | - |
| click-link | 1 | 1 | 100% [21%-100%] | 1 | 35.6 | - |
| click-option | 1 | 1 | 100% [21%-100%] | 2 | 65.4 | - |
| click-checkboxes | 1 | 1 | 100% [21%-100%] | 4 | 139.1 | - |
| click-dialog | 1 | 0 | 0% [0%-79%] | 4 | 145.1 | loop |
| click-dialog-2 | 1 | 0 | 0% [0%-79%] | 1 | 68.0 | env_fail |
| click-tab | 1 | 1 | 100% [21%-100%] | 1 | 45.9 | - |
| click-tab-2-easy | 1 | 1 | 100% [21%-100%] | 1 | 44.6 | - |
| click-test | 1 | 1 | 100% [21%-100%] | 1 | 33.8 | - |
| click-test-2 | 1 | 1 | 100% [21%-100%] | 1 | 27.2 | - |
| click-widget | 1 | 1 | 100% [21%-100%] | 1 | 46.1 | - |
| click-collapsible-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 91.4 | - |
| enter-text | 1 | 1 | 100% [21%-100%] | 2 | 85.3 | - |
| enter-text-2 | 1 | 1 | 100% [21%-100%] | 2 | 86.5 | - |
| enter-password | 1 | 1 | 100% [21%-100%] | 3 | 134.4 | - |
| focus-text | 1 | 1 | 100% [21%-100%] | 1 | 30.8 | - |
| focus-text-2 | 1 | 1 | 100% [21%-100%] | 1 | 31.6 | - |
| login-user | 1 | 1 | 100% [21%-100%] | 3 | 97.0 | - |
| navigate-tree | 1 | 0 | 0% [0%-79%] | 4 | 164.6 | loop |
| choose-list | 1 | 1 | 100% [21%-100%] | 2 | 74.3 | - |
| use-autocomplete-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 63.9 | - |
| email-inbox-delete | 1 | 0 | 0% [0%-79%] | 5 | 174.4 | loop |
| search-engine | 1 | 1 | 100% [21%-100%] | 6 | 206.7 | - |

### Failure taxonomy

| failure class | qwen3.5:9b plan=off change_obs=on verify=off |
|---|---|
| env_fail | 1 |
| loop | 3 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
