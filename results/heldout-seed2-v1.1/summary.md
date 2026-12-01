# pfadfinder run: heldout-seed2-v1.1

24 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:4b plan=off change_obs=on verify=off** (24 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b plan=off change_obs=on verify=off | 24 (24) | 0 | 21 | 88% [69%-96%] | 88% [69%-96%] | 2 | 82.5 | 58.3 | 1164 | 133 | 767 | 16% | 0 | baseline |

### Per task: qwen3.5:4b plan=off change_obs=on verify=off

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 1 | 1 | 100% [21%-100%] | 1 | 34.8 | - |
| click-button-sequence | 1 | 1 | 100% [21%-100%] | 2 | 96.3 | - |
| click-link | 1 | 1 | 100% [21%-100%] | 1 | 23.9 | - |
| click-option | 1 | 1 | 100% [21%-100%] | 2 | 67.5 | - |
| click-checkboxes | 1 | 1 | 100% [21%-100%] | 4 | 117.0 | - |
| click-dialog | 1 | 1 | 100% [21%-100%] | 4 | 116.9 | - |
| click-dialog-2 | 1 | 1 | 100% [21%-100%] | 1 | 28.4 | - |
| click-tab | 1 | 1 | 100% [21%-100%] | 1 | 25.3 | - |
| click-tab-2-easy | 1 | 1 | 100% [21%-100%] | 1 | 39.0 | - |
| click-test | 1 | 1 | 100% [21%-100%] | 1 | 25.7 | - |
| click-test-2 | 1 | 1 | 100% [21%-100%] | 1 | 24.3 | - |
| click-widget | 1 | 0 | 0% [0%-79%] | 10 | 302.8 | invalid_action |
| click-collapsible-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 69.1 | - |
| enter-text | 1 | 0 | 0% [0%-79%] | 2 | 58.2 | env_fail |
| enter-text-2 | 1 | 1 | 100% [21%-100%] | 2 | 54.0 | - |
| enter-password | 1 | 1 | 100% [21%-100%] | 3 | 80.3 | - |
| focus-text | 1 | 1 | 100% [21%-100%] | 1 | 25.2 | - |
| focus-text-2 | 1 | 1 | 100% [21%-100%] | 1 | 35.2 | - |
| login-user | 1 | 1 | 100% [21%-100%] | 3 | 106.8 | - |
| navigate-tree | 1 | 1 | 100% [21%-100%] | 1 | 47.3 | - |
| choose-list | 1 | 1 | 100% [21%-100%] | 2 | 77.3 | - |
| use-autocomplete-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 52.8 | - |
| email-inbox-delete | 1 | 0 | 0% [0%-79%] | 10 | 394.6 | max_steps |
| search-engine | 1 | 1 | 100% [21%-100%] | 3 | 77.2 | - |

### Failure taxonomy

| failure class | qwen3.5:4b plan=off change_obs=on verify=off |
|---|---|
| env_fail | 1 |
| invalid_action | 1 |
| max_steps | 1 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
