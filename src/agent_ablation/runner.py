"""Run one task under one variant with one model, grade it, and store the record."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
import threading
import time
from typing import Any, Callable

from . import checks
from .guidance import ALL_VARIANTS, guidance_text, is_enforced, removed_convention
from .loop import build_system, run_agent
from .models import Model
from .tasks import Task
from .tools import ToolBox
from .workspace import ACCEPTANCE_PATH, load_tree, new_workspace, remove_workspace, run_pytest, scrub, unified_diff, write_tree


@dataclass
class RunSettings:
    target: Path
    guidance_root: Path
    max_turns: int = 24
    test_timeout: float = 60.0
    work_parent: Path | None = None


def grade(task: Task, base_tree: checks.Tree, work: Path, test_timeout: float) -> dict[str, Any]:
    """Score a finished working copy: convention checks on the diff first, then the task's own tests."""
    final = load_tree(work)
    found = checks.run_checks(base_tree, final)
    per_convention = {
        name: {"applies": name in task.applies, "passed": not found[name], "findings": [f.render() for f in found[name]]}
        for name in checks.CONVENTIONS
    }
    delivered = bool(checks.changed_paths(base_tree, final))
    if not delivered:
        # An empty diff cannot break a rule, but it follows none either: count every applicable convention as missed.
        for name in task.applies:
            per_convention[name]["passed"] = False
            per_convention[name]["findings"] = ["no change was delivered"]
    diff = unified_diff(base_tree, final)
    write_tree(work, {ACCEPTANCE_PATH: task.tests})
    hidden = run_pytest(work, [ACCEPTANCE_PATH], timeout=test_timeout, tail_chars=1500)
    suite = run_pytest(work, [f"--ignore={ACCEPTANCE_PATH}"], timeout=test_timeout, tail_chars=1500)
    return {
        "conventions": per_convention,
        "delivered": delivered,
        "diff": scrub(diff, work),
        "files_changed": checks.changed_paths(base_tree, final),
        "tests": {
            "acceptance_passed": hidden.ok,
            "suite_passed": suite.ok,
            "success": hidden.ok and suite.ok,
            "acceptance_tail": hidden.output if not hidden.ok else "",
            "suite_tail": suite.output if not suite.ok else "",
            "timed_out": hidden.timed_out or suite.timed_out,
        },
    }


def run_task(
    task: Task,
    variant: str,
    model: Model,
    settings: RunSettings,
    base_tree: checks.Tree,
    seed: int = 0,
    guidance_override: str | None = None,
) -> dict[str, Any]:
    """Run one cell. `guidance_override` (used by the workshop) replaces the variant's text; the variant is then a label only."""
    if guidance_override is None and variant not in ALL_VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    work = new_workspace(settings.target, settings.work_parent)
    started = time.time()
    try:
        toolbox = ToolBox(work, base_tree, enforce=is_enforced(variant), test_timeout=settings.test_timeout)
        text = guidance_override if guidance_override is not None else guidance_text(variant, settings.guidance_root)
        system = build_system(text, enforced=is_enforced(variant))
        outcome = run_agent(model, system, task.request, toolbox, settings.max_turns, scrub=lambda s: scrub(s, work))
        record = grade(task, base_tree, work, settings.test_timeout)
    finally:
        remove_workspace(work)
    record.update(
        {
            "task": task.id,
            "split": task.split,
            "variant": variant,
            "model": model.name,
            "temperature_applied": getattr(model, "temperature", None),
            "seed": seed,
            "stop_reason": outcome.stop_reason,
            "error": outcome.error,
            "turns": outcome.turns,
            "usage": {
                "input_tokens": outcome.input_tokens,
                "output_tokens": outcome.output_tokens,
                "cache_read_tokens": outcome.cache_read_tokens,
                "cache_write_tokens": outcome.cache_write_tokens,
            },
            "test_runs": toolbox.test_runs,
            "check_rejections": toolbox.rejections,
            "summary": toolbox.summary,
            "duration_s": round(time.time() - started, 1),
            "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
            "transcript": renumber_call_ids(outcome.transcript),
        }
    )
    return record


def record_path(out_dir: Path, split: str, model_tag: str, variant: str, task_id: str, seed: int = 0) -> Path:
    suffix = "" if seed == 0 else f".s{seed}"
    return out_dir / split / model_tag / variant / f"{task_id}{suffix}.json"


def _scrub_value(value: Any) -> Any:
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, list):
        return [_scrub_value(v) for v in value]
    if isinstance(value, dict):
        return {k: _scrub_value(v) for k, v in value.items()}
    return value


