# Workshop: what to write down, what to enforce

A 60-minute hands-on session for a team that is rolling out coding agents and has started writing an instructions
file. The exercises use the same checker, the same target repository and the same agent loop as the experiment, so
what people practise is the thing that was measured.

| | |
|---|---|
| Audience | engineers and tech leads, 6 to 30 people, working in pairs |
| Needs | Python 3.10+, `pip install -e ".[eval]"`, a checkout of this repository; exercise 2 also needs a model (a local Ollama server, or an `ANTHROPIC_API_KEY`) |
| Files | `exercise1/`, `exercise2/`, `exercise3/` for participants; `facilitator/` for the person running it; `handout.md` for everyone |
| Time | 5 + 10 + 25 + 12 + 8 minutes (opening, exercises 1 to 3, debrief), see `facilitator/notes.md` |

## The three exercises

| # | What people do | How it is graded | Needs a model |
|---|---|---|---|
| 1 | Read six changes an agent made and say which of the six conventions each one breaks. | `aia workshop 1 --answers my_answers.json`: the answer key is the project's own checker run on the six changes. | no |
| 2 | Write an instructions file for the target repository, then run it against five development tasks and see the score next to the stored baselines (no guidance, long file, short file, short file plus pre-edit check). | `aia workshop 2 --file my_instructions.md --model <model>` runs the real agent loop and the real checks. | yes |
| 3 | Turn a seventh written rule ("no print() in application code") into a check. | `aia workshop 3 --file my_check.py` runs it on eleven fixtures, including three that catch a text search and one that catches blaming the agent for existing code. | no |

Run `aia workshop 1 --show` to print the six changes. Everything else is in the file headers.

## What the session is for

People leave with three things (see `handout.md` for the numbers and what they cannot tell you): two examples of a
written line that moved a rate and several that were not separated from zero at this size, one example of a rule that
only an in-code check got followed (a new test, for one model; the check applies the same rules as the grader), and a
way to find out for their own rules, with their own tasks, instead of guessing. It does not teach prompt wording: the
experiment varies how much is written and whether it is enforced, not phrasing, and it does not show which lines to
delete.

## Adapting it

* No model available: skip exercise 2's live run and use `aia demo --replay` plus the stored records under
  `results/` (`aia inspect --transcript` shows any run in full). People can still write the file and predict which
  conventions it will fix.
* Your own repository: replace `target/`, `guidance/` and the checks in `src/agent_ablation/checks.py`, write a few
  tasks in `tasks/dev/` with hidden tests, and run `aia validate-tasks` until it is green. The rest of the harness
  does not know about orderdesk.
