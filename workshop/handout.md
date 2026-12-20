# What to write down, what to enforce

One page for people who write instructions files for coding agents. Every number is from a held-out run of 40 tasks on
one small repository, one run per task and variant (plus one repeat and one follow-up, both marked below); brackets are
95% bootstrap intervals over tasks. More than 100 intervals were printed with no correction for multiple comparisons, so
read any interval that excludes zero as a lead, not a confirmed effect. Source and caveats: the repository README.

## What was measured

The same tasks, the same agent loop, a different amount of written guidance each time, and six conventions checked on
the diff by code. Two models: Claude Haiku 5.5 and gpt-oss 20B (local). "No guidance" means no instructions file; the
repository's own docstrings still state most of the rules.

| Result | Evidence |
|---|---|
| **Green tests hid a missing test, and little else.** | gpt-oss with the short file: 21 of 40 runs passed their tests and shipped no test; 2 of those 21 also broke another rule. Claude with no guidance: 6 of 40 runs broke a rule with green tests: 4 shipped no test, 3 had a money-naming miss, 1 had both. |
| **A written line is not a followed rule until you have seen it followed.** | gpt-oss added a new test in 0 of 40 runs with no guidance, 0 of 40 with a long file, 0 of 40 with the six-line file (so the written tests line did not move it). |
| **Two lines moved a rate.** | gpt-oss, migrations: 30% followed with no guidance, 80% with the short file (+50 points [+20, +80]). Claude, tests: 90% to 100% (+10 [+3, +20]). |
| **For the rest, the lines were not separated from zero at this size.** | Money, layering, audit and dependency, none against short: followed about as often with and without the line (Claude's money line +21 points [0, +43]). In leave-one-out (gpt-oss only), removing a line was not separated from zero for any of the six; the audit line cost -13 points [-33, 0] and the dependency line -17 [-50, 0] when removed. A possible reason is that the code already states some rules; this was not tested. |
| **A check in the loop got what prose did not, and cost something (for this model, on this repository).** | gpt-oss with the pre-edit check: new tests in 65% of runs [50, 80], conventions followed 86% against 53%, but tasks passed fell from 53% to 33% (-20 points [-40, 0] at 24 turns, so not separated; -25 [-42, -7] in a 48-turn follow-up chosen after the results) and 22 of 40 runs hit the turn limit. One name the check wrongly rejected cost a task. The check applies the same rules as the grader, so the 86% and the 65% measure compliance with those rules. |
| **One run proves little.** | Repeating the short file with another seed flipped pass or fail on 10 of 40 tasks. |

## Things to test on your own tasks

These are candidates, not findings. The results above say what happened here; they do not show what works elsewhere.

* **Candidate: write down what the agent is not shown in the code,** for example what "done" means (a new test) and how
  a rule that is not visible in neighbouring files is spelled (migration numbering). The two lines that moved a rate here
  were of this kind, though the written tests line did not move gpt-oss. One line each, one convention per line.
* **Candidate: enforce what code can check in seconds,** such as file names and numbers, a required call, a forbidden
  import, a new test function. Give the rejection a reason the agent can act on, and write the check against fixtures that
  include the cases that fool a text search. Measure what it costs in turns and tasks passed before you rely on it.
* **Candidate: before you delete a line, run with and without it** (leave-one-out) on your own tasks. A line you cannot
  show to matter is not proven useless: here no single line was separated from zero.

## Before you trust a rule

1. Could a reviewer verify it in under a minute? Could a script?
2. Have you seen an agent follow it, and break it without it, on tasks the tests cannot catch?
3. Does the check blame the agent only for what the change introduced?
4. What does enforcing it cost in turns, and can the agent satisfy it?

## What this does not tell you

Nothing here ranks models or products, and nothing here is an effect size for one written line: between written variants,
ten to fifteen tasks per convention did not separate differences under about 50 points in this run (the one smaller
separated per-convention difference is the check's effect on money in the follow-up). Most intervals above include zero.
The conventions were chosen by the author. Your repository, your rules and your tasks are the experiment.

## Run it

`aia demo --replay` (65 seconds), then `aia workshop 1`, `2` and `3`. Build your own copy: replace `target/`,
write ten tasks with hidden tests, and run `none`, `short` and `short_check`.
