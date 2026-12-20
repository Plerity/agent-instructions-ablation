"""Command line: aia <command>. Run `aia --help` for the list."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .demo import default_replay_path
from .guidance import ALL_VARIANTS, LOO_VARIANTS, MAIN_VARIANTS
from .models import ModelError, build_model, parse_model_spec
from .report import compact, render, repeat_summary
from .runner import RunSettings, Spend, run_matrix
from .stats import set_decimals
from .tasks import SPLITS, load_tasks
from .validate import baseline_suite_green, validate_task
from .workspace import repo_root


def _variants(text: str) -> list[str]:
    if text == "main":
        return list(MAIN_VARIANTS)
    if text == "loo":
        return list(LOO_VARIANTS)
    if text == "all":
        return list(ALL_VARIANTS)
    chosen = [v.strip() for v in text.split(",") if v.strip()]
    unknown = [v for v in chosen if v not in ALL_VARIANTS]
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown variant(s) {unknown}; choose from {', '.join(ALL_VARIANTS)}, or main, loo, all")
    return chosen


def cmd_doctor(args: argparse.Namespace) -> int:
    root = repo_root()
    print(f"checkout: {root.name}  python {sys.version.split()[0]}")
    missing = [m for m in ("fastapi", "httpx", "requests") if importlib.util.find_spec(m) is None]
    for module in ("fastapi", "httpx", "requests"):
        print(f"  {module}: {'missing' if module in missing else 'ok'}")
    if missing:
        print("install the evaluation extras: pip install -e '.[eval]'  (requests is installed on purpose: the target forbids it, and the")
        print("agent must be able to import it for a violation to be possible)")
        return 1
    green, output = baseline_suite_green(root / "target")
    print("  target suite:", "green" if green else "FAILED")
    if not green:
        print(output)
    return 0 if green else 1


def cmd_list(args: argparse.Namespace) -> int:
    for split in SPLITS:
        tasks = load_tasks(split)
        print(f"{split}: {len(tasks)} tasks")
        for task in tasks:
            print(f"  {task.id:<36} {task.kind:<8} applies: {', '.join(c for c in task.applies if c != 'tests') or '-'}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = repo_root()
    splits = SPLITS if args.split == "all" else (args.split,)
    green, output = baseline_suite_green(root / "target")
    if not green:
        print("the untouched target repository does not pass its own tests:\n" + output)
        return 1
    bad = 0
    for split in splits:
        for task in load_tasks(split):
            if args.task and task.id not in args.task:
                continue
            verdict = validate_task(task, root / "target")
            flag = "ok  " if verdict.ok else "FAIL"
            print(f"{flag} {task.id}")
            if not verdict.ok:
                bad += 1
                for problem in verdict.problems:
                    print("     " + problem.replace("\n", "\n     "))
    print("all tasks valid" if not bad else f"{bad} task(s) invalid")
    return 1 if bad else 0


def cmd_run(args: argparse.Namespace) -> int:
    root = repo_root()
    spec = parse_model_spec(args.model)
    tasks = load_tasks(args.split)
    if args.tasks:
        wanted = set(args.tasks.split(","))
        tasks = [t for t in tasks if t.id in wanted or t.id.split("_")[0] in wanted]
    if args.limit:
        tasks = tasks[: args.limit]
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    try:
        build_model(args.model, api_key=api_key, ollama_url=args.ollama_url)
    except ModelError as exc:
        print(f"cannot start: {exc}", file=sys.stderr)
        return 2
    settings = RunSettings(
        target=root / "target",
        guidance_root=root,
        max_turns=args.max_turns,
        test_timeout=args.test_timeout,
        work_parent=Path(args.work_dir).resolve() if args.work_dir else None,
    )
    if settings.work_parent:
        settings.work_parent.mkdir(parents=True, exist_ok=True)
    spend = Spend(price_in=args.price_in, price_out=args.price_out)
    seeds = tuple(int(s) for s in args.seeds.split(","))
    done, skipped = run_matrix(
        tasks,
        args.variants,
        lambda seed: build_model(args.model, api_key=api_key, ollama_url=args.ollama_url, seed=seed),
        spec.tag,
        settings,
        Path(args.out),
        workers=args.workers,
        seeds=seeds,
        budget_usd=args.budget_usd,
        spend=spend,
        loo_applicable_only=args.loo_applicable_only,
    )
    print(f"ran {done} cells, skipped {skipped} already stored")
    print(
        f"tokens: input {spend.input_tokens:,} output {spend.output_tokens:,} cache read {spend.cache_read_tokens:,} "
        f"cache write {spend.cache_write_tokens:,}"
    )
    if spec.kind == "anthropic":
        print(f"estimated spend at ${args.price_in}/M in and ${args.price_out}/M out: ${spend.usd:.2f}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    set_decimals(args.decimals)
    build = compact if args.compact else render
    text = build(Path(args.results), args.split, parse_model_spec(args.model).tag)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


def cmd_repeat(args: argparse.Namespace) -> int:
    print(repeat_summary(Path(args.results), args.split, parse_model_spec(args.model).tag, args.variant), end="")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    from .demo import default_replay_path, play

    return play(Path(args.data) if args.data else default_replay_path(), delay=0.0 if args.fast else args.delay, replay=args.replay)


def cmd_inspect(args: argparse.Namespace) -> int:
    from .inspect_runs import show

    return show(Path(args.results), args.split, args.model, args.variant, args.task, args.transcript)


def cmd_scrub(args: argparse.Namespace) -> int:
    from .runner import scrub_results

    print(f"rewrote {scrub_results(Path(args.results))} record file(s)")
    return 0


def cmd_prereg(args: argparse.Namespace) -> int:
    from .prereg import verify, write

    root = repo_root()
    return write(root, args.reason or "") if args.action == "write" else verify(root)


def cmd_workshop(args: argparse.Namespace) -> int:
    from .workshop import main as workshop_main

    return workshop_main(args)


def cmd_export_demo(args: argparse.Namespace) -> int:
    from .demo import export

    return export(Path(args.results), parse_model_spec(args.model).tag, args.task, args.split, Path(args.out))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aia", description="Measure which written instructions change what a coding agent does.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="check that the evaluation dependencies are installed and the target's tests pass").set_defaults(func=cmd_doctor)
    sub.add_parser("list", help="list the tasks and the conventions each one tests").set_defaults(func=cmd_list)

    validate = sub.add_parser("validate-tasks", help="prove each task fails before and passes after its reference solution")
    validate.add_argument("--split", choices=(*SPLITS, "all"), default="all")
    validate.add_argument("--task", action="append", help="only this task id (repeatable)")
    validate.set_defaults(func=cmd_validate)

    run = sub.add_parser("run", help="run the agent on tasks under guidance variants and store graded records")
    run.add_argument("--split", choices=SPLITS, required=True)
    run.add_argument("--model", required=True, help="anthropic:<model id> or ollama:<name>")
    run.add_argument("--variants", type=_variants, default=list(MAIN_VARIANTS), help="comma list, or main, loo, all")
    run.add_argument("--tasks", help="comma list of task ids or prefixes such as h07")
    run.add_argument("--limit", type=int, default=0, help="only the first N tasks")
    run.add_argument("--seeds", default="0", help="comma list; seed 0 is the stored default")
    run.add_argument("--workers", type=int, default=1)
    run.add_argument("--max-turns", type=int, default=24)
    run.add_argument("--test-timeout", type=float, default=60.0)
    run.add_argument("--out", default=str(repo_root() / "results"))
    run.add_argument("--work-dir", help="where scratch copies of the target are made (default: the system temp directory)")
    run.add_argument("--ollama-url", default="http://localhost:11434")
    run.add_argument("--loo-applicable-only", action="store_true", help="run a leave-one-out variant only on tasks that offer the convention whose line it removes")
    run.add_argument("--budget-usd", type=float, help="stop starting new runs once the estimate passes this")
    run.add_argument("--price-in", type=float, default=1.0, help="assumed USD per million input tokens, for the estimate only")
    run.add_argument("--price-out", type=float, default=5.0, help="assumed USD per million output tokens, for the estimate only")
    run.set_defaults(func=cmd_run)

    rep = sub.add_parser("report", help="tables with bootstrap intervals from stored records")
    rep.add_argument("--split", choices=SPLITS, required=True)
    rep.add_argument("--model", required=True)
    rep.add_argument("--results", default=str(repo_root() / "results"))
    rep.add_argument("--out")
    rep.add_argument("--compact", action="store_true", help="only the headline grid")
    rep.add_argument("--decimals", type=int, choices=(0, 1), default=0, help="digits after the point in percentages (1 shows the exact half points)")
    rep.set_defaults(func=cmd_report)

    rpt = sub.add_parser("repeat", help="compare a variant run with seed 0 against the same variant run with seed 1")
    rpt.add_argument("--split", choices=SPLITS, required=True)
    rpt.add_argument("--model", required=True)
    rpt.add_argument("--variant", default="short")
    rpt.add_argument("--results", default=str(repo_root() / "results"))
    rpt.set_defaults(func=cmd_repeat)

    demo = sub.add_parser("demo", help="a short walkthrough for a screen recording")
    demo.add_argument("--replay", action="store_true", help="play stored runs (always true today: the demo never calls a model)")
    demo.add_argument("--data", help="replay file (default: the one shipped inside the package)")
    demo.add_argument("--delay", type=float, default=1.5, help="pace: seconds are scaled by this (about 70 seconds in all at the default)")
    demo.add_argument("--fast", action="store_true", help="no delays")
    demo.set_defaults(func=cmd_demo)

    export = sub.add_parser("export-demo", help="build the demo replay file from stored runs")
    export.add_argument("--results", default=str(repo_root() / "results"))
    export.add_argument("--split", choices=SPLITS, required=True)
    export.add_argument("--model", required=True)
    export.add_argument("--task", required=True)
    export.add_argument("--out", default=str(default_replay_path()))
    export.set_defaults(func=cmd_export_demo)

    inspect = sub.add_parser("inspect", help="list stored runs one per line; --transcript prints a run in full")
    inspect.add_argument("--results", default=str(repo_root() / "results"))
    inspect.add_argument("--split", choices=SPLITS, required=True)
    inspect.add_argument("--model", required=True)
    inspect.add_argument("--variant")
    inspect.add_argument("--task", help="task id prefix, such as h07")
    inspect.add_argument("--transcript", action="store_true")
    inspect.set_defaults(func=cmd_inspect)

    scrub = sub.add_parser("scrub-results", help="remove home directories and loopback addresses from stored records (idempotent)")
    scrub.add_argument("--results", default=str(repo_root() / "results"))
    scrub.set_defaults(func=cmd_scrub)

    prereg = sub.add_parser("prereg", help="write or verify the hash pin of the checks, tasks, guidance and target (a record of order, not a plan)")
    prereg.add_argument("action", choices=("write", "verify"))
    prereg.add_argument("--reason", help="required to rewrite an existing pin; kept in the file next to the original date")
    prereg.set_defaults(func=cmd_prereg)

    workshop = sub.add_parser("workshop", help="auto-graded workshop exercises")
    workshop.add_argument("exercise", choices=("1", "2", "3"))
    workshop.add_argument("--show", action="store_true", help="exercise 1: print the six diffs")
    workshop.add_argument("--answers", help="exercise 1: your answers file (JSON)")
    workshop.add_argument("--file", help="exercise 2: your instructions file; exercise 3: your check module")
    workshop.add_argument("--model", help="exercise 2: model to run, anthropic:<id> or ollama:<name>")
    workshop.add_argument("--tasks", default="d01,d03,d05,d07,d09", help="exercise 2: dev tasks to run")
    workshop.add_argument("--ollama-url", default="http://localhost:11434")
    workshop.add_argument("--max-turns", type=int, default=24)
    workshop.add_argument("--work-dir")
    workshop.set_defaults(func=cmd_workshop)
    return parser


NEEDS_CHECKOUT = ("target", "tasks", "guidance")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "demo":
        root = repo_root()
        missing = [name for name in NEEDS_CHECKOUT if not (root / name).is_dir()]
        if missing:
            print(
                f"aia {args.command} needs a checkout of the repository (no {', '.join(missing)} folder next to the installed package). "
                "Clone it and run `pip install -e .` there, or set AIA_ROOT to the checkout. "
                "`aia demo --replay` works from a plain install.",
                file=sys.stderr,
            )
            return 2
    try:
        return int(args.func(args))
    except json.JSONDecodeError as exc:
        print(f"a stored file is not valid JSON ({exc.msg} at line {exc.lineno}); restore it from the repository", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
