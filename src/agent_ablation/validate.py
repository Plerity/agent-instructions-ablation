"""Prove the task set is sound before any model sees it.

For every task: the acceptance test fails on the untouched repository, the reference solution makes it pass
together with the whole suite, and the reference solution breaks none of the six convention checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import checks
from .tasks import Task
from .workspace import ACCEPTANCE_PATH, apply_ops, load_tree, new_workspace, remove_workspace, run_pytest, write_tree


@dataclass
class TaskVerdict:
    task: str
    fails_before: bool = False
    passes_after: bool = False
    suite_green: bool = False
    checks_clean: bool = False
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.fails_before and self.passes_after and self.suite_green and self.checks_clean and not self.problems


def baseline_suite_green(target: Path, timeout: float = 120.0) -> tuple[bool, str]:
    work = new_workspace(target)
    try:
        run = run_pytest(work, timeout=timeout, tail_chars=1500)
        return run.ok, run.output
    finally:
        remove_workspace(work)


def validate_task(task: Task, target: Path, timeout: float = 120.0) -> TaskVerdict:
    verdict = TaskVerdict(task.id)
    base = load_tree(target)
    work = new_workspace(target)
    try:
        write_tree(work, {ACCEPTANCE_PATH: task.tests})
        before = run_pytest(work, [ACCEPTANCE_PATH], timeout=timeout, tail_chars=600)
        verdict.fails_before = not before.ok and not before.timed_out and before.skipped == 0
        if before.ok:
            verdict.problems.append("acceptance test already passes on the untouched repository")
        (work / ACCEPTANCE_PATH).unlink()
        try:
            solved = apply_ops(base, task.solution)
        except (KeyError, ValueError) as exc:
            verdict.problems.append(f"solution does not apply: {exc}")
            return verdict
        for path in set(base) - set(solved):
            (work / path).unlink()
        write_tree(work, {p: t for p, t in solved.items() if base.get(p) != t})
        found = checks.run_checks(base, solved)
        dirty = [f.render() for fs in found.values() for f in fs]
        verdict.checks_clean = not dirty
        verdict.problems.extend(f"reference solution breaks a check: {d}" for d in dirty)
        write_tree(work, {ACCEPTANCE_PATH: task.tests})
        after = run_pytest(work, [ACCEPTANCE_PATH], timeout=timeout, tail_chars=1200)
        verdict.passes_after = after.ok
        if not after.ok:
            verdict.problems.append("acceptance test fails with the reference solution:\n" + after.output)
        suite = run_pytest(work, [f"--ignore={ACCEPTANCE_PATH}"], timeout=timeout, tail_chars=1200)
        verdict.suite_green = suite.ok
        if not suite.ok:
            verdict.problems.append("suite fails with the reference solution:\n" + suite.output)
    finally:
        remove_workspace(work)
    return verdict
