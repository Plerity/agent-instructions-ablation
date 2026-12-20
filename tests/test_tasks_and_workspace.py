"""The task set as data, the workspace helpers, and the proof that tasks are solvable (needs the evaluation extras)."""

from __future__ import annotations

from collections import Counter
import subprocess
import sys

import pytest

from agent_ablation.checks import CONVENTIONS
from agent_ablation.tasks import SPLITS, load_all, load_tasks
from agent_ablation.validate import baseline_suite_green, validate_task
from agent_ablation.workspace import apply_ops, new_workspace, remove_workspace, run_pytest, scrub, unified_diff, write_tree
from conftest import TARGET


def test_task_counts_and_unique_ids():
    dev, held = load_tasks("dev"), load_tasks("heldout")
    assert (len(dev), len(held)) == (10, 40)
    ids = [t.id for t in dev + held]
    assert len(ids) == len(set(ids))
    assert all(t.id.startswith("d") for t in dev) and all(t.id.startswith("h") for t in held)  # both lists are non-empty: their lengths are asserted above


def test_every_task_has_a_request_tests_and_a_solution():
    for task in load_all().values():
        assert len(task.request) > 80 and "def test_" in task.tests and task.solution
        assert "tests" in task.applies and set(task.applies) <= set(CONVENTIONS)
        assert task.kind in ("feature", "bug")


def test_heldout_gives_each_convention_enough_opportunities():
    counts = Counter(c for t in load_tasks("heldout") for c in t.applies)
    assert counts["tests"] == 40
    assert counts["money"] >= 14 and counts["audit"] >= 14 and counts["layering"] >= 12
    assert counts["migration"] >= 10 and counts["dependency"] >= 6
    assert sum(1 for t in load_tasks("heldout") if t.kind == "bug") >= 6


def test_requests_do_not_hand_over_the_conventions():
    """A request may name an interface, but it must not quote the instructions the experiment is testing."""
    banned = ["audit.record", "migrate:up", "round half up to a whole cent, like orderdesk", "conn and client fixtures", "Never use float"]
    for task in load_all().values():
        for phrase in banned:
            assert phrase not in task.request


def test_the_target_does_state_most_of_the_rules_in_its_docstrings():
    """A fact the README relies on ("What none means"): five modules carry a sentence that states or implies a rule."""
    from agent_ablation.workspace import load_tree

    tree = load_tree(TARGET)
    expected = {
        "orderdesk/audit.py": "Every service function that writes calls record()",
        "orderdesk/routes/__init__.py": "They never touch the database",
        "orderdesk/repositories/__init__.py": "Write methods start with insert_",
        "orderdesk/money.py": "Amounts are integer cents",
        "orderdesk/http.py": "Every call to another service goes through these helpers",
        "tests/conftest.py": "they never open their own",
    }
    for path, sentence in expected.items():
        assert sentence in tree[path], path
    assert not any("migrations/" in text and "NNNN" in text for text in tree.values())  # migration naming is never stated


def test_the_target_is_not_the_instructions():
    """The target holds no instructions file: no convention document, and none of the guidance phrases.

    It does state, or partly state, five of the six rules in module docstrings (see README, "What none means"), so variant `none` is
    "no instructions file", not "no information". This test only bans the guidance phrases from the target.
    """
    from agent_ablation.workspace import load_tree

    text = "\n".join(load_tree(TARGET).values()).lower()
    for phrase in ("convention", "never use float", "do not add requests"):
        assert phrase not in text


def test_both_splits_exist_and_are_disjoint():
    assert SPLITS == ("dev", "heldout")
    assert not {t.request for t in load_tasks("dev")} & {t.request for t in load_tasks("heldout")}


def test_apply_ops_variants_and_errors(base_tree):
    tree = apply_ops(base_tree, [{"op": "write", "path": "new.txt", "content": "x"}, {"op": "delete", "path": "README.md"}])
    assert tree["new.txt"] == "x" and "README.md" not in tree and "README.md" in base_tree
    with pytest.raises(ValueError):
        apply_ops(base_tree, [{"op": "replace", "path": "orderdesk/money.py", "old": "return", "new": "yield"}])  # several matches
    with pytest.raises(ValueError):
        apply_ops(base_tree, [{"op": "explode", "path": "x"}])


