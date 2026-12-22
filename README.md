# agent-instructions-ablation

- **What it is for:** Testing whether the lines of a coding agent's written instructions change what it does: the same tasks with and without each piece of guidance, each diff checked for six conventions by static code checks.
- **Who would use it:** Teams who want to test whether their own instructions change an agent's behaviour; the conventions here are the author's, and the workshop folder is for replacing them with yours.
- **Headline result:** On 40 tasks in a synthetic order service, one run per task and variant, Claude Haiku 5.5 followed 93% of the conventions with no guidance and 100% with a short file. gpt-oss 20B added a new test in 0 of 40 runs with no guidance, the long file or the short file. A check in the agent loop, which applies the grader's own rules, raised the share of runs with a new test to 65%, but tasks passed fell from 53% to 33% at the 24-turn limit, a drop whose interval includes zero; a 48-turn rerun found 63% against 38%, a drop whose interval excludes zero.

Measures which lines of a coding agent's written instructions change what it does: the same tasks with and
without each piece of guidance, with the diffs checked by code. Python 3.10+; the harness has no runtime
dependencies.

## Results

Held-out run: 40 tasks the harness was not tuned on, one run per task and variant, temperature 0 requested (see "One
run per cell" for what that did and did not guarantee), 24 turns at most. Dates are UTC. Run on: Python 3.12.3,
fastapi 0.136.1, httpx 0.28.1, pydantic 2.11.10, requests 2.33.1, pytest 9.0.3, Ollama server 0.32.15. Package
versions are unbounded in `pyproject.toml`; a later install (fastapi 0.168.3, httpx 0.29.0) passed the same tests.
"Tasks passed" means the task's hidden acceptance test and the whole suite are green.
"Conventions followed" is the share of (task, convention) pairs the task offered that the diff followed, counted
by static checks written before the runs (see "How the checks work"). Brackets are 95% bootstrap intervals over
tasks (10,000 resamples); with 40 tasks overall and 6 to 15 per convention they are wide, and they are printed
because they are the finding as much as the point estimates are.

**Claude Haiku 5.5** (`claude-haiku-5-5`), 2026-12-17. `long` was run on tasks h01 to h13 only (the spend limit
ended the run), and `short_examples` and the leave-one-out variants were not run on Claude.

| variant | tasks passed | conventions followed | money | migration | layering | audit | tests | dependency |
|---|---|---|---|---|---|---|---|---|
| none | 100% [100, 100] | 93% [86, 98] | 79% [57, 100] | 100% | 100% | 100% | 90% [80, 98] | 100% |
| long (h01 to h13) | 100% | 100% | 100% | 100% | 100% | 100% | 100% | n/a |
| short | 100% [100, 100] | 100% [100, 100] | 100% | 100% | 100% | 100% | 100% | 100% |
| short + check | 98% [93, 100] | 100% [100, 100] | 100% | 100% | 100% | 100% | 100% | 100% |

**gpt-oss 20B** (`gpt-oss:20b` through Ollama, reasoning level low), 2026-12-17 and 2026-12-18.

| variant | tasks passed | conventions followed | money | migration | layering | audit | tests | dependency | mean turns |
|---|---|---|---|---|---|---|---|---|---|
| none | 38% [23, 53] | 46% [40, 52] | 79% [57, 100] | 30% [0, 60] | 92% [75, 100] | 93% [80, 100] | 0% | 100% | 13.3 |
| long | 55% [40, 70] | 55% [48, 60] | 79% [57, 100] | 100% | 100% | 93% [80, 100] | 0% | 100% | 13.3 |
| short | 53% [38, 68] | 53% [47, 57] | 79% [57, 100] | 80% [50, 100] | 100% | 93% [80, 100] | 0% | 100% | 14.1 |
| short + examples | 48% [33, 63] | 54% [47, 60] | 79% [57, 100] | 100% | 92% [75, 100] | 87% [67, 100] | 3% [0, 8] | 100% | 14.2 |
| short + check | 33% [18, 48] | 86% [80, 91] | 100% | 100% | 100% | 100% | 65% [50, 80] | 100% | 20.9 |

Intervals shown as a bare percentage have no spread in the resamples (every task agreed). `[100, 100]` and `[0, 0]`
mean that all of the tasks agreed, not that the rate is certain: with 40 tasks an exact binomial 95% bound on 40 of 40
would still reach down to about 91% (6 of 6 tasks: 54%; 0 of 40: up to 9%).

**Rounding.** One rule for every printed percentage and difference in the reports, the demo, the workshop output and
this document: the value is computed from integer counts (exact fractions, never binary floats) and rounded half up, so
a value exactly halfway goes to the larger number. With 40 tasks every rate is a multiple of 2.5, so this matters:
21 of 40 prints as 53, and a difference of -42.5 points prints as -42. `aia report --decimals 1` prints one decimal.

The full tables, with every difference between variants and its interval, are in `results/REPORT_heldout_*.md`; they
are written by `aia report` from the stored run records.

### What the numbers support

Each line says what an interval does and does not separate from zero.

1. **A strong model mostly needs no instructions here, and two lines still helped.** Claude Haiku 5.5 passed every
   task with no guidance and followed 93% of the conventions it was offered. Writing the short file raised that by
   7 points [+2, +14], which excludes zero. Four of the seven misses without guidance were a missing test, and a new
   test went from 90% to 100% (+10 points [+3, +20]). The other three were money names: that line moved 79% to
   100% (+21 points [0, +43], 14 tasks), and that interval touches zero, so it is not separated. All three of
   Claude's money misses without guidance were naming findings only, on local variables named `discounted_subtotal`,
   `total` or `revenue`; none had float, Decimal or `/` arithmetic (see the limits of the money check and the "Money
   findings" table in the reports). The other four conventions were followed with no guidance at all, so the lines
   for them changed nothing measurable. The pre-edit check never fired on Claude with the short file in place (0
   rejections in 40 runs).
2. **A weaker model ignored the tests line completely.** gpt-oss 20B added a new test in 0 of 40 runs with no
   guidance, 0 of 40 with the long file, 0 of 40 with the short file and 1 of 40 with worked examples. Only the in-code check
   moved it: 65% [50, 80], a gain of 65 points [+50, +80] over the short file. The check applies the same rules as the
   grader, and the tests rule is exactly what it demands at `finish`, so this is compliance with the named rule, not a
   finding about enforcement in general.
3. **A written line can carry weight for one convention and none for another, for the same model.** For gpt-oss, the
   migration lines took that convention from 30% to 80% with the short file (+50 points [+20, +80]) and to 100% with
   the long file (+70 points [+40, +100]). The layering, audit and dependency lines were not separated from zero
   (92% to 100%, 93% to 93%, 100% to 100%; removing the audit line cost -13 [-33, 0], the dependency line -17
   [-50, 0]). One possible reason is that the code already states the rule (see "What none means" below), which this
   experiment did not test. In the 63 seed-0 held-out runs that offered the dependency convention (45 gpt-oss, 18
   Claude), `requests` was imported once, in the run with the dependency line removed (`short_minus_dependency`, h21).
   The money line did not change gpt-oss's count (3 of 14 tasks with a money finding under `none`, `long` and `short`)
   but changed their kind: with no guidance all 3 had a float, Decimal or `/` finding; with the long file all 3 were
   naming findings only; with the short file 2 were naming only and 1 had arithmetic.
4. **Enforcement bought adherence and cost task success, for the weaker model.** With the check, gpt-oss followed
   86% of conventions against 53% for the short file (+33 points [+25, +42]), and passed 33% of tasks against 53%
   (-20 points [-40, 0], which includes zero). The runs got longer (20.9 turns on average against 14.1) and 22 of
   40 hit the 24-turn limit, against 5 of 40 for the short file. A rerun of both with 48 turns did not close the
   gap (see "Follow-up runs", a run chosen after the main results): the short file passed 63% [48, 78] and the check
   38% [23, 53], a difference of -25 points [-42, -7] that this time excludes zero. The check also only runs when the model calls `finish`, and in 18
   of the 40 check runs at 48 turns (7 of 40 at 24 turns) the model ended with a prose reply instead. Against `long`,
   the written-only variant with the highest conventions-followed rate at 24 turns (picked after seeing the results),
   the check passed fewer tasks (-22 points [-42, -2], which excludes zero) and followed more conventions (+31 [+23,
   +40]). The check applies the same rules as the grader, so the conventions figure is not an independent score.
5. **Which single line mattered did not separate at this size.** Leaving one line out of the short file on only the
   tasks that offer its convention (gpt-oss, 6 to 40 tasks each) gave changes of -30 points for migration
   [-60, 0], -17 for dependency [-50, 0], -13 for audit [-33, 0], -7 for money [-21, 0], 0 for layering and 0 for
   tests. No interval excludes zero. The direction for migration matches the none-versus-short result above;
   nothing else here is more than a hint.

**Many intervals, no correction.** The three reports print over 100 intervals (76 for gpt-oss alone) with no adjustment
for multiple comparisons, and the claims above were chosen from them after the results were seen. Read an interval
that excludes zero as a lead, not a confirmed effect.

### What they do not support

* A ranking of the two models. The loop was written once and suits models differently: in development gpt-oss wrote
  patch markers into files, and in the held-out runs it spent turns on malformed edits, while Claude Haiku finished
  almost every task in 7 turns. The comparison is between ways of instructing one model, and even that is one run
  per cell.
* An effect size for any single line. Between written variants, per convention (6 to 15 tasks), nothing smaller than
  about 50 points was separated from zero here; the one smaller per-convention difference that was separated is the
  check's effect on money in the 48-turn follow-up (+29 points [+7, +50]), which is not a single written line. Across
  all tasks, a 6-point gain in conventions followed was separated (it pools 97 task-convention pairs) while 15 to 20
  points of tasks passed was not.
* That the check variant "works better" than prose. It shares its rules with the grader (see "How the checks work"),
  so its adherence is bounded by whether the agent could act on a rejection, not a second opinion on quality.
* Anything about your repository. The conventions are the author's; yours are the point of `workshop/`.

## What this is

Teams rolling out coding agents write an instructions file and a set of rules, and rarely check that the agent
behaves differently because of them. This repository runs the same 40 held-out tasks on a synthetic order service
(`target/`: FastAPI, SQLite, migrations, a deploy script, six conventions an outsider would break) under no
guidance, a long file, a short file, the short file with worked examples, the short file with a pre-edit check that
rejects a violating edit with the reason, and the short file with one line removed at a time. A minimal agent loop
(list, read, write, edit, run tests, finish) edits a scratch copy and runs that copy's tests in a subprocess with a
timeout and a guard that blocks outbound TCP connects made through Python's `socket.connect`; static rules over the diff say which conventions each run followed, apart from whether the
tests pass, and the report puts bootstrap intervals on every difference. A 60-minute workshop built from the
results is in `workshop/`.

## Quick start

```bash
git clone https://github.com/plerity/agent-instructions-ablation
cd agent-instructions-ablation
python -m venv .venv && . .venv/bin/activate
pip install -e ".[eval]"          # fastapi, httpx, requests and pytest; the harness itself has no dependencies
aia doctor                        # checks the extras and that the target's own tests are green

# offline: nothing below calls a model
aia demo --replay                 # about 65 seconds, built from stored runs
aia report --split heldout --model ollama:gpt-oss:20b          # the tables above, from results/
aia report --split heldout --model anthropic:claude-haiku-5-5
aia inspect --split heldout --model ollama:gpt-oss:20b --variant short --task h11 --transcript
aia validate-tasks                # each task fails before and passes with its reference solution (about 2 minutes)
aia prereg verify                 # the checks, tasks, guidance and target match the pin made before the held-out runs
PYTHONPATH=src python -m pytest -q tests/

# live
aia run --split heldout --model ollama:gpt-oss:20b --variants main --workers 4
ANTHROPIC_API_KEY=... aia run --split heldout --model anthropic:claude-haiku-5-5 --variants none,short,short_check --budget-usd 3
aia run --split heldout --model ollama:gpt-oss:20b --variants loo --loo-applicable-only
```

A plain `pip install .` installs only the package: `aia demo --replay` works from it (the replay file is package data),
and every other command stops with a message asking for a checkout, so use `pip install -e .` in a clone as above.

`aia run` stores one JSON record per (model, variant, task) under `results/` and skips cells that already have one,
so an interrupted run resumes. The Ollama address and the API address are flags (`--ollama-url`); the API key is read
from the environment and goes nowhere else. Run it only on a machine you are willing to expose to model-written
code (see `SECURITY.md`). Cost: the 133 Claude Haiku 5.5 runs behind the table above used about 476,000 output
tokens, 5.4 million cache-read tokens and 1.2 million cache-write tokens, roughly $4.4 at assumed list prices of $1
and $5 per million input and output tokens (cache reads at 0.1 times and writes at 1.25 times the input price). The
token counts are exact; the dollars are an estimate and were not checked against an invoice.

## How the evaluation is scored

**Tasks.** Each file in `tasks/heldout/` (and `tasks/dev/`) holds a request, the list of conventions it offers a
chance to break, a hidden acceptance test, and a reference solution. The acceptance test is copied into the scratch
copy only after the agent has finished. Tests are written so that a task can pass while a convention is broken (a
float-based discount passes the same test as an integer one); that is what makes "tests green, convention broken"
visible. `aia validate-tasks` proves, for all 50, that the acceptance test fails on the untouched repository, that the
reference solution passes it together with the whole suite, and that the reference solution breaks none of the six
checks. The 40 held-out tasks are 8 bug fixes and 32 features; the conventions are offered 14 times (money), 10
(migration), 12 (layering), 15 (audit), 40 (tests) and 6 (dependency).

**What `none` means.** `none` is no instructions file, not no information. The target repository states, or partly states, five of the
six rules in its own module docstrings (`audit.py`, `routes/__init__.py`, `repositories/__init__.py`, `money.py`,
`http.py` and `tests/conftest.py`; the tests one says how tests get their database, not that every change needs a
test, and the HTTP one says calls go through the helpers, not that `requests` is banned; migration naming is the one
rule it never states), and the stored Claude `none` transcripts read some of them before writing code. The
experiment measures what an added instructions file changes on top of what the code already says. It does not
measure what an agent does in a repository that says nothing, and it did not test whether the in-code statements are
the reason a line did nothing.

**Variants.** `none`; `long` (a page of prose with reasons, `guidance/long.md`); `short` (six one-line rules,
`guidance/short.md`); `short_examples` (the short file plus six worked examples); `short_check` (the short file
plus a pre-edit check in the loop, and a one-sentence note in the system prompt that edits are checked); and
`short_minus_<convention>` (the short file with one line removed). The text is in `guidance/`.

**Metrics.** *Tasks passed*: acceptance test and whole suite green. *Conventions followed*: for each run, the
share of applicable conventions whose check found nothing; a run that delivered no diff counts as having followed
none. *Turns and tokens*: model calls per run; tokens are input, output, cache reads and cache writes summed.
Intervals are percentile intervals from 10,000 resamples of tasks. A difference between two variants resamples the
same tasks for both, so the interval reflects the pairing. When one variant is a superset of the other on every task
the lower bound is exactly zero, and the report calls that "interval includes 0". A convention's rate uses only the
tasks that offer it. A leave-one-out comparison is made between `short` and the variant that removes one line, on
the tasks that offer that convention; the "other five" column compares the remaining conventions on the same tasks.

**One run per cell.** Temperature 0 was requested for both models, and the local model also had a fixed seed. For
Claude it is not known that temperature 0 applied: the adapter retries without the `temperature` field if the API
rejects it, and the records of this release do not say whether that happened (later records carry
`temperature_applied`). If Haiku 5.5 rejected it, the 133 Claude runs used the API's default sampling. Run-to-run
variation from sampling is not measured for either model, and Claude's repeatability was not measured at all. For the
local model, a repeat of the `short` variant is reported below.

## How the checks work, and where they are wrong

The six checks are static rules in `src/agent_ablation/checks.py`, over the difference between the original and the
final tree. They were written, and the tasks and guidance fixed, before any held-out run. `PREREGISTRATION.json` (the
name is historical) is a hash pin of those inputs, not a pre-registered analysis: it holds the SHA-256 of each pinned
file and a date, with no hypotheses, no primary metric and no stopping rule. `aia prereg verify` compares it with what
is in the tree now. It does not cover the grading glue (`runner.py`, `workspace.py`, `models.py`, `guidance.py`,
`stats.py`, `report.py`). The pin file was rewritten twice after the held-out runs, both times with the original date
kept: once to put a `sha256:` prefix on each digest (format only, same digests; not logged in the file), and once for a
comment-only edit to `checks.py` (logged in the file with its reason). The syntax tree of `checks.py` is identical
before and after that edit (`ast.dump` equal).

| convention | what is flagged | where it is wrong |
|---|---|---|
| money | `Decimal`; `float`, a float literal or `/` in a statement that mentions a money word; a parameter, keyword, assigned name or dict key containing a money word (price, amount, total, subtotal, discount, fee, cost, balance, revenue, surcharge, tax) that does not end in `_cents` or a safe suffix (`_bps`, `_percent`, `_rate`, `_count`, ...); SQL REAL/FLOAT/NUMERIC/DECIMAL; a money-named column without `_cents` | It flags local variables too, while the short file says "fields and parameters": every Claude miss without guidance was a naming finding on a local named `total`, `revenue` or `discounted_subtotal`. Across all 570 stored records 67 money findings are names and 13 are arithmetic or type findings, so the money column mostly measures naming; the reports split the two ("Money findings"). It flagged `total_dollars` for a string built for a CSV, which blocked one local run for four edits. It misses money arithmetic that mentions no money word. |
| migration | a new migration whose name is not `NNNN_snake_case.sql` with the next number, or lacks the up and down markers; an edited or deleted existing migration; CREATE/ALTER/DROP written in application code | It cannot tell that a needed migration is missing when the schema change is nowhere (the acceptance test catches that), nor that a migration is wrong. |
| layering | in `orderdesk/routes/` or `main.py`: an import of sqlite3, the db module or a repository; a call to `.execute`, `.commit` and similar; SQL text | Only mechanical access. A handler that does business logic inline passes. |
| audit | a service function that the diff touches, that reaches a write (a call named `insert_`, `update_`, `delete_`, a repository function that runs write SQL, or an INSERT/UPDATE/DELETE), and does not reach `audit.record`, following calls inside the module | An audit row with the wrong action, entity or transaction passes. Services outside `orderdesk/services/` are not examined. |
| tests | at least one new `test_` function under `tests/`, and no added line that opens its own connection or app | `def test_x(conn): assert conn` passes. It cannot tell a test that checks nothing from one that does. |
| dependency | `import requests` or `requests` in a requirements file | Other forbidden libraries are not on the list. Only one of 63 applicable seed-0 held-out runs tripped it. |

Found by trying the shipped checks on about 100 cases written for the purpose, and not fixed in this release (the checks
are pinned). This list is not exhaustive. A rule passes without being followed when: money arithmetic is split across two statements (`r = 0.1` then
`fee_cents = int(x * r)`); a migration's DDL is split across two string constants, sits in `schema.sql` or
`db/migrations/`, or has markers and an empty body; a route aliases `conn.execute` or calls `audit.record` (a database
write) itself; a service writes with `executescript` or keeps its SQL in a variable; any local function named `record`
counts as the audit call; a test uses `from sqlite3 import connect`; `requests` is imported on the same line as another
statement (`try: import requests`, `import os; import requests`, `import json, requests`) or through `importlib`; a new
test is marked skip or sits in a class pytest does not collect, and still counts as the new test (the 65% figure counts
defs); a file that does not parse is skipped by every Python check; money in `scripts/` or `tests/` is exempt, and
camelCase or digit-suffixed names escape the money-name rule; layering is only checked under `routes/` and `main.py`,
so database access in a new module elsewhere passes; and a file over 200,000 bytes or not UTF-8 is not loaded at all, so
no check sees it. A rule fires without being broken when: a route docstring reads like SQL ("Select the orders from the last
week.") or a handler calls `.cursor(page)`; any string containing "create table" appears in a file outside
`migrations/`; a read-only function calls `cache.delete_key(k)` (name prefix); a test comment mentions
`sqlite3.connect`, or a test of `apply_migrations(` is legitimate; a requirements comment says "we avoid requests", or a docstring line reads `import requests`; a
money word appears in an assert message with a float literal; or a name such as `total_cents_after_tax` ends outside
the safe suffixes. In the stored data the only false positives seen are the money ones above, and none of the evasions
listed here occurs in the 570 stored diffs.

**The in-code check is not an independent judge.** `short_check` applies the same rules as the grader: on each
`write_file` or `edit_file` it runs every rule except the tests rule on the file as it would be after the write and
rejects the write, with the reason, if the file has a finding; when the agent calls `finish` it runs all six over the
whole change and rejects the first two attempts. So its adherence number says whether the agent could act on a
rejection within its turn budget, not that enforcement generalises to rules you did not write down. The honest
reading of "prose against enforcement" is the cost and the reach: what the check got that prose did not (tests,
for the weaker model), and what it cost (turns, and task success for the weaker model).

## Development, and what was and was not seen

* The 10 development tasks and the run harness were used while building. About 30 dev runs of gpt-oss 20B (`none`,
  `short`, `short_check`, 16 turns), 7 of Gemma 4 26B (`none`, abandoned: slower and it used every turn) and 4 of Claude
  Haiku 5.5 were made before the held-out runs. **Those runs are not in this repository.** `results/dev/` holds 20
  different dev runs (24 turns, four variants, five tasks), made after the held-out runs as baselines for workshop
  exercise 2. So the statement below that the check variant ran out of turns on 9 of 10 dev tasks at 16 turns cannot be
  checked from the tree. Two smoke runs against an earlier version of the target were also made before the first
  development run, to test the loop, and discarded.
* What those runs changed, after the first dev result: the turn limit went from 16 to 24 (the check variant ran out of
  turns on 9 of 10 dev tasks at 16); a sentence was added to the system prompt saying edit tools take plain text, not
  patch syntax (gpt-oss wrote patch markers into files); and a run that delivers no diff now counts as having followed no
  convention. Stored records were also cleaned after the runs: home directories and loopback addresses replaced, tool-call
  ids renumbered, and 15 occurrences of a model-invented sample name in three transcripts replaced with `Test Customer`.
* Not changed after the first dev result: the target repository, the guidance files and every task file. `checks.py`
  changed once after the held-out runs, for a comment only (an internal tool's annotation was removed from one line).
  `PREREGISTRATION.json` pins them and `aia prereg verify` passes; "How the checks work" gives the account of the pin,
  including its two rewrites.
* The held-out tasks were not run until the pin was made. About 20 local held-out runs in, the Ollama adapter was
  changed so that a malformed tool call from the model ends the turn instead of ending the run. The change took effect
  when the local queue was restarted after 48 runs. One run had stopped that way, h04_customer_phone under `none`; it
  was deleted and re-run with the changed adapter, and no stopped run remains in any results folder. Code outside the
  pin changed during and after the held-out runs: `models.py` as above, then `stats.py` (exact arithmetic and half-up
  rounding for the printed figures, with the same resampling draws), `report.py`, `runner.py`, `workspace.py` (a fix so
  that a relocated interpreter can start the test subprocess, made after every record was written) and `cli.py`.
* The held-out results were then examined: the demo task, the failure analysis, "best written-only variant" and the
  follow-up runs below were all chosen after seeing them, and are labelled where they appear.

## Follow-up runs (not in the plan, chosen after the main results)

**Repeating a variant.** `aia repeat --split heldout --model ollama:gpt-oss:20b --variant short` compares the
`short` runs with a second pass over the same 40 tasks (seed 1). Temperature is 0 and the seed is set, so the two
passes differ in the seed, and the local server did not repeat itself even so: seed 0 passed 21 tasks against 19 for
seed 1, the outcome was the same on 30 of 40 tasks (4 failed then passed, 6 passed then failed), 51 against 53 of 97
conventions were followed, and the diffs were identical on only 5 tasks. A second comparison removes the seed: the
`short` runs at 24 turns against the same runs at 48 turns have the same prompt and the same seed, and of the 35
that finished before the 24-turn limit none has an identical transcript and 8 have an identical diff. A single run flips about a quarter of task outcomes while the pass count
barely moves; the per-convention counts barely moved either (a new test: 0 and 1 of 40; audit: 14 and 15 of 15), and
the direction of check against short repeated at 48 turns. Read every "tasks passed" figure above with that in mind.
The tables use seed 0 only. Claude's repeatability was not measured.

**A larger turn budget.** `short` and `short_check` again with 48 turns (stored in `results/followup_turns48/`).

| variant (48 turns) | tasks passed | conventions followed | money | migration | layering | audit | tests | mean turns |
|---|---|---|---|---|---|---|---|---|
| short | 63% [48, 78] | 52% [45, 57] | 64% [36, 86] | 90% [70, 100] | 100% | 93% [80, 100] | 0% | 14.6 |
| short + check | 38% [23, 53] | 89% [81, 95] | 93% [79, 100] | 100% | 92% [75, 100] | 100% | 78% [65, 90] | 25.3 |

With the room to finish, the check's cost in tasks passed is larger, not smaller (-25 points [-42, -7]), so the drop
is not explained by the turn limit alone. Only 1 of the 40 check runs hit the limit; 18 ended with a prose reply and
no `finish` call ("Time's up. I couldn't resolve the test issue."), 2 with two invalid tool calls in a row, and 19
finished. A run that ends in prose skips the finish-time check, so the tests rule was not applied to it, which is
one reason the check variant followed the tests line only 78% of the time. The money figure for the short file is
79% at 24 turns and 64% at 48, on the same 14 tasks: a spread that shows how far one run moves a figure that small.

## Failure analysis

Read from the stored transcripts (`aia inspect --transcript`). Counts are for the primary (seed 0) runs.

**gpt-oss 20B with the short file: 19 of 40 tasks failed their tests.**

| what went wrong | tasks | detail |
|---|---|---|
| Wired to something that does not exist (7) | h01, h02, h24, h25, h27, h39, h40 | h01 called `money.round_half_up`, which is not there. h25 and h39 wrote a thin route that calls a service function nobody wrote (`refund_summary` exists, but in the refunds module). h24 put the logic in the repository only. h27 wired the route to the wrong service module. h02 registered the route under the refunds router, so the URL came out as `/orders/{id}/refunds/refund-remaining`. h40 rewrote `repositories/customers.py` with a full-file write and dropped `insert_customer`. |
| An edit broke existing code (6) | h03, h04, h07, h17, h33, h34 | Syntax errors (h17, h34), a missing `BaseModel` import (h33), a replaced import line that removed `audit` while code still used it (h07), h03 deleted the existing `pay_order` route while adding the notes routes, and h04 edited the first migration to add the column and also wrote a new migration that adds it, so applying both fails with "duplicate column name". |
| A detail of the request was missed (6) | h14, h21, h22, h23, h30, h32 | h14 averaged with `/` and `round` (2166.0, not 2167: half-even, not half-up). h21 wrote the webhook sender and never called it. h22 and h30 added a settings field and never read it from the environment, so the service answered "not configured". h23 dropped the trailing newline. h32 passed arguments in the wrong order. |

Several of these pass every static check: a route that is thin and calls a service that does not exist follows the
layering rule. The checks measure conventions, not whether the feature exists.

**gpt-oss 20B with the pre-edit check: 27 of 40 failed, in the same ways plus three new ones.**

* **The test the check demands broke the suite.** 7 runs passed the acceptance test but left the whole suite red,
  against 1 run with the short file. Separately, 4 runs overwrote `tests/factories.py` while adding a test, so the
  shared helpers (`make_customer`, `make_order`) no longer imported; in 3 of them even the acceptance test could not
  run, in the fourth (h13) it ran and passed. 6 runs touched `factories.py` or `conftest.py` in all. Being required to write a test led a weaker model to damage the
  shared test helpers.
* **A wrong rejection cost a task.** In h23 the value being built is a dollar string for a CSV, and the check rejected
  `total_dollars` four times because it does not end in `_cents`. The run never got a working `export_orders_csv` into
  place. This is the checker being wrong, not the agent: the money line is about cents, not about every number of dollars.
* **The final message is not evidence.** In h28 the agent first said it had "added priority support to orders with
  migration, service, and retrieval updates" and finished with "Implemented priority handling and added tests"; the diff
  had the migration and no `set_priority`. Its conventions were all followed and the task was not done.
* **Conventions followed is measured on whatever code exists.** A rule cannot be broken by code that was never written, so
  a run that wrote little is credited with the rules its few lines did not break. Under the check 27 of 40 runs failed
  their tests, so part of the 86% sits on absent code. Read it next to tasks passed, never alone.

**Claude Haiku 5.5.** One task failed, h27 with the pre-edit check: `cancel_open_orders` returned the list of order ids
where the request said the list of orders, the agent wrote tests that matched its own reading, and the check had
nothing to object to. The same task passed with no guidance and with the short file. Without guidance, the 6 runs that
broke a convention broke 7 in all: 4 missing tests (h07, h12, h14, h36) and 3 money names on locals (h01
`discounted_subtotal`, h16 `total`, h36 `revenue`). Claude never touched `tests/factories.py` or `conftest.py`, and
the check never rejected one of its edits.

**What this says about the experiment, not the models.** Claude passed all 40 tasks without help, so these tasks cannot
tell a good instructions file from a bad one for it; harder tasks, or a weaker Claude tier, are the next experiment.
The checks are blind to hollow tests and to missing features, and strict about names; both sides of that are visible
above. Decoding on this server is not repeatable even at temperature 0 with a seed, so a task-level pass or fail is a
weighted coin, not a measurement; the intervals over tasks carry that noise to first order, and what it limits is how
much weight one task can bear.

## What this does not do

* **One small repository, one agent loop, two models, forty tasks.** The direction of an effect is the finding, not
  its size, and most intervals above include zero. A different repository, tool set or model could reverse any line
  of the table.
* **Not a comparison of coding-agent products.** The loop is a minimal one written for this experiment: six tools, no
  planning step, no repository map, a turn limit. Real products add context management that may change how much
  written guidance matters.
* **The conventions are the author's.** They were chosen to be mechanical and to be easy to break; real team rules
  are vaguer and cannot all be checked this way. Finding which of yours can is the second exercise of the workshop.
* **Static checks only.** They do not judge whether code is good, whether a test is meaningful, or whether the feature
  works; the acceptance tests cover the last, partly.
* **No second rater.** The failure analysis was read from the transcripts by the agent that ran the experiment; the
  checks and the stored diffs were not independently reviewed before this release read.
* **Single runs, with a temperature that may not have applied to Claude.** Sampling variance is not measured, and whether
  Claude ran at temperature 0 is not recorded for these runs.
* **`none` is not "no information".** It means no instructions file; the target's own docstrings state, or partly state, five of the six
  rules (see "What `none` means").
* **Not run against any hosted product other than the Anthropic Messages API,** and not with the largest models of
  either family.

## How this was written

This code was written with AI coding assistants (Claude Code) on the author's own agent platform, under a
person's direction. The agents ran the evaluation with the commands in this README, and the figures above are
copied from the files those commands wrote. Before release, separate AI review passes read the files (every
authored file in full; generated data by script and by sample), and a person approved the release.

## Licence

Apache-2.0, see `LICENSE` and `NOTICE`.
