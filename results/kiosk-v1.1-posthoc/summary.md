# pfadfinder run: kiosk-v1.1-posthoc

8 episodes. Success = environment state, never an LLM judge.

## Suite: kiosk

Baseline for deltas: **qwen3.5:4b plan=on change_obs=on verify=on** (8 episodes).

### Configurations

| config | n (unique tasks) | infra | success | rate, all episodes [95% CI] | rate, non-infra episodes [95% CI] | median steps | s/episode | s/success | uncached prompt tok/episode | completion tok/episode | uncached prompt tok/success | invalid rate | truncated calls | delta vs baseline (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:4b plan=on change_obs=on verify=on | 8 (8) | 2 | 3 | 38% [14%-69%] | 50% [19%-81%] | 6.5 | 454.6 | 425.7 | 7582 | 488 | 6873 | 3% | 0 | baseline |

### Per task: qwen3.5:4b plan=on change_obs=on verify=on

| task | n | success | rate [95% CI] | median steps | s/episode | main failure |
|---|---|---|---|---|---|---|
| add-jacket | 1 | 1 | 100% [21%-100%] | 5 | 317.3 | - |
| backpack-green | 1 | 0 | 0% [0%-79%] | 7 | 440.5 | premature_done |
| search-boots | 1 | 1 | 100% [21%-100%] | 5 | 583.4 | - |
| far-page-anorak | 1 | 0 | 0% [0%-79%] | 5 | 599.9 | timeout |
| cheapest-rain | 1 | 0 | 0% [0%-79%] | 6 | 285.2 | premature_done |
| tote-qty-edit | 1 | 0 | 0% [0%-79%] | 12 | 434.0 | max_steps |
| remove-jacket | 1 | 1 | 100% [21%-100%] | 10 | 376.3 | - |
| order-berlin | 1 | 0 | 0% [0%-79%] | 10 | 600.0 | timeout |

### Failure taxonomy

| failure class | qwen3.5:4b plan=on change_obs=on verify=on |
|---|---|
| premature_done | 2 |
| max_steps | 1 |
| timeout (infra) | 2 |

2 episode(s) ran past the deadline (env state still decides success).

## How to read this

- **n counts episodes over a fixed task set** (the number of unique tasks is shown in brackets). Seeds only change the environment: the LLM runs at temperature 0, so repeats are not independent draws of the model. The 95% CI therefore describes **these tasks only**; it does not generalise to unseen tasks.
- **infra** = episodes lost to infrastructure (llm_error, env_error, agent_error, timeout). The success rate is given over all episodes and over non-infra episodes.
- **Deltas** are against the named baseline, with a Newcombe hybrid-score 95% CI for the difference of two proportions; `n.s.` means the interval spans 0. Paired counts use (task, seed) pairs both groups ran.
- **uncached prompt tokens**: JSON field `prompt_tokens` is Ollama's `prompt_eval_count`, which excludes prefix tokens served from the KV cache. It understates the true prompt size; do not read it as total prompt length.
- **truncated calls**: model calls whose output was cut off at the token limit (`done_reason == length`).
