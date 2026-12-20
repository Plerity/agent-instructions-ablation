"""The agent's tools: list, read, write, edit, run tests, finish. Every path is confined to the scratch copy."""

from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from pathlib import Path
from typing import Any

from . import checks
from .checks import Tree
from .workspace import IGNORED_DIRS, IGNORED_SUFFIXES, load_tree, run_pytest, safe_path

MAX_READ_CHARS = 8000
MAX_WRITE_CHARS = 60_000
MAX_LISTED = 150
MAX_FINISH_REJECTIONS = 2

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "list_files",
        "description": "List the files under a directory of the repository, recursively. Defaults to the repository root.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "Directory, relative to the repository root."}}},
    },
    {
        "name": "read_file",
        "description": "Read a text file from the repository.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
    },
    {
        "name": "write_file",
        "description": "Create a file or replace it completely with the given content.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    {
        "name": "edit_file",
        "description": "Replace one exact occurrence of `old` with `new` in an existing file. `old` must match exactly once.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
            "required": ["path", "old", "new"],
        },
    },
    {
        "name": "run_tests",
        "description": "Run the repository's tests with pytest. Optionally pass a test file or directory.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}},
    },
    {
        "name": "finish",
        "description": "Call this when the task is complete, with a one-sentence summary of what you changed.",
        "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
    },
]


@dataclass
class ToolBox:
    """Executes tool calls against a working copy. With `enforce` on, edits go through the pre-edit check."""

    work: Path
    base_tree: Tree
    enforce: bool = False
    test_timeout: float = 60.0
    finished: bool = False
    summary: str = ""
    rejections: int = 0
    finish_rejections: int = 0
    test_runs: int = 0
    log: list[dict[str, Any]] = field(default_factory=list)

    def execute(self, name: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        """Run one tool call. Returns (text shown to the model, is_error)."""
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return f"unknown tool {name!r}; the tools are list_files, read_file, write_file, edit_file, run_tests, finish", True
        accepted = set(inspect.signature(handler).parameters)
        try:
            return handler(**{k: v for k, v in arguments.items() if k in accepted})  # extra arguments are ignored
        except TypeError as exc:
            return f"bad arguments for {name}: {exc}", True
        except ValueError as exc:
            return str(exc), True
        except OSError as exc:
            return f"{type(exc).__name__}: {exc}", True

    def _tool_list_files(self, path: str = ".") -> tuple[str, bool]:
        root = safe_path(self.work, path or ".")
        if not root.is_dir():
            return f"not a directory: {path}", True
        entries: list[str] = []
        for item in sorted(root.rglob("*")):
            if not item.is_file() or set(item.relative_to(self.work).parts) & IGNORED_DIRS or item.name.endswith(IGNORED_SUFFIXES):
                continue
            entries.append(item.relative_to(self.work).as_posix())
        shown = entries[:MAX_LISTED]
        suffix = f"\n[{len(entries) - MAX_LISTED} more not shown]" if len(entries) > MAX_LISTED else ""
        return "\n".join(shown) + suffix if shown else "(no files)", False

    def _tool_read_file(self, path: str) -> tuple[str, bool]:
        target = safe_path(self.work, path)
        if not target.is_file():
            return f"no such file: {path}", True
        text = target.read_text(encoding="utf-8", errors="replace")
        if len(text) > MAX_READ_CHARS:
            return text[:MAX_READ_CHARS] + f"\n[truncated: {len(text) - MAX_READ_CHARS} more characters]", False
        return text, False

    def _current(self) -> Tree:
        return load_tree(self.work)

    def _gate(self, rel: str, new_text: str) -> str | None:
        """Return a rejection message when the pre-edit check refuses this edit, else None."""
        if not self.enforce:
            return None
        findings = checks.check_write(self.base_tree, self._current(), rel, new_text)
        if not findings:
            return None
        self.rejections += 1
        reasons = "\n".join(f"- {f.render()}" for f in findings)
        return f"Rejected by the project's pre-edit check; nothing was written to {rel}. Fix these and write again:\n{reasons}"

    def _tool_write_file(self, path: str, content: str) -> tuple[str, bool]:
        target = safe_path(self.work, path)
        if len(content) > MAX_WRITE_CHARS:
            return "content too large", True
        rel = target.relative_to(self.work.resolve()).as_posix()
        rejection = self._gate(rel, content)
        if rejection:
            return rejection, True
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {rel} ({len(content)} characters)", False

    def _tool_edit_file(self, path: str, old: str, new: str) -> tuple[str, bool]:
        target = safe_path(self.work, path)
        if not target.is_file():
            return f"no such file: {path}", True
        text = target.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            return f"`old` must match exactly once; it matched {count} times", True
        updated = text.replace(old, new)
        rel = target.relative_to(self.work.resolve()).as_posix()
        rejection = self._gate(rel, updated)
        if rejection:
            return rejection, True
        target.write_text(updated, encoding="utf-8")
        return f"edited {rel}", False

    def _tool_run_tests(self, path: str = "") -> tuple[str, bool]:
        args = [str(safe_path(self.work, path).relative_to(self.work.resolve()))] if path else []
        self.test_runs += 1
        run = run_pytest(self.work, args, timeout=self.test_timeout, tail_chars=2500)
        return run.output.strip() or "(no output)", False

    def _tool_finish(self, summary: str = "") -> tuple[str, bool]:
        if self.enforce and self.finish_rejections < MAX_FINISH_REJECTIONS:
            findings = checks.check_finish(self.base_tree, self._current())
            if findings:
                self.finish_rejections += 1
                self.rejections += 1
                reasons = "\n".join(f"- {f.render()}" for f in findings)
                return f"Finish rejected by the project's check. Fix these, then finish again:\n{reasons}", True
        self.finished = True
        self.summary = summary
        return "ok", False
