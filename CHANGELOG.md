# Changelog

## 0.1.1

README only: new opening lines at the top say what the repository is for, who would use it and its headline result, using only figures the README already gives. The code, the data, the results and the version string inside the package are unchanged.

## 0.1.0

First release.

* A synthetic target repository (`target/`, a small order service with tests, migrations, a deploy script and six
  conventions an outsider would break) and 50 tasks over it: 10 for development, 40 held out. Each task has a hidden
  acceptance test, a list of the conventions it gives the agent a chance to break, and a reference solution that is
  checked to pass the tests and break none of the checks.
* Six static convention checks over the diff (money in integer cents, migration naming and numbering, no database
  access in routes, audit call on writes, a new test using the shared fixtures, no `requests`), with unit tests for
  what each one flags and what it leaves alone.
* A minimal agent loop (list, read, write, edit, run tests, finish; a turn limit) with adapters for the Anthropic
  Messages API and an Ollama server, both over the standard library, and a scripted model for tests.
* Guidance variants: none, a long file, a short file, the short file with worked examples, the short file with a
  pre-edit check, and six leave-one-out variants of the short file.
* Bootstrap intervals over tasks (paired where two variants are compared), a grid, difference tables and a
  leave-one-out table, written by `aia report`.
* `PREREGISTRATION.json` and `aia prereg`, a hash pin (SHA-256) of the checks, the loop and tools, the tasks, the
  guidance and the target, made before the held-out runs. It is a record of order, not a pre-registered analysis plan.
* `aia demo --replay` works after a plain install (the replay file is package data); the other commands say they need a
  checkout. Intervals and printed percentages are computed in exact arithmetic and rounded half up (`aia report
  --decimals 1` prints one decimal); the reports split money findings into naming and
  arithmetic and state how many tasks each row ran; run records carry `temperature_applied`.
* `aia demo --replay`, a deterministic walkthrough built from stored runs.
* A 60-minute workshop with three auto-graded exercises, facilitator notes and a one-page handout.
