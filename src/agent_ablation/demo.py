"""The walkthrough for a screen recording. It replays stored runs: it never calls a model or a service.

`aia export-demo` builds the replay file from a results folder (one task under three variants plus the grid);
`aia demo --replay` plays it back, deterministically, with a short pause between lines. The replay file is package
data (`agent_ablation/data/replay.json`), so the demo also works after a plain, non-editable install.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import textwrap
import time
from typing import Any

from .checks import CONVENTIONS
from .report import load_records, narrow_grid_table
from .guidance import MAIN_VARIANTS

def default_replay_path() -> Path:
    """The replay file that ships inside the package."""
    return Path(__file__).resolve().parent / "data" / "replay.json"


SCENES = (
    ("none", "No written guidance"),
    ("short", "Short instructions file (six lines)"),
    ("short_check", "Short instructions file, plus the pre-edit check"),
)
WIDTH = 100
NOTE = (
    "[100, 100] or [0, 0] means every task agreed, not certainty. Percentages are rounded half up from exact counts. "
    "The check applies the same rules as the grader."
)


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def condense(record: dict[str, Any]) -> dict[str, Any]:
    """Keep what a viewer needs from a stored run: the steps, the verdicts, the diff."""
    steps: list[dict[str, Any]] = []
    for message in record["transcript"]:
        if message["role"] == "assistant":
            for call in message["tool_calls"]:
                arguments = call["arguments"]
                detail = arguments.get("path") or arguments.get("summary") or ""
                steps.append({"kind": "call", "turn": message["turn"], "tool": call["name"], "detail": _clip(str(detail), 70)})
        elif message["role"] == "tool":
            for result in message["results"]:
                steps.append({"kind": "result", "tool": result["name"], "error": result["is_error"], "text": _clip(result["content"], 600)})
    return {
        "variant": record["variant"],
        "turns": record["turns"],
        "steps": steps,
        "conventions": {k: {"applies": v["applies"], "passed": v["passed"], "findings": v["findings"][:3]} for k, v in record["conventions"].items()},
        "tests": {"success": record["tests"]["success"]},
        "check_rejections": record.get("check_rejections", 0),
        "diff": record["diff"],
        "files_changed": record["files_changed"],
    }


def export(results_dir: Path, model_tag: str, task_id: str, split: str, out: Path) -> int:
    data = load_records(results_dir, split, model_tag)
    scenes = []
    task_name, model = "", ""
    for variant, label in SCENES:
        records = [r for task, rs in data.get(variant, {}).items() if task.startswith(task_id) for r in rs]
        if not records:
            print(f"no stored run of {task_id} under {variant}", file=sys.stderr)
            return 1
        scenes.append({"label": label, **condense(records[0])})
        task_name, model = records[0]["task"], records[0]["model"]
    payload = {
        "model": model,
        "task": task_name,
        "n_tasks": len(data["none"]),
        "grid": narrow_grid_table(data, MAIN_VARIANTS),
        "scenes": scenes,
        "note": "Stored runs, replayed. No model is called.",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


class Printer:
    def __init__(self, delay: float, stream: Any = None) -> None:
        self.delay = delay
        self.stream = stream or sys.stdout

    def line(self, text: str = "", pause: float = 1.0) -> None:
        print(text, file=self.stream)
        self.stream.flush()
        if self.delay:
            time.sleep(self.delay * pause)

    def wrapped(self, text: str, indent: str = "  ", pause: float = 1.0) -> None:
        for chunk in textwrap.wrap(text, WIDTH - len(indent)) or [""]:
            self.line(indent + chunk, 0.3)
        if self.delay:
            time.sleep(self.delay * pause)


def _verdict_line(scene: dict[str, Any]) -> str:
    applicable = {k: v for k, v in scene["conventions"].items() if v["applies"]}
    broken = [k for k, v in applicable.items() if not v["passed"]]
    tests = "tests PASS" if scene["tests"]["success"] else "tests FAIL"
    conv = "all conventions followed" if not broken else f"{len(broken)} of {len(applicable)} conventions broken: {', '.join(broken)}"
    return f"{tests}   |   {conv}"


def play_scene(printer: Printer, scene: dict[str, Any]) -> None:
    printer.line("=" * WIDTH, 0.5)
    printer.line(scene["label"].upper(), 1.2)
    printer.line("-" * WIDTH, 0.3)
    for step in scene["steps"]:
        if step["kind"] == "call":
            printer.line(f"  turn {step['turn']:>2}  {step['tool']:<11} {step['detail']}", 0.4)
        elif step["error"] and step["text"].startswith(("Rejected", "Finish rejected")):
            printer.line("           CHECK REJECTED THE EDIT:", 1.0)
            for part in step["text"].replace(" - ", "\n- ").split("\n")[:6]:
                printer.wrapped(part, "             ", 0.2)
            printer.line("", 0.8)
    printer.line(f"  result: {_verdict_line(scene)}", 1.5)
    for name in CONVENTIONS:
        info = scene["conventions"][name]
        if info["applies"] and not info["passed"]:
            printer.wrapped(f"{name}: {info['findings'][0] if info['findings'] else 'broken'}", "    - ", 0.6)
    printer.line("", 0.8)


def play(path: Path, delay: float = 0.6, replay: bool = True, stream: Any = None) -> int:
    if not path.exists():
        print(f"no replay file at {path}; build one with `aia export-demo` (needs a checkout with results/)", file=sys.stderr)
        return 1
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"{path} is not valid JSON ({exc.msg} at line {exc.lineno})", file=sys.stderr)
        return 1
    printer = Printer(delay, stream)
    printer.line("agent-instructions-ablation: one task, three ways of instructing the same agent", 1.5)
    printer.line(f"task {data['task']}   |   model {data['model']}   |   {data['note']}", 1.5)
    printer.line("", 0.5)
    for scene in data["scenes"]:
        play_scene(printer, scene)
    fixed = data["scenes"][-1]
    if fixed.get("diff"):
        printer.line("the diff the agent kept under the check (first lines):", 1.0)
        for diff_line in fixed["diff"].splitlines()[:22]:
            printer.line("  " + diff_line[: WIDTH - 2], 0.12)
        printer.line("", 1.0)
    printer.line("=" * WIDTH, 0.5)
    printer.line(f"ALL {data.get('n_tasks', '')} HELD-OUT TASKS, one run each (95% bootstrap interval over tasks)".replace("ALL  ", "ALL "), 1.5)
    printer.line("", 0.3)
    for row in data["grid"].splitlines():
        printer.line(row, 0.45)
    printer.line("", 0.3)
    printer.wrapped(NOTE, "", 1.5)
    return 0