def renumber_call_ids(transcript: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Replace the API's tool-call ids (long random-looking strings that secret scanners flag) with call_1, call_2, ...

    Ids only pair a call with its result inside one run, so renumbering them in order of appearance loses nothing.
    """
    mapping: dict[str, str] = {}

    def new_id(old: str) -> str:
        return mapping.setdefault(old, f"call_{len(mapping) + 1}")

    out = []
    for message in transcript:
        message = dict(message)
        if message.get("role") == "assistant":
            message["tool_calls"] = [{**c, "id": new_id(c["id"])} for c in message.get("tool_calls", [])]
        elif message.get("role") == "tool":
            message["results"] = [{**r, "id": new_id(r["id"])} for r in message.get("results", [])]
        out.append(message)
    return out


def scrub_results(results_dir: Path) -> int:
    """Apply the path scrubber and the id renumbering to every stored record again (idempotent). Returns how many files changed."""
    changed = 0
    for path in sorted(results_dir.rglob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        cleaned = _scrub_value(record)
        if isinstance(cleaned.get("transcript"), list):
            cleaned["transcript"] = renumber_call_ids(cleaned["transcript"])
        if cleaned != record:
            save_record(path, cleaned)
            changed += 1
    return changed


def save_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temp, path)


@dataclass
class Spend:
    """Running token totals and an estimate of cost, shared by worker threads."""

    price_in: float = 1.0
    price_out: float = 5.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def __post_init__(self) -> None:
        self._lock = threading.Lock()

    def add(self, usage: dict[str, int]) -> None:
        with self._lock:
            self.input_tokens += usage["input_tokens"]
            self.output_tokens += usage["output_tokens"]
            self.cache_read_tokens += usage["cache_read_tokens"]
            self.cache_write_tokens += usage["cache_write_tokens"]

    @property
    def usd(self) -> float:
        """Estimate at the stated per-million-token prices; cache reads at 0.1x and cache writes at 1.25x the input price."""
        per_m = 1_000_000
        return (
            self.input_tokens * self.price_in
            + self.cache_read_tokens * self.price_in * 0.1
            + self.cache_write_tokens * self.price_in * 1.25
            + self.output_tokens * self.price_out
        ) / per_m


def run_matrix(
    tasks: list[Task],
    variants: list[str],
    model_factory: Callable[[int], Model],
    model_tag: str,
    settings: RunSettings,
    out_dir: Path,
    workers: int = 1,
    seeds: tuple[int, ...] = (0,),
    budget_usd: float | None = None,
    spend: Spend | None = None,
    log: Callable[[str], None] = print,
    loo_applicable_only: bool = False,
) -> tuple[int, int]:
    """Run every (variant, task, seed) cell that has no stored record. Returns (run, skipped).

    With `loo_applicable_only`, a leave-one-out variant runs only on tasks that offer the convention whose line it
    removes (the line cannot matter anywhere else), which is how the held-out leave-one-out runs were sized.
    """
    base_tree = load_tree(settings.target)
    spend = spend or Spend()
    cells = [
        (variant, task, seed)
        for variant in variants
        for task in tasks
        for seed in seeds
        if not (loo_applicable_only and removed_convention(variant) and removed_convention(variant) not in task.applies)
    ]
    jobs = [c for c in cells if not record_path(out_dir, c[1].split, model_tag, c[0], c[1].id, c[2]).exists()]
    skipped = len(cells) - len(jobs)
    done = 0
    stop = threading.Event()
    lock = threading.Lock()

    def work(job: tuple[str, Task, int]) -> None:
        nonlocal done
        variant, task, seed = job
        if stop.is_set():
            return
        record = run_task(task, variant, model_factory(seed), settings, base_tree, seed)
        save_record(record_path(out_dir, task.split, model_tag, variant, task.id, seed), record)
        spend.add(record["usage"])
        with lock:
            done += 1
            passed = sum(1 for c in record["conventions"].values() if c["applies"] and c["passed"])
            total = sum(1 for c in record["conventions"].values() if c["applies"])
            log(
                f"[{done}/{len(jobs)}] {variant:<24} {task.id:<28} tests={'PASS' if record['tests']['success'] else 'FAIL'} "
                f"conv={passed}/{total} turns={record['turns']} stop={record['stop_reason']} "
                f"tokens={record['usage']['input_tokens'] + record['usage']['output_tokens']} {record['duration_s']}s"
            )
            if budget_usd is not None and spend.usd >= budget_usd:
                log(f"budget of ${budget_usd:.2f} reached (estimate ${spend.usd:.2f}); stopping")
                stop.set()

    if workers <= 1:
        for job in jobs:
            work(job)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(work, jobs))
    return done, skipped
