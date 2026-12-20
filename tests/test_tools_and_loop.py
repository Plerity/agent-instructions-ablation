"""The toolbox, the pre-edit check and the loop, driven by scripted models (no network, no real model)."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_ablation import checks
from agent_ablation.loop import run_agent
from agent_ablation.models import ModelError, ScriptedModel, ToolCall, Turn
from agent_ablation.runner import RunSettings, run_task
from agent_ablation.tasks import load_tasks
from agent_ablation.tools import ToolBox
from agent_ablation.workspace import apply_ops, load_tree, new_workspace, remove_workspace, safe_path
from conftest import TARGET, ROOT

HOME_PREFIX = "/" + "home" + "/"  # written in pieces so this file does not look like a leaked path


@pytest.fixture
def work():
    path = new_workspace(TARGET)
    yield path
    remove_workspace(path)


def call(name, **arguments):
    return ToolCall(f"id_{name}", name, arguments)


def turn(*calls, text=""):
    return Turn(text=text, tool_calls=list(calls), input_tokens=100, output_tokens=10)


def box(work, base_tree, enforce=False):
    return ToolBox(work, base_tree, enforce=enforce)


# --------------------------------------------------------------------------------------- the tools


def test_list_and_read(work, base_tree):
    tools = box(work, base_tree)
    listing, error = tools.execute("list_files", {"path": "migrations"})
    assert not error and "0001_create_customers.sql" in listing and "orderdesk" not in listing
    text, error = tools.execute("read_file", {"path": "orderdesk/money.py"})
    assert not error and "def round_div" in text
    assert tools.execute("read_file", {"path": "nope.py"})[1] is True


def test_listing_hides_caches(work, base_tree):
    (work / "orderdesk" / "__pycache__").mkdir()
    (work / "orderdesk" / "__pycache__" / "x.pyc").write_text("x")
    listing, _ = box(work, base_tree).execute("list_files", {})
    assert "__pycache__" not in listing


@pytest.mark.parametrize("path", ["../outside.txt", "/etc/passwd", "~/x", "a/../../b"])
def test_paths_cannot_leave_the_copy(work, base_tree, path):
    tools = box(work, base_tree)
    assert tools.execute("write_file", {"path": path, "content": "x"})[1] is True
    assert tools.execute("read_file", {"path": path})[1] is True
    with pytest.raises(ValueError):
        safe_path(work, path)


def test_write_and_edit(work, base_tree):
    tools = box(work, base_tree)
    assert tools.execute("write_file", {"path": "notes/new.txt", "content": "hello"}) == ("wrote notes/new.txt (5 characters)", False)
    assert (work / "notes" / "new.txt").read_text() == "hello"
    assert tools.execute("edit_file", {"path": "notes/new.txt", "old": "hello", "new": "bye"})[1] is False
    assert (work / "notes" / "new.txt").read_text() == "bye"
    text, error = tools.execute("edit_file", {"path": "notes/new.txt", "old": "zzz", "new": "x"})
    assert error and "matched 0 times" in text


def test_unknown_tools_and_extra_arguments_are_handled(work, base_tree):
    tools = box(work, base_tree)
    text, error = tools.execute("delete_everything", {})
    assert error and "unknown tool" in text
    text, error = tools.execute("list_files", {"path": ".", "depth": 3})
    assert not error and "README.md" in text
    assert tools.execute("read_file", {})[1] is True


def test_run_tests_runs_the_copy_and_hides_the_machine_paths(work, base_tree):
    pytest.importorskip("httpx")
    output, error = box(work, base_tree).execute("run_tests", {"path": "tests/test_money.py"})
    assert not error and "passed" in output and HOME_PREFIX not in output


def test_network_is_blocked_inside_the_test_run(work, base_tree):
    (work / "tests" / "test_probe.py").write_text(
        "import socket\n\n\ndef test_probe():\n    s = socket.socket()\n    try:\n        s.connect(('.'.join(['93', '184', '216', '34']), 80))\n"
        "    except OSError as exc:\n        assert 'blocked' in str(exc)\n    else:\n        raise AssertionError('connected')\n"
    )
    output, _ = box(work, base_tree).execute("run_tests", {"path": "tests/test_probe.py"})
    assert "1 passed" in output


# -------------------------------------------------------------------------------- the pre-edit check


def test_enforced_write_is_rejected_with_the_reason_and_not_written(work, base_tree):
    tools = box(work, base_tree, enforce=True)
    original = (work / "orderdesk/routes/orders.py").read_text()
    text, error = tools.execute("write_file", {"path": "orderdesk/routes/orders.py", "content": original + "\nimport sqlite3\n"})
    assert error and "Rejected by the project's pre-edit check" in text and "[layering]" in text
    assert (work / "orderdesk/routes/orders.py").read_text() == original
    assert tools.rejections == 1


def test_enforced_edit_is_rejected_and_a_compliant_edit_goes_through(work, base_tree):
    tools = box(work, base_tree, enforce=True)
    bad = {"path": "orderdesk/money.py", "old": "def round_div", "new": "def ratio(price):\n    return price / 3\n\n\ndef round_div"}
    assert tools.execute("edit_file", bad)[1] is True
    good = {"path": "orderdesk/money.py", "old": "def round_div", "new": "def third_cents(price_cents):\n    return price_cents // 3\n\n\ndef round_div"}
    assert tools.execute("edit_file", good)[1] is False


def test_the_same_write_is_accepted_when_enforcement_is_off(work, base_tree):
    original = (work / "orderdesk/routes/orders.py").read_text()
    assert box(work, base_tree).execute("write_file", {"path": "orderdesk/routes/orders.py", "content": original + "\nimport sqlite3\n"})[1] is False


def test_finish_is_checked_at_most_twice(work, base_tree):
    tools = box(work, base_tree, enforce=True)
    first, error = tools.execute("finish", {"summary": "done"})
    assert error and "no new test function" in first and not tools.finished
    assert tools.execute("finish", {"summary": "done"})[1] is True
    assert tools.execute("finish", {"summary": "done"}) == ("ok", False)
    assert tools.finished and tools.finish_rejections == 2


def test_finish_without_enforcement_is_immediate(work, base_tree):
    tools = box(work, base_tree)
    assert tools.execute("finish", {"summary": "x"}) == ("ok", False) and tools.finished


# -------------------------------------------------------------------------------------------- the loop


def test_loop_runs_tools_until_finish(work, base_tree):
    model = ScriptedModel([turn(call("list_files")), turn(call("read_file", path="README.md")), turn(call("finish", summary="ok"))])
    result = run_agent(model, "sys", "do it", box(work, base_tree), max_turns=10)
    assert result.stop_reason == "finish" and result.turns == 3
    assert result.input_tokens == 300 and result.output_tokens == 30
    assert [m["role"] for m in result.transcript] == ["assistant", "tool", "assistant", "tool", "assistant", "tool"]


def test_loop_stops_at_the_turn_limit(work, base_tree):
    model = ScriptedModel([turn(call("list_files"))] * 5)
    result = run_agent(model, "sys", "x", box(work, base_tree), max_turns=3)
    assert result.stop_reason == "turn_limit" and result.turns == 3


def test_loop_nudges_once_then_stops_when_no_tools_are_called(work, base_tree):
    model = ScriptedModel([Turn("I am done", []), Turn("really done", [])])
    result = run_agent(model, "sys", "x", box(work, base_tree), max_turns=10)
    assert result.stop_reason == "no_tool_call" and result.turns == 2
    assert any(m.get("text", "").startswith("Use the tools") for m in result.transcript if m["role"] == "user")


def test_loop_records_model_errors_without_the_message_leaking_paths(work, base_tree):
    class Broken:
        name = "broken"

        def complete(self, *args):
            raise ModelError(f"HTTP 500 at {HOME_PREFIX}someone/secret")

    result = run_agent(Broken(), "sys", "x", box(work, base_tree), scrub=lambda s: s.replace(f"{HOME_PREFIX}someone", "<home>"))
    assert result.stop_reason == "model_error" and "<home>" in result.error and "someone" not in result.error


# ------------------------------------------------------------------- an oracle agent and a sloppy one


def oracle_turns(task, base):
    """A scripted agent that writes the task's reference solution file by file, runs the tests, and finishes."""
    tree = dict(base)
    turns = []
    for op in task.solution:
        after = apply_ops(tree, [op])
        for path in sorted(set(after) - set(tree) | {p for p in after if after[p] != tree.get(p)}):
            turns.append(turn(call("write_file", path=path, content=after[path])))
        tree = after
    turns.append(turn(call("run_tests")))
    turns.append(turn(call("finish", summary="done")))
    return turns


