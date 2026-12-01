# pfadfinder run: ablation-miniwob-4b-nochange-v1.1

24 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:4b plan=off change_obs=off verify=off** (24 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b plan=off change_obs=off verify=off | 24 (24) | 0 | 20 | 83% [64%-93%] | 83% [64%-93%] | 2 | 51.3 | 34.1 | 1079 | 137 | 717 | 7% | 0 | baseline |

### Per task: qwen3.5:4b plan=off change_obs=off verify=off

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 1 | 1 | 100% [21%-100%] | 1 | 23.1 | - |
| click-button-sequence | 1 | 1 | 100% [21%-100%] | 2 | 33.2 | - |
| click-link | 1 | 1 | 100% [21%-100%] | 1 | 17.4 | - |
| click-option | 1 | 1 | 100% [21%-100%] | 2 | 36.7 | - |
| click-checkboxes | 1 | 1 | 100% [21%-100%] | 4 | 77.0 | - |
| click-dialog | 1 | 1 | 100% [21%-100%] | 4 | 78.4 | - |
| click-dialog-2 | 1 | 1 | 100% [21%-100%] | 1 | 18.9 | - |
| click-tab | 1 | 1 | 100% [21%-100%] | 1 | 18.4 | - |
| click-tab-2-easy | 1 | 1 | 100% [21%-100%] | 1 | 17.4 | - |
| click-test | 1 | 1 | 100% [21%-100%] | 1 | 16.1 | - |
| click-test-2 | 1 | 1 | 100% [21%-100%] | 1 | 17.2 | - |
| click-widget | 1 | 1 | 100% [21%-100%] | 1 | 20.5 | - |
| click-collapsible-nodelay | 1 | 0 | 0% [0%-79%] | 7 | 164.5 | env_fail |
| enter-text | 1 | 1 | 100% [21%-100%] | 2 | 43.0 | - |
| enter-text-2 | 1 | 1 | 100% [21%-100%] | 2 | 38.6 | - |
| enter-password | 1 | 1 | 100% [21%-100%] | 3 | 54.4 | - |
| focus-text | 1 | 1 | 100% [21%-100%] | 1 | 14.9 | - |
| focus-text-2 | 1 | 1 | 100% [21%-100%] | 1 | 15.1 | - |
| login-user | 1 | 1 | 100% [21%-100%] | 3 | 59.0 | - |
| navigate-tree | 1 | 0 | 0% [0%-79%] | 5 | 133.8 | loop |
| choose-list | 1 | 1 | 100% [21%-100%] | 2 | 35.9 | - |
| use-autocomplete-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 47.3 | - |
| email-inbox-delete | 1 | 0 | 0% [0%-79%] | 10 | 196.0 | max_steps |
| search-engine | 1 | 0 | 0% [0%-79%] | 3 | 54.7 | env_fail |

### Failure taxonomy

| failure class | qwen3.5:4b plan=off change_obs=off verify=off |
|---|---|
| env_fail | 2 |
| loop | 1 |
| max_steps | 1 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
