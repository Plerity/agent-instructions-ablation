"""Task files. Each task is a Python module in tasks/<split>/ with four names:

REQUEST   the sentence a teammate would send the agent
APPLIES   the conventions this task gives the agent a chance to break (always includes "tests")
TESTS     the text of the acceptance test, copied into the working copy only after the agent has finished
SOLUTION  a reference solution as a list of operations (see workspace.apply_ops), used to prove the task
          is solvable and that a fully compliant change passes every check
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from pathlib import Path
import sys
from typing import Any

from .checks import CONVENTIONS
from .workspace import repo_root

SPLITS = ("dev", "heldout")


@dataclass(frozen=True)
class Task:
    id: str
    split: str
    request: str
    applies: tuple[str, ...]
    tests: str
    solution: list[dict[str, Any]]
    kind: str = "feature"


def _load_module(path: Path) -> Any:
    """Import a task file. Task files import `_helpers` from the tasks folder, so that folder is put on sys.path."""
    folder = str(path.parent.parent)
    added = folder not in sys.path
    if added:
        sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location(f"aia_task_{path.stem}", path)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if added:
            sys.path.remove(folder)


def load_tasks(split: str, root: Path | None = None) -> list[Task]:
    folder = (root or repo_root()) / "tasks" / split
    tasks: list[Task] = []
    for path in sorted(folder.glob("*.py")):
        if path.name.startswith("_"):
            continue
        module = _load_module(path)
        applies = tuple(module.APPLIES)
        unknown = set(applies) - set(CONVENTIONS)
        if unknown or "tests" not in applies:
            raise ValueError(f"{path.name}: APPLIES must name known conventions and include 'tests' (got {applies})")
        tasks.append(
            Task(
                id=path.stem,
                split=split,
                request=module.REQUEST.strip(),
                applies=applies,
                tests=module.TESTS,
                solution=module.SOLUTION,
                kind=getattr(module, "KIND", "feature"),
            )
        )
    return tasks


def load_all(root: Path | None = None) -> dict[str, Task]:
    return {t.id: t for split in SPLITS for t in load_tasks(split, root)}
