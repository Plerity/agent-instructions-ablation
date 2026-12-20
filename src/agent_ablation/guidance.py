"""Guidance variants: what the agent is told, and whether edits are checked in code."""

from __future__ import annotations

from pathlib import Path

from .checks import CONVENTIONS
from .workspace import repo_root

MAIN_VARIANTS = ("none", "long", "short", "short_examples", "short_check")
LOO_VARIANTS = tuple(f"short_minus_{c}" for c in CONVENTIONS)
ALL_VARIANTS = MAIN_VARIANTS + LOO_VARIANTS

# The line of guidance/short.md that carries each convention starts with this label.
LINE_LABELS = {
    "money": "- Money:",
    "migration": "- Migrations:",
    "layering": "- Layers:",
    "audit": "- Audit:",
    "tests": "- Tests:",
    "dependency": "- Dependencies:",
}


def _read(name: str, root: Path | None) -> str:
    return ((root or repo_root()) / "guidance" / name).read_text(encoding="utf-8")


def short_without(convention: str, root: Path | None = None) -> str:
    """The short instructions file with the one line for `convention` removed."""
    label = LINE_LABELS[convention]
    lines = _read("short.md", root).splitlines()
    kept = [line for line in lines if not line.startswith(label)]
    if len(kept) != len(lines) - 1:
        raise ValueError(f"expected exactly one line starting with {label!r} in guidance/short.md")
    return "\n".join(kept) + "\n"


def guidance_text(variant: str, root: Path | None = None) -> str:
    if variant == "none":
        return ""
    if variant == "long":
        return _read("long.md", root)
    if variant in ("short", "short_check"):
        return _read("short.md", root)
    if variant == "short_examples":
        return _read("short.md", root) + "\n" + _read("examples.md", root)
    if variant.startswith("short_minus_"):
        return short_without(variant.removeprefix("short_minus_"), root)
    raise ValueError(f"unknown variant {variant!r}; choose from {', '.join(ALL_VARIANTS)}")


def is_enforced(variant: str) -> bool:
    return variant == "short_check"


def removed_convention(variant: str) -> str | None:
    return variant.removeprefix("short_minus_") if variant.startswith("short_minus_") else None