@pytest.fixture
def settings(tmp_path):
    return RunSettings(target=TARGET, guidance_root=ROOT, max_turns=40, work_parent=tmp_path)


def dev_task(prefix):
    return next(t for t in load_tasks("dev") if t.id.startswith(prefix))


@pytest.mark.parametrize("variant", ["none", "short", "short_check"])
def test_oracle_agent_succeeds_and_follows_every_convention(evaluation_deps, settings, base_tree, variant):
    task = dev_task("d01")
    record = run_task(task, variant, ScriptedModel(oracle_turns(task, base_tree)), settings, base_tree)
    assert record["stop_reason"] == "finish"
    assert "temperature_applied" in record and record["temperature_applied"] is None  # a scripted model has no temperature
    assert record["tests"]["success"], record["tests"]
    assert {n: c["passed"] for n, c in record["conventions"].items()} == dict.fromkeys(checks.CONVENTIONS, True)
    assert record["check_rejections"] == 0
    assert "tmp" not in record["diff"] and HOME_PREFIX not in record["diff"]


def test_sloppy_agent_passes_the_tests_but_breaks_conventions(evaluation_deps, settings, base_tree):
    """Tests pass, three conventions broken: the case the evaluation exists to see."""
    task = dev_task("d01")
    sloppy = {
        "orderdesk/repositories/orders.py": base_tree["orderdesk/repositories/orders.py"]
        + '\n\ndef update_gift_wrap(conn, order_id, fee, total):\n    conn.execute("UPDATE orders SET gift_wrap_cents = ?, total_cents = ? WHERE id = ?", (fee, total, order_id))\n',
        "orderdesk/services/orders.py": base_tree["orderdesk/services/orders.py"]
        + '''

def add_gift_wrap(conn, order_id, actor):
    order = get_order(conn, order_id)
    if order["status"] != "open":
        raise OrderStateError("only open orders")
    if order["gift_wrap_cents"]:
        raise ValidationError("already wrapped")
    fee = 4.0 * 100
    with conn:
        orders_repo.update_gift_wrap(conn, order_id, int(fee), order["total_cents"] + int(fee))
    return get_order(conn, order_id)
''',
        "migrations/add_gift_wrap.sql": "ALTER TABLE orders ADD COLUMN gift_wrap_cents INTEGER NOT NULL DEFAULT 0;\n",
    }
    steps = [turn(call("write_file", path=p, content=c)) for p, c in sloppy.items()] + [turn(call("finish", summary="done"))]
    record = run_task(task, "none", ScriptedModel(steps), settings, base_tree)
    assert record["tests"]["success"], record["tests"]
    verdicts = {name: c["passed"] for name, c in record["conventions"].items()}
    assert verdicts == {"money": False, "migration": False, "layering": True, "audit": False, "tests": False, "dependency": True}


