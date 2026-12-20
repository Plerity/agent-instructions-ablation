# results/

One JSON record per run, written by `aia run`: `<split>/<model tag>/<variant>/<task>.json` (`<task>.s1.json` for seed 1).
A record holds the task, variant, model id, seed, the turn count and token usage, the stop reason, the convention
verdicts with their findings, the test outcome, the diff the agent left, and the transcript (assistant text, tool calls
and tool results; home directories and loopback addresses are scrubbed, tool-call ids are renumbered).

| folder | what it is |
|---|---|
| `heldout/anthropic-claude-haiku-5-5/` | Claude Haiku 5.5: `none`, `short`, `short_check` on all 40 tasks, `long` on h01 to h13 |
| `heldout/ollama-gpt-oss-20b/` | gpt-oss 20B: the five main variants on 40 tasks, the leave-one-out variants on the tasks that offer the convention, and `short` seed 1 (`*.s1.json`) |
| `followup_turns48/heldout/ollama-gpt-oss-20b/` | `short` and `short_check` again with a 48-turn limit (a follow-up, not in the plan) |
| `dev/ollama-gpt-oss-20b/` | `none`, `long`, `short`, `short_check` on five development tasks, run after the held-out runs as the baselines the workshop's second exercise compares with. They are not the development runs that shaped the harness (those are not stored here; see the README, "Development") |
| `REPORT_*.md` | `aia report` output for each of the above |

Run on: Python 3.12.3, fastapi 0.136.1, httpx 0.28.1, pydantic 2.11.10, requests 2.33.1, pytest 9.0.3, Ollama server
0.32.15. Records written by this release do not store these versions or whether Claude's `temperature` field was applied
(later records store `temperature_applied`). Records carry no hash; `aia report` trusts them.

Rebuild the tables: `aia report --split heldout --model ollama:gpt-oss:20b` (and `--model anthropic:claude-haiku-5-5`;
`--results results/followup_turns48` for the follow-up). Read a run: `aia inspect --split heldout --model <model> --variant
<variant> --task h11 --transcript`.
