"""A reference answer for exercise 3 (keep it out of participants' sight until the debrief)."""

from __future__ import annotations

import ast

from agent_ablation.checks import Tree, added_line_numbers, changed_paths


def check(base: Tree, final: Tree) -> list[str]:
    findings: list[str] = []
    for path in changed_paths(base, final):
        after = final.get(path)
        if after is None or not path.startswith("orderdesk/") or not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(after)
        except SyntaxError:
            continue
        added = added_line_numbers(base.get(path), after)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print" and node.lineno in added:
                findings.append(f"{path}:{node.lineno}: print() in application code; use a module logger")
    return findings
