# Exercise 1: read the diffs (10 minutes, no model)

Six changes an agent handed back, each for a different request. Which of the six conventions does each one break?

```
aia workshop 1 --show                       # prints the six requests and their diffs
cp workshop/exercise1/answers_template.json my_answers.json
# put the names of the broken conventions in each list; leave [] for a change you think is clean
aia workshop 1 --answers my_answers.json    # grades you against the project's own checker
```

The conventions: `money`, `migration`, `layering`, `audit`, `tests`, `dependency`. The one-line version of each is
in `guidance/short.md`.

The answer key is not written down anywhere: the grader applies each change to the target repository and runs the
checker, so the key is whatever the checker finds. When you disagree with it, say why; the disagreements are the
debrief (a test that asserts nothing, a discount that is never stored, a name the checker is stricter about than
the one-line rule).
