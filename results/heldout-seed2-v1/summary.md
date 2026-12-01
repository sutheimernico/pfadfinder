# pfadfinder run: heldout-seed2-v1

24 episodes. Success = environment state, never an LLM judge.

## Suite: miniwob

Baseline for deltas: **qwen3.5:4b plan=off change_obs=on verify=off** (24 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b plan=off change_obs=on verify=off | 24 (24) | 0 | 18 | 75% [55%-88%] | 75% [55%-88%] | 2 | 93.5 | 48.6 | 1595 | 203 | 819 | 35% | 0 | baseline |

### Per task: qwen3.5:4b plan=off change_obs=on verify=off

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| click-button | 1 | 1 | 100% [21%-100%] | 1 | 30.4 | - |
| click-button-sequence | 1 | 1 | 100% [21%-100%] | 2 | 42.2 | - |
| click-link | 1 | 0 | 0% [0%-79%] | 10 | 271.1 | invalid_action |
| click-option | 1 | 1 | 100% [21%-100%] | 2 | 47.9 | - |
| click-checkboxes | 1 | 1 | 100% [21%-100%] | 4 | 115.7 | - |
| click-dialog | 1 | 1 | 100% [21%-100%] | 4 | 94.1 | - |
| click-dialog-2 | 1 | 1 | 100% [21%-100%] | 1 | 20.0 | - |
| click-tab | 1 | 1 | 100% [21%-100%] | 1 | 23.1 | - |
| click-tab-2-easy | 1 | 0 | 0% [0%-79%] | 10 | 244.9 | max_steps |
| click-test | 1 | 1 | 100% [21%-100%] | 1 | 16.9 | - |
| click-test-2 | 1 | 1 | 100% [21%-100%] | 1 | 20.5 | - |
| click-widget | 1 | 0 | 0% [0%-79%] | 10 | 236.3 | invalid_action |
| click-collapsible-nodelay | 1 | 1 | 100% [21%-100%] | 2 | 38.1 | - |
| enter-text | 1 | 1 | 100% [21%-100%] | 2 | 76.4 | - |
| enter-text-2 | 1 | 1 | 100% [21%-100%] | 2 | 44.2 | - |
| enter-password | 1 | 1 | 100% [21%-100%] | 3 | 74.9 | - |
| focus-text | 1 | 1 | 100% [21%-100%] | 1 | 17.6 | - |
| focus-text-2 | 1 | 1 | 100% [21%-100%] | 1 | 15.6 | - |
| login-user | 1 | 1 | 100% [21%-100%] | 3 | 56.4 | - |
| navigate-tree | 1 | 0 | 0% [0%-79%] | 10 | 288.1 | invalid_action |
| choose-list | 1 | 1 | 100% [21%-100%] | 2 | 46.8 | - |
| use-autocomplete-nodelay | 1 | 0 | 0% [0%-79%] | 8 | 260.1 | premature_done |
| email-inbox-delete | 1 | 0 | 0% [0%-79%] | 2 | 67.8 | premature_done |
| search-engine | 1 | 1 | 100% [21%-100%] | 3 | 94.6 | - |

### Failure taxonomy

| failure class | qwen3.5:4b plan=off change_obs=on verify=off |
|---|---|
| premature_done | 2 |
| invalid_action | 3 |
| max_steps | 1 |

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
