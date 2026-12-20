"""A compact listing of stored runs for reading by eye: one line per run, optional transcript for one run.

    aia inspect --results results --split heldout --model ollama:gpt-oss:20b [--variant short] [--task h07] [--transcript]
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .models import parse_model_spec
from .report import load_records


def _calls(record: dict[str, Any]) -> str:
    names = [c["name"] for m in record["transcript"] if m["role"] == "assistant" for c in m["tool_calls"]]
    return " ".join(f"{n[:4]}" for n in names)


def show(results: Path, split: str, model: str, variant: str | None, task: str | None, transcript: bool) -> int:
    data = load_records(results, split, parse_model_spec(model).tag)
    if not data:
        print("no records")
        return 1
    for name in sorted(data):
        if variant and name != variant:
            continue
        for task_id in sorted(data[name]):
            if task and not task_id.startswith(task):
                continue
            for record in data[name][task_id]:
                broken = [n for n, c in record["conventions"].items() if c["applies"] and not c["passed"]]
                print(
                    f"{name:<22} {task_id:<34} tests={'PASS' if record['tests']['success'] else 'FAIL'} broken={','.join(broken) or '-':<26} "
                    f"turns={record['turns']:>2} stop={record['stop_reason']:<11} rej={record.get('check_rejections', 0)} {_calls(record)}"
                )
                if transcript:
                    for message in record["transcript"]:
                        if message["role"] == "assistant":
                            for call in message["tool_calls"]:
                                print(f"    > {call['name']} {str(call['arguments'])[:300]}")
                            if message["text"]:
                                print(f"    # {message['text'][:300]}")
                        elif message["role"] == "tool":
                            for result in message["results"]:
                                print(f"    < {'ERROR ' if result['is_error'] else ''}{result['content'][:400]!r}")
                    print("    diff:")
                    print("      " + record["diff"].replace("\n", "\n      "))
                    for name_, c in record["conventions"].items():
                        for finding in c["findings"]:
                            print(f"    finding: {finding}")
                    if not record["tests"]["success"]:
                        print(f"    acceptance: {record['tests']['acceptance_tail'][-600:]}")
                        print(f"    suite: {record['tests']['suite_tail'][-600:]}")
    return 0
