# pfadfinder run: miniwob-qwen3.5-4b-v1.1

96 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:4b code_version=360e376c86** (48 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b code_version=360e376c86 | 48 (24) | 0 | 39 | 81% [68%-90%] | 81% [68%-90%] | 2 | 47.1 | 29.0 | 1186 | 141 | 726 | 7% | 0 | baseline |
| qwen3.5:4b code_version=e38ece7c65 | 48 (24) | 0 | 39 | 81% [68%-90%] | 81% [68%-90%] | 2 | 48.8 | 30.3 | 1186 | 141 | 726 | 7% | 0 | +0 pp [-16, +16] n.s.; paired n=48: 0 wins / 0 losses |

### Per task: qwen3.5:4b code_version=360e376c86

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 2 | 2 | 100% [34%-100%] | 1 | 14.8 | - |
| click-button-sequence | 2 | 2 | 100% [34%-100%] | 2 | 31.8 | - |
| click-link | 2 | 2 | 100% [34%-100%] | 1 | 15.9 | - |
| click-option | 2 | 2 | 100% [34%-100%] | 2 | 31.3 | - |
| click-checkboxes | 2 | 2 | 100% [34%-100%] | 2.5 | 44.5 | - |
| click-dialog | 2 | 2 | 100% [34%-100%] | 3.5 | 63.2 | - |
| click-dialog-2 | 2 | 2 | 100% [34%-100%] | 1 | 17.6 | - |
| click-tab | 2 | 2 | 100% [34%-100%] | 1 | 18.1 | - |
| click-tab-2-easy | 2 | 2 | 100% [34%-100%] | 1 | 18.0 | - |
| click-test | 2 | 2 | 100% [34%-100%] | 1 | 9.2 | - |
| click-test-2 | 2 | 2 | 100% [34%-100%] | 1 | 9.8 | - |
| click-widget | 2 | 1 | 50% [9%-91%] | 1.5 | 23.7 | gave_up |
| click-collapsible-nodelay | 2 | 0 | 0% [0%-66%] | 7 | 134.2 | env_fail |
| enter-text | 2 | 2 | 100% [34%-100%] | 2 | 30.8 | - |
| enter-text-2 | 2 | 2 | 100% [34%-100%] | 2 | 36.8 | - |
| enter-password | 2 | 2 | 100% [34%-100%] | 3 | 52.2 | - |
| focus-text | 2 | 2 | 100% [34%-100%] | 1 | 8.5 | - |
| focus-text-2 | 2 | 2 | 100% [34%-100%] | 1 | 8.4 | - |
| login-user | 2 | 2 | 100% [34%-100%] | 3 | 51.0 | - |
| navigate-tree | 2 | 1 | 50% [9%-91%] | 3 | 55.6 | loop |
| choose-list | 2 | 1 | 50% [9%-91%] | 2.5 | 41.8 | premature_done |
| use-autocomplete-nodelay | 2 | 1 | 50% [9%-91%] | 5 | 101.8 | premature_done |
| email-inbox-delete | 2 | 0 | 0% [0%-66%] | 10 | 225.4 | max_steps |
| search-engine | 2 | 1 | 50% [9%-91%] | 4 | 86.2 | env_fail |

### Per task: qwen3.5:4b code_version=e38ece7c65

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 2 | 2 | 100% [34%-100%] | 1 | 19.0 | - |
| click-button-sequence | 2 | 2 | 100% [34%-100%] | 2 | 32.5 | - |
| click-link | 2 | 2 | 100% [34%-100%] | 1 | 15.6 | - |
| click-option | 2 | 2 | 100% [34%-100%] | 2 | 32.2 | - |
| click-checkboxes | 2 | 2 | 100% [34%-100%] | 2.5 | 47.4 | - |
| click-dialog | 2 | 2 | 100% [34%-100%] | 3.5 | 69.3 | - |
| click-dialog-2 | 2 | 2 | 100% [34%-100%] | 1 | 18.2 | - |
| click-tab | 2 | 2 | 100% [34%-100%] | 1 | 19.6 | - |
| click-tab-2-easy | 2 | 2 | 100% [34%-100%] | 1 | 19.3 | - |
| click-test | 2 | 2 | 100% [34%-100%] | 1 | 10.6 | - |
| click-test-2 | 2 | 2 | 100% [34%-100%] | 1 | 9.4 | - |
| click-widget | 2 | 1 | 50% [9%-91%] | 1.5 | 24.9 | gave_up |
| click-collapsible-nodelay | 2 | 0 | 0% [0%-66%] | 7 | 136.5 | env_fail |
| enter-text | 2 | 2 | 100% [34%-100%] | 2 | 31.1 | - |
| enter-text-2 | 2 | 2 | 100% [34%-100%] | 2 | 33.1 | - |
| enter-password | 2 | 2 | 100% [34%-100%] | 3 | 53.9 | - |
| focus-text | 2 | 2 | 100% [34%-100%] | 1 | 8.9 | - |
| focus-text-2 | 2 | 2 | 100% [34%-100%] | 1 | 9.2 | - |
| login-user | 2 | 2 | 100% [34%-100%] | 3 | 53.5 | - |
| navigate-tree | 2 | 1 | 50% [9%-91%] | 3 | 62.4 | loop |
| choose-list | 2 | 1 | 50% [9%-91%] | 2.5 | 42.4 | premature_done |
| use-autocomplete-nodelay | 2 | 1 | 50% [9%-91%] | 5 | 106.0 | premature_done |
| email-inbox-delete | 2 | 0 | 0% [0%-66%] | 10 | 229.3 | max_steps |
| search-engine | 2 | 1 | 50% [9%-91%] | 4 | 86.3 | env_fail |

### Failure taxonomy

| failure class | qwen3.5:4b code_version=360e376c86 | qwen3.5:4b code_version=e38ece7c65 |
|---|---|---|
| env_fail | 3 | 3 |
| premature_done | 2 | 2 |
| loop | 1 | 1 |
| max_steps | 2 | 2 |
| gave_up | 1 | 1 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
