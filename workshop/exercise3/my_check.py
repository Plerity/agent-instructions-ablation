"""Exercise 3: turn one written line into a check.

The seventh convention for orderdesk is:

    No print() calls in the application package (orderdesk/). Code that wants to say something uses a module
    logger: `logger = logging.getLogger(__name__)`. Tests and scripts may print.

Write `check(base, final)`. Both arguments are trees: dicts from a file path (relative to the target repository,
for example "orderdesk/services/orders.py") to the file's text. Return a list of strings, one per violation the
agent introduced, and an empty list when the change is clean.

Rules of the exercise:
  * Only blame what the change introduced: a print() that is already in `base` is not a finding.
  * Look at code, not at text: the word print inside a string, a comment or a name such as `pprint` or
    `blueprint` is not a call to print().

Start with the helpers in agent_ablation.checks (`added_line_numbers`, `changed_paths`) or write your own.
Grade yourself with:   aia workshop 3 --file workshop/exercise3/my_check.py
"""

from __future__ import annotations

from agent_ablation.checks import Tree


def check(base: Tree, final: Tree) -> list[str]:
    raise NotImplementedError("write the check")
