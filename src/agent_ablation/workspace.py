"""A scratch copy of the target repository: copy it, read it as a tree, edit it, run its tests, diff it."""

from __future__ import annotations

import difflib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Any

from .checks import Tree

IGNORED_DIRS = {"__pycache__", ".pytest_cache", ".git", ".venv", "node_modules", ".hypothesis"}
IGNORED_SUFFIXES = (".pyc", ".db", ".sqlite", ".sqlite3")
MAX_TREE_FILE_BYTES = 200_000
ACCEPTANCE_PATH = "tests/task_acceptance_test.py"
HOME_PATTERN = re.compile(r"/(?:home|Users)/[^/\s\"']+")
LOOPBACK_PATTERN = re.compile(r"\b127\.0\.0\.1\b")


def package_root() -> Path:
    """Directory that holds the `agent_ablation` package (put on PYTHONPATH for the test subprocess)."""
    return Path(__file__).resolve().parent.parent


def repo_root() -> Path:
    """The checkout: `AIA_ROOT` if set, else the folder above `src/`."""
    env = os.environ.get("AIA_ROOT")
    return Path(env).resolve() if env else Path(__file__).resolve().parents[2]


def load_tree(root: Path) -> Tree:
    """Read every text file under `root` into a {relative path: text} mapping."""
    tree: Tree = {}
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS)
        for name in sorted(files):
            if name.endswith(IGNORED_SUFFIXES):
                continue
            path = Path(current) / name
            if path.stat().st_size > MAX_TREE_FILE_BYTES:
                continue
            try:
                tree[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
    return tree


def write_tree(root: Path, tree: Tree) -> None:
    for rel, text in tree.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def new_workspace(target: Path, parent: Path | None = None) -> Path:
    """Copy the target repository into a fresh directory and return it."""
    base = Path(tempfile.mkdtemp(prefix="aia_", dir=str(parent) if parent else None))
    work = base / "repo"
    shutil.copytree(target, work, ignore=shutil.ignore_patterns(*IGNORED_DIRS, "*.pyc", "*.db"))
    return work


def remove_workspace(work: Path) -> None:
    shutil.rmtree(work.parent, ignore_errors=True)


def safe_path(root: Path, rel: str) -> Path:
    """Resolve `rel` inside `root`; raise ValueError if it escapes or is not a plain relative path."""
    if not rel or rel.startswith(("/", "~")) or "\x00" in rel:
        raise ValueError(f"path must be relative to the repository: {rel!r}")
    resolved = (root / rel).resolve()
    if root.resolve() not in resolved.parents and resolved != root.resolve():
        raise ValueError(f"path leaves the repository: {rel!r}")
    return resolved


def apply_ops(tree: Tree, ops: list[dict[str, Any]]) -> Tree:
    """Apply reference-solution operations to a tree and return the new tree.

    Operations: {"op": "write", "path", "content"}, {"op": "replace", "path", "old", "new"},
    {"op": "delete", "path"}. A replace must match exactly once.
    """
    out = dict(tree)
    for op in ops:
        kind, path = op["op"], op["path"]
        if kind == "write":
            out[path] = op["content"]
        elif kind == "replace":
            text = out[path]
            if text.count(op["old"]) != 1:
                raise ValueError(f"replace in {path}: expected exactly one match, found {text.count(op['old'])}")
            out[path] = text.replace(op["old"], op["new"])
        elif kind == "delete":
            out.pop(path)
        else:
            raise ValueError(f"unknown operation {kind!r}")
    return out


def unified_diff(base: Tree, final: Tree) -> str:
    chunks: list[str] = []
    for path in sorted(set(base) | set(final)):
        before, after = base.get(path), final.get(path)
        if before == after:
            continue
        chunks.extend(
            difflib.unified_diff(
                (before or "").splitlines(keepends=True),
                (after or "").splitlines(keepends=True),
                fromfile=f"a/{path}" if before is not None else "/dev/null",
                tofile=f"b/{path}" if after is not None else "/dev/null",
            )
        )
    return "".join(chunks)


def scrub(text: str, *extra_roots: Path | str) -> str:
    """Remove absolute paths from text that will be stored: the workspace root and any home directory."""
    for root in extra_roots:
        text = text.replace(str(root), "<repo>")
    return LOOPBACK_PATTERN.sub("localhost", HOME_PATTERN.sub("<home>", text))


@dataclass
class TestRun:
    __test__ = False  # not a pytest class

    returncode: int
    output: str
    timed_out: bool
    passed: int
    failed: int
    errors: int
    skipped: int = 0

    @property
    def ok(self) -> bool:
        """Green: exit status 0, no timeout, at least one test ran and none was skipped."""
        return self.returncode == 0 and not self.timed_out and self.passed > 0 and self.skipped == 0


SUMMARY_PART = re.compile(r"(\d+) (passed|failed|error|errors|skipped)")


def run_pytest(work: Path, args: list[str] | None = None, timeout: float = 60.0, tail_chars: int = 3000) -> TestRun:
    """Run the copy's tests in a subprocess: scrubbed environment, no non-loopback network, a timeout."""
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(work.parent),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONPATH": str(package_root()),
        "LC_ALL": "C.UTF-8",
    }
    if os.environ.get("LD_LIBRARY_PATH"):  # a relocated interpreter (for example a CI toolcache build) needs it to start
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    command = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-p", "agent_ablation.netguard"]
    command += args or []
    try:
        proc = subprocess.run(command, cwd=work, env=env, capture_output=True, text=True, timeout=timeout)
        output, code, timed_out = proc.stdout + proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout or b""
        output = (partial.decode("utf-8", "replace") if isinstance(partial, bytes) else partial) + "\n[test run timed out]"
        code, timed_out = 124, True
    counts = {"passed": 0, "failed": 0, "error": 0, "skipped": 0}
    last = output.strip().splitlines()[-1] if output.strip() else ""
    for number, word in SUMMARY_PART.findall(last):
        counts["error" if word == "errors" else word] += int(number)
    output = scrub(output, work)
    if len(output) > tail_chars:
        output = "[...]\n" + output[-tail_chars:]
    return TestRun(code, output, timed_out, counts["passed"], counts["failed"], counts["error"], counts["skipped"])