def test_unified_diff_and_scrub(base_tree):
    changed = dict(base_tree)
    changed["README.md"] = base_tree["README.md"] + "more\n"
    changed["new.txt"] = "hello\n"
    diff = unified_diff(base_tree, changed)
    assert "--- a/README.md" in diff and "+more" in diff and "--- /dev/null" in diff and "+++ b/new.txt" in diff
    assert unified_diff(base_tree, base_tree) == ""
    home = "/" + "home"  # written in pieces so this file does not look like a leaked path
    mac_home = "/" + "Users"
    assert scrub(f"error in {home}/alice/work/repo/x.py", f"{home}/alice/work/repo") == "error in <repo>/x.py"
    assert scrub(f"see {mac_home}/bob/code and {home}/carol/x") == "see <home>/code and <home>/x"
    loopback = ".".join(["127", "0", "0", "1"])
    assert scrub(f"connect to {loopback}:8000") == "connect to localhost:8000"


def test_workspace_copy_is_independent_of_the_target():
    work = new_workspace(TARGET)
    try:
        (work / "orderdesk" / "money.py").write_text("changed")
        assert "changed" not in (TARGET / "orderdesk" / "money.py").read_text()
        assert not (work / "tests" / "__pycache__").exists()
    finally:
        remove_workspace(work)


def test_run_pytest_times_out_and_reports_it():
    work = new_workspace(TARGET)
    try:
        write_tree(work, {"tests/test_slow.py": "import time\n\n\ndef test_slow():\n    time.sleep(30)\n"})
        run = run_pytest(work, ["tests/test_slow.py"], timeout=2)
        assert run.timed_out and not run.ok and "timed out" in run.output
    finally:
        remove_workspace(work)


def test_run_pytest_counts(evaluation_deps):
    work = new_workspace(TARGET)
    try:
        write_tree(work, {"tests/test_mix.py": "def test_a():\n    assert True\n\n\ndef test_b():\n    assert False\n"})
        run = run_pytest(work, ["tests/test_mix.py"])
        assert (run.passed, run.failed, run.ok) == (1, 1, False)
        write_tree(work, {"tests/test_skip.py": "import pytest\n\n\n@pytest.mark.skip\ndef test_s():\n    pass\n\n\ndef test_ok():\n    pass\n"})
        skipped = run_pytest(work, ["tests/test_skip.py"])
        assert skipped.skipped == 1 and not skipped.ok  # a skipped test is never a pass
    finally:
        remove_workspace(work)


def test_the_target_suite_is_green(evaluation_deps):
    green, output = baseline_suite_green(TARGET)
    assert green, output


@pytest.mark.parametrize("prefix", ["d01", "d03", "d05", "d07", "d09"])
def test_dev_tasks_fail_before_and_pass_with_the_reference_solution(evaluation_deps, prefix):
    task = next(t for t in load_tasks("dev") if t.id.startswith(prefix))
    verdict = validate_task(task, TARGET)
    assert verdict.ok, verdict.problems


@pytest.mark.parametrize("prefix", ["h01", "h07", "h19", "h32"])
def test_some_heldout_tasks_validate(evaluation_deps, prefix):
    task = next(t for t in load_tasks("heldout") if t.id.startswith(prefix))
    verdict = validate_task(task, TARGET)
    assert verdict.ok, verdict.problems


def test_a_task_whose_test_already_passes_is_reported(evaluation_deps):
    from dataclasses import replace

    task = replace(load_tasks("dev")[1], tests="def test_trivial():\n    assert True\n")
    verdict = validate_task(task, TARGET)
    assert not verdict.ok and any("already passes" in p for p in verdict.problems)


def test_cli_entry_point_lists_tasks():
    out = subprocess.run([sys.executable, "-m", "agent_ablation", "list"], capture_output=True, text=True, check=True).stdout
    assert "dev: 10 tasks" in out and "heldout: 40 tasks" in out and "h19_apply_shipping" in out
