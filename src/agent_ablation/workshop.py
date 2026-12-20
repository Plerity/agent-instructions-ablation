"""Auto-graded workshop exercises. All three reuse the evaluation harness; none needs a model except exercise 2.

1  read six diffs and say which conventions each breaks; the project's checker is the answer key
2  write an instructions file for the target repository and see its score next to the stored baselines
3  turn a seventh written rule into a check and run it against fixtures
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

from . import checks
from .checks import CONVENTIONS
from .models import ModelError, build_model, parse_model_spec
from .report import load_records, task_pair
from .runner import RunSettings, run_task
from .stats import exact_rate, plain_percent
from .tasks import load_tasks
from .workspace import apply_ops, load_tree, repo_root, unified_diff


def _load_py(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------------------------------- exercise 1


def _cases1(root: Path) -> list[dict[str, Any]]:
    return _load_py(root / "workshop" / "exercise1" / "cases.py", "aia_exercise1_cases").CASES


def truth_for_case(base: checks.Tree, case: dict[str, Any]) -> dict[str, list[str]]:
    final = apply_ops(base, case["ops"])
    found = checks.run_checks(base, final)
    return {name: [f.render() for f in findings] for name, findings in found.items() if findings}


def exercise1(args: argparse.Namespace) -> int:
    root = repo_root()
    base = load_tree(root / "target")
    cases = _cases1(root)
    if args.show or not args.answers:
        for case in cases:
            print("=" * 90)
            print(f"{case['id']}: the request was: {case['request']}")
            print("-" * 90)
            print(unified_diff(base, apply_ops(base, case["ops"])))
        print("Write your answers as JSON: {\"case1\": [\"money\"], \"case2\": [], ...}; use [] for a clean change.")
        print(f"Conventions: {', '.join(CONVENTIONS)}.  Then: aia workshop 1 --answers my_answers.json")
        return 0
    answers = json.loads(Path(args.answers).read_text(encoding="utf-8"))
    right = 0
    for case in cases:
        truth = truth_for_case(base, case)
        given = sorted(set(answers.get(case["id"], [])))
        correct = given == sorted(truth)
        right += correct
        print(f"{case['id']}: {'right' if correct else 'WRONG'}   you said {given or 'clean'}   the checker found {sorted(truth) or 'nothing'}")
        if not correct:
            for name, lines in truth.items():
                for line in lines:
                    print(f"      {line}")
    print(f"\n{right} of {len(cases)} right")
    return 0 if right == len(cases) else 1


# ------------------------------------------------------------------------------------------- exercise 2


def baseline_rates(results: Path, model_tag: str, task_ids: list[str]) -> dict[str, tuple[Fraction, Fraction]]:
    """{variant: (tasks passed, conventions followed)} over the chosen dev tasks, from stored records."""
    data = load_records(results, "dev", model_tag)
    out: dict[str, tuple[Fraction, Fraction]] = {}
    for variant in ("none", "long", "short", "short_examples", "short_check"):
        if variant not in data:
            continue
        chosen = [data[variant][t] for t in task_ids if t in data[variant]]
        if not chosen:
            continue
        success = exact_rate([task_pair(records, "success") for records in chosen])
        adherence = exact_rate([p for p in (task_pair(records, "adherence") for records in chosen) if p[1] > 0])
        if success is not None and adherence is not None:
            out[variant] = (success, adherence)
    return out


def _pct(value: Fraction | None) -> str:
    """A rate as a whole percentage, rounded half up from the exact count ratio ('n/a' when nothing was offered)."""
    return "n/a" if value is None else f"{plain_percent(value)}%"


def exercise2(args: argparse.Namespace) -> int:
    if not args.file or not args.model:
        print("usage: aia workshop 2 --file my_instructions.md --model ollama:<name> | anthropic:<id> [--tasks d01,d03,...]", file=sys.stderr)
        return 2
    root = repo_root()
    text = re.sub(r"<!--.*?-->", "", Path(args.file).read_text(encoding="utf-8"), flags=re.DOTALL)  # the template's own notes
    wanted = args.tasks.split(",")
    tasks = [t for t in load_tasks("dev") if any(t.id == w or t.id.startswith(w + "_") for w in wanted)]
    try:
        model = build_model(args.model, api_key=os.environ.get("ANTHROPIC_API_KEY", ""), ollama_url=args.ollama_url)
    except ModelError as exc:
        print(f"cannot start: {exc}", file=sys.stderr)
        return 2
    settings = RunSettings(target=root / "target", guidance_root=root, max_turns=args.max_turns, work_parent=Path(args.work_dir) if args.work_dir else None)
    base = load_tree(root / "target")
    print(f"your file: {len(text.split())} words; {len(tasks)} dev tasks; model {model.name}\n")
    rows = []
    for task in tasks:
        record = run_task(task, "custom", model, settings, base, guidance_override=text)
        broken = [n for n, c in record["conventions"].items() if c["applies"] and not c["passed"]]
        rows.append((task.id, record["tests"]["success"], broken, record["turns"]))
        print(f"{task.id:<32} tests {'PASS' if record['tests']['success'] else 'FAIL'}   broken: {', '.join(broken) or '-'}   turns {record['turns']}")
    mine_success = Fraction(sum(1 for r in rows if r[1]), len(rows)) if rows else None
    applicable = sum(len([c for c in CONVENTIONS if c in t.applies]) for t in tasks)
    broken_total = sum(len(r[2]) for r in rows)
    mine_adherence = Fraction(applicable - broken_total, applicable) if applicable else None
    print(f"\nyours:            tasks passed {_pct(mine_success)}   conventions followed {_pct(mine_adherence)}")
    tag = parse_model_spec(args.model).tag
    baselines = baseline_rates(root / "results", tag, [t.id for t in tasks])
    if not baselines:
        print(f"(no stored baselines for {tag} on these tasks; run `aia run --split dev --model {args.model} --variants main` to produce them)")
    for variant, (success, adherence) in baselines.items():
        note = "   (the check applies the same rules as the grader)" if variant == "short_check" else ""
        print(f"{variant + ':':<17} tasks passed {_pct(success)}   conventions followed {_pct(adherence)}{note}")
    step = 100 / len(tasks) if tasks else 100
    print(f"\nWith {len(tasks)} tasks one task moves a score by {step:.0f} points, and a rerun of the same file flips about a quarter of "
          "outcomes: read gaps under two tasks as noise (see the README for intervals).")
    return 0


# ------------------------------------------------------------------------------------------- exercise 3


def exercise3(args: argparse.Namespace) -> int:
    if not args.file:
        print("usage: aia workshop 3 --file workshop/exercise3/my_check.py", file=sys.stderr)
        return 2
    root = repo_root()
    base = load_tree(root / "target")
    cases = _load_py(root / "workshop" / "exercise3" / "cases.py", "aia_exercise3_cases").CASES
    module = _load_py(Path(args.file), "aia_exercise3_mine")
    scenarios: list[tuple[str, checks.Tree, int]] = []
    for name, path, addition, expected in cases:
        final = dict(base)
        final[path] = final.get(path, "") + addition
        scenarios.append((name, final, expected))
    existing = dict(base)
    existing["orderdesk/db.py"] = existing["orderdesk/db.py"] + "\n# a comment added elsewhere in the file\n"
    scenarios.append(("an_existing_print_is_not_the_agents_fault", existing, 0))
    scenarios.append(("unchanged_repository", dict(base), 0))
    passed = 0
    for name, final, expected in scenarios:
        try:
            found = module.check(base, final)
            count = len(found)
            detail = "" if count == expected else f"expected {expected} finding(s), got {count}"
        except NotImplementedError:
            print("check() is not written yet")
            return 1
        except Exception as exc:  # a participant's code: report any failure, keep grading
            count, detail = -1, f"raised {type(exc).__name__}: {exc}"
        ok = count == expected
        passed += ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"   ({detail})" if detail else ""))
    print(f"\n{passed} of {len(scenarios)} cases pass")
    return 0 if passed == len(scenarios) else 1


def main(args: argparse.Namespace) -> int:
    return {"1": exercise1, "2": exercise2, "3": exercise3}[args.exercise](args)