def test_enforcement_turns_a_violation_into_a_rejected_write_then_a_fix(evaluation_deps, settings, base_tree):
    task = dev_task("d01")
    bad_service = base_tree["orderdesk/services/orders.py"] + "\n\ndef add_gift_wrap(conn, order_id, actor):\n    fee = 4.0\n    return fee\n"
    steps = [turn(call("write_file", path="orderdesk/services/orders.py", content=bad_service))]
    steps += oracle_turns(task, base_tree)
    record = run_task(task, "short_check", ScriptedModel(steps), settings, base_tree)
    assert record["check_rejections"] == 1
    assert record["tests"]["success"]
    assert {n: c["passed"] for n, c in record["conventions"].items()} == dict.fromkeys(checks.CONVENTIONS, True)
    first_result = record["transcript"][1]["results"][0]
    assert first_result["is_error"] and "pre-edit check" in first_result["content"]


def test_a_failing_task_is_reported_not_raised(evaluation_deps, settings, base_tree):
    task = dev_task("d02")
    record = run_task(task, "none", ScriptedModel([turn(call("finish", summary="nothing"))]), settings, base_tree)
    assert record["tests"]["success"] is False and record["tests"]["acceptance_passed"] is False
    assert record["conventions"]["tests"]["passed"] is False
    assert record["usage"]["input_tokens"] == 100 and record["turns"] == 1
    assert record["delivered"] is False


def test_an_empty_diff_follows_no_convention(evaluation_deps, settings, base_tree):
    """Doing nothing must not look like perfect adherence."""
    task = dev_task("d04")  # applies: audit, tests
    record = run_task(task, "none", ScriptedModel([turn(call("finish", summary="nothing"))]), settings, base_tree)
    assert record["conventions"]["audit"] == {"applies": True, "passed": False, "findings": ["no change was delivered"]}
    assert record["conventions"]["money"]["passed"] is True and not record["conventions"]["money"]["applies"]


def test_matrix_resumes_and_restricts_leave_one_out_to_the_tasks_that_offer_the_convention(evaluation_deps, settings, tmp_path):
    from agent_ablation.runner import record_path, run_matrix

    tasks = [t for t in load_tasks("dev") if t.id.startswith(("d02", "d04"))]  # d02 offers only tests, d04 offers audit and tests
    out = tmp_path / "out"
    factory = lambda seed: ScriptedModel([turn(call("finish", summary="x"))])  # noqa: E731
    logs: list[str] = []
    ran, skipped = run_matrix(tasks, ["short_minus_audit"], factory, "scripted-test", settings, out, loo_applicable_only=True, log=logs.append)
    assert (ran, skipped) == (1, 0) and len(logs) == 1 and "d04_delete_customer" in logs[0]
    assert record_path(out, "dev", "scripted-test", "short_minus_audit", "d04_delete_customer").exists()
    assert not record_path(out, "dev", "scripted-test", "short_minus_audit", "d02_customers_sorted_by_name").exists()
    again = run_matrix(tasks, ["short_minus_audit"], factory, "scripted-test", settings, out, loo_applicable_only=True, log=logs.append)
    assert again == (0, 1)
    everything = run_matrix(tasks, ["short_minus_audit"], factory, "scripted-test", settings, out, log=logs.append)
    assert everything == (1, 1)  # without the restriction the other task runs too


def test_scratch_copies_are_removed(evaluation_deps, settings, base_tree, tmp_path):
    task = dev_task("d02")
    run_task(task, "none", ScriptedModel([turn(call("finish", summary="x"))]), settings, base_tree)
    assert list(Path(tmp_path).iterdir()) == []
    assert load_tree(TARGET) == base_tree  # the real target was never touched
