"""A hash pin of the inputs that decide a score: the checks, the tasks, the guidance and the target repository.

`aia prereg write` records a SHA-256 for each pinned file in PREREGISTRATION.json. `aia prereg verify` recomputes
them and lists every difference, so a reader can see whether anything that decides a score changed after the pin.
The file holds hashes, a date and any rewrites; it holds no hypotheses, no primary metric and no analysis plan. It
is a record of order, not a proof of it (anyone can re-run `write`), so a rewrite must give a reason, which is kept
in the file next to the original date.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import time

from .workspace import IGNORED_DIRS

PIN_FILE = "PREREGISTRATION.json"
PINNED = (
    "src/agent_ablation/checks.py",
    "src/agent_ablation/loop.py",
    "src/agent_ablation/tools.py",
    "tasks/_helpers.py",
    "tasks/dev/*.py",
    "tasks/heldout/*.py",
    "guidance/*.md",
)


PREFIX = "sha256:"  # keeps each digest from looking like a bare hex secret to scanners


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sha(path: Path) -> str:
    return PREFIX + hashlib.sha256(path.read_bytes()).hexdigest()


def target_digest(root: Path) -> str:
    """One SHA-256 over every file of the target repository (paths and contents, sorted)."""
    digest = hashlib.sha256()
    base = root / "target"
    for path in sorted(p for p in base.rglob("*") if p.is_file() and not (set(p.relative_to(base).parts) & IGNORED_DIRS) and p.suffix != ".pyc"):
        digest.update(path.relative_to(base).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return PREFIX + digest.hexdigest()


def file_hashes(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for pattern in PINNED:
        for path in sorted(root.glob(pattern)):
            files[path.relative_to(root).as_posix()] = _sha(path)
    return files


def write(root: Path, reason: str = "") -> int:
    """Write the pin. If a pin already exists, `reason` is required: the original date is kept and the rewrite is logged."""
    path = root / PIN_FILE
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    if previous is not None and not reason:
        print(f"{PIN_FILE} already exists; to rewrite it give a reason with --reason", file=sys.stderr)
        return 2
    files = file_hashes(root)
    pinned: dict[str, object] = {"files": files, "target_sha256": target_digest(root), "pinned_at": _now()}
    if previous is not None:
        pinned["pinned_at"] = previous["pinned_at"]
        pinned["rewrites"] = [*previous.get("rewrites", []), {"at": _now(), "reason": reason}]
    path.write_text(json.dumps(pinned, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"pinned {len(files)} files and the target tree in {PIN_FILE}")
    return 0


def differences(root: Path) -> list[str]:
    path = root / PIN_FILE
    if not path.exists():
        return [f"{PIN_FILE} does not exist"]
    recorded = json.loads(path.read_text(encoding="utf-8"))
    out: list[str] = []
    old_files: dict[str, str] = recorded["files"]
    new_files = file_hashes(root)
    for name in sorted(set(old_files) | set(new_files)):
        if name not in new_files:
            out.append(f"removed since the pin: {name}")
        elif name not in old_files:
            out.append(f"added since the pin: {name}")
        elif old_files[name] != new_files[name]:
            out.append(f"changed since the pin: {name}")
    if recorded["target_sha256"] != target_digest(root):
        out.append("changed since the pin: the target repository")
    return out


def verify(root: Path) -> int:
    problems = differences(root)
    recorded = json.loads((root / PIN_FILE).read_text(encoding="utf-8")) if (root / PIN_FILE).exists() else {}
    if not problems:
        print(f"everything matches the pin made at {recorded.get('pinned_at', '?')}")
        for rewrite in recorded.get("rewrites", []):
            print(f"  rewritten at {rewrite['at']}: {rewrite['reason']}")
        return 0
    print("the pin and the files disagree:")
    for line in problems:
        print("  " + line)
    return 1
