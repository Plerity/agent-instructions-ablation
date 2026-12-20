# Exercise 3: turn a line into a check (12 minutes, no model)

The seventh convention: no `print()` calls in the application package (`orderdesk/`); use a module logger. Tests and
scripts may print.

1. Open `my_check.py`; the task and the rules are in its docstring.
2. Write `check(base, final)` and run `aia workshop 3 --file workshop/exercise3/my_check.py`.
3. The grader runs it on eleven changes: three it must flag (one of them has two prints, so it expects two findings),
   and eight it must leave alone: a logger, a `print` in a string, a `print` in a comment, names that only contain the
   word, a test, a script, a `print` that was already in the file before the change, and an unchanged repository.

A first attempt that searches the text for `print(` is the obvious one. The fixtures are written to show what that costs. Compare your
answer with `workshop/facilitator/exercise3_solution.py` only after the grader is green.
