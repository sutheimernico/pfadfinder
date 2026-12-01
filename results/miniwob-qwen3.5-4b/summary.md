# pfadfinder run: miniwob-qwen3.5-4b

48 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:4b plan=off change_obs=on verify=off** (48 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b plan=off change_obs=on verify=off | 48 (24) | 0 | 34 | 71% [57%-82%] | 71% [57%-82%] | 2 | 56.7 | 28.7 | 1504 | 192 | 771 | 35% | 0 | baseline |

### Per task: qwen3.5:4b plan=off change_obs=on verify=off

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 2 | 2 | 100% [34%-100%] | 1 | 13.5 | - |
| click-button-sequence | 2 | 2 | 100% [34%-100%] | 2 | 28.9 | - |
| click-link | 2 | 0 | 0% [0%-66%] | 7 | 119.6 | invalid_action |
| click-option | 2 | 2 | 100% [34%-100%] | 2 | 30.3 | - |
| click-checkboxes | 2 | 2 | 100% [34%-100%] | 2.5 | 42.0 | - |
| click-dialog | 2 | 2 | 100% [34%-100%] | 3.5 | 59.4 | - |
| click-dialog-2 | 2 | 2 | 100% [34%-100%] | 1 | 16.5 | - |
| click-tab | 2 | 2 | 100% [34%-100%] | 1 | 16.4 | - |
| click-tab-2-easy | 2 | 0 | 0% [0%-66%] | 9 | 163.6 | max_steps |
| click-test | 2 | 2 | 100% [34%-100%] | 1 | 9.2 | - |
| click-test-2 | 2 | 2 | 100% [34%-100%] | 1 | 8.8 | - |
| click-widget | 2 | 1 | 50% [9%-91%] | 1.5 | 23.1 | gave_up |
| click-collapsible-nodelay | 2 | 0 | 0% [0%-66%] | 7 | 124.6 | env_fail |
| enter-text | 2 | 2 | 100% [34%-100%] | 2 | 28.8 | - |
| enter-text-2 | 2 | 2 | 100% [34%-100%] | 2 | 31.3 | - |
| enter-password | 2 | 2 | 100% [34%-100%] | 3 | 51.2 | - |
| focus-text | 2 | 2 | 100% [34%-100%] | 1 | 8.2 | - |
| focus-text-2 | 2 | 2 | 100% [34%-100%] | 1 | 8.5 | - |
| login-user | 2 | 2 | 100% [34%-100%] | 3 | 49.5 | - |
| navigate-tree | 2 | 0 | 0% [0%-66%] | 8 | 140.0 | premature_done |
| choose-list | 2 | 1 | 50% [9%-91%] | 3 | 45.9 | loop |
| use-autocomplete-nodelay | 2 | 1 | 50% [9%-91%] | 5 | 93.0 | premature_done |
| email-inbox-delete | 2 | 0 | 0% [0%-66%] | 10 | 174.8 | invalid_action |
| search-engine | 2 | 1 | 50% [9%-91%] | 4 | 73.0 | env_fail |

### Failure taxonomy

| failure class | qwen3.5:4b plan=off change_obs=on verify=off |
|---|---|
| env_fail | 3 |
| premature_done | 2 |
| invalid_action | 4 |
| loop | 2 |
| max_steps | 1 |
| gave_up | 2 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
