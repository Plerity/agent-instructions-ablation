"""Reports built from synthetic stored records, so the tables are checked against numbers worked out in advance."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_ablation import report
from agent_ablation.checks import CONVENTIONS

MODEL = "ollama:test-model"
TAG = "ollama-test-model"


def make_record(task, variant, passed, applies, broken=(), tokens=1000, turns=5, seed=0):
    conventions = {
        name: {"applies": name in applies, "passed": name not in broken, "findings": [f"[{name}] x.py:1: broken"] if name in broken else []}
        for name in CONVENTIONS
    }
    return {
        "task": task, "split": "heldout", "variant": variant, "model": MODEL, "seed": seed, "stop_reason": "finish", "turns": turns,
        "usage": {"input_tokens": tokens, "output_tokens": 100, "cache_read_tokens": 0, "cache_write_tokens": 0},
        "tests": {"success": passed}, "conventions": conventions, "check_rejections": 0, "finished_at": "2026-12-17T10:00:00",
        "diff": "", "files_changed": [], "transcript": [],
    }


def store(results: Path, records):
    for r in records:
        path = results / r["split"] / TAG / r["variant"] / f"{r['task']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(r), encoding="utf-8")


@pytest.fixture
def populated(tmp_path):
    records = []
    for i in range(20):
        task = f"t{i:02d}"
        applies = ("money", "audit", "tests")
        records.append(make_record(task, "none", passed=i % 2 == 0, applies=applies, broken=("money", "audit", "tests")))
        records.append(make_record(task, "short", passed=True, applies=applies, broken=("audit",) if i < 10 else ()))
        records.append(make_record(task, "short_minus_money", passed=True, applies=applies, broken=("money", "audit") if i < 10 else ("money",)))
        records.append(make_record(task, "short_minus_audit", passed=True, applies=applies, broken=("audit",) if i < 10 else ()))
    store(tmp_path, records)
    return tmp_path


def test_load_records_groups_by_variant_and_task(populated):
    data = report.load_records(populated, "heldout", TAG)
    assert set(data) == {"none", "short", "short_minus_money", "short_minus_audit"}
    assert len(data["none"]) == 20 and data["none"]["t03"][0]["task"] == "t03"
    assert report.load_records(populated, "dev", TAG) == {}


def test_task_pair_counts_only_applicable_conventions(populated):
    data = report.load_records(populated, "heldout", TAG)
    assert report.task_pair(data["none"]["t00"], "success") == (1.0, 1.0)
    assert report.task_pair(data["none"]["t01"], "success") == (0.0, 1.0)
    assert report.task_pair(data["none"]["t00"], "adherence") == (0.0, 3.0)
    assert report.task_pair(data["short"]["t00"], "adherence") == (2.0, 3.0)
    assert report.task_pair(data["short"]["t00"], "layering") == (0.0, 0.0)  # not offered by the task


def test_seeds_are_averaged_inside_a_task(tmp_path):
    first = make_record("t", "none", True, ("money", "tests"), seed=0)
    second = make_record("t", "none", False, ("money", "tests"), broken=("money",), seed=1)
    data = {"none": {"t": [first, second]}}
    assert report.task_pair(data["none"]["t"], "success") == (0.5, 1.0)
    assert report.task_pair(data["none"]["t"], "money") == (0.5, 1.0)


def test_cells_and_usage(populated):
    data = report.load_records(populated, "heldout", TAG)
    assert report.cell(data, "none", "success").estimate == 0.5
    assert report.cell(data, "short", "success").estimate == 1.0
    assert report.cell(data, "short", "audit").estimate == 0.5
    assert report.cell(data, "short", "layering") is None
    assert report.cell(data, "missing", "success") is None
    usage = report.mean_usage(data, "short")
    assert usage["turns"] == 5 and usage["tokens"] == 1100 and usage["tasks"] == 20


def test_contrast_reports_the_sign_and_whether_it_is_separated(populated):
    data = report.load_records(populated, "heldout", TAG)
    text = report.contrast_table(data, (("short", "none"),))
    assert "short minus none" in text
    adherence_row = next(line for line in text.splitlines() if "adherence" in line)
    assert "+" in adherence_row and "interval excludes 0" in adherence_row
    success_row = next(line for line in text.splitlines() if "success" in line)
    assert "+50 pts" in success_row


def test_leave_one_out_rows_measure_the_removed_line(populated):
    data = report.load_records(populated, "heldout", TAG)
    rows = {row["convention"]: row for row in report.loo_rows(data)}
    assert set(rows) == {"money", "audit"}
    assert rows["money"]["with_line"] == 1.0 and rows["money"]["without_line"] == 0.0
    assert rows["money"]["own"].separated_from_zero
    assert rows["audit"]["with_line"] == 0.5 and rows["audit"]["without_line"] == 0.5
    assert not rows["audit"]["own"].separated_from_zero
    table = report.loo_table(data)
    assert "money" in table and "-100 pts" in table and "no difference on any task" in table


def test_verdict_wording():
    from agent_ablation.stats import Interval

    assert report.verdict(Interval(0.2, 0.1, 0.3, 10)) == "interval excludes 0"
    assert report.verdict(Interval(-0.2, -0.3, -0.1, 10)) == "interval excludes 0"
    assert report.verdict(Interval(0.1, -0.1, 0.3, 10)) == "interval includes 0"
    assert report.verdict(Interval(0.1, 0.0, 0.3, 10)) == "interval includes 0"
    assert report.verdict(Interval(0.0, 0.0, 0.0, 10)) == "no difference on any task"


def test_render_has_the_three_sections_and_the_window(populated):
    text = report.render(populated, "heldout", TAG)
    assert "### Grid" in text and "### Differences" in text and "### Leave-one-out" in text
    assert "2026-12-17 to 2026-12-17" in text and MODEL in text
    assert report.render(populated, "dev", TAG).startswith("No records")


def test_spend_summary(populated):
    data = report.load_records(populated, "heldout", TAG)
    totals = report.spend_summary(data)
    assert totals["runs"] == 80 and totals["input_tokens"] == 80_000 and totals["output_tokens"] == 8_000


def test_reports_use_seed_zero_and_the_repeat_summary_compares_seeds(tmp_path):
    records = []
    for i in range(4):
        task = f"t{i}"
        records.append(make_record(task, "short", True, ("money", "tests"), seed=0))
        records.append(make_record(task, "short", i % 2 == 0, ("money", "tests"), broken=("money",) if i == 3 else (), seed=1))
    for r in records:
        path = tmp_path / "heldout" / TAG / "short" / (f"{r['task']}.json" if r["seed"] == 0 else f"{r['task']}.s1.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(r), encoding="utf-8")
    primary = report.load_records(tmp_path, "heldout", TAG)
    assert all(len(rs) == 1 for rs in primary["short"].values())
    assert report.cell(primary, "short", "success").estimate == 1.0
    everything = report.load_records(tmp_path, "heldout", TAG, seeds=None)
    assert all(len(rs) == 2 for rs in everything["short"].values())
    text = report.repeat_summary(tmp_path, "heldout", TAG, "short")
    assert "tasks passed 4 and 2" in text and "the same outcome on 2 tasks" in text and "conventions followed 8 and 7 of 8" in text
    assert "identical diffs on 4 tasks" in text
    assert report.repeat_summary(tmp_path, "heldout", TAG, "none").startswith("No task has both")


def test_tool_call_ids_are_renumbered_in_order_and_pairs_survive():
    from agent_ablation.runner import renumber_call_ids

    transcript = [
        {"turn": 1, "role": "assistant", "text": "", "tool_calls": [{"id": "toolu_AbC123xYz", "name": "read_file", "arguments": {}}, {"id": "toolu_Qq9", "name": "list_files", "arguments": {}}]},
        {"turn": 1, "role": "tool", "results": [{"id": "toolu_AbC123xYz", "name": "read_file", "content": "a", "is_error": False}, {"id": "toolu_Qq9", "name": "list_files", "content": "b", "is_error": False}]},
        {"turn": 2, "role": "user", "text": "continue"},
    ]
    once = renumber_call_ids(transcript)
    assert [c["id"] for c in once[0]["tool_calls"]] == ["call_1", "call_2"]
    assert [r["id"] for r in once[1]["results"]] == ["call_1", "call_2"]
    assert renumber_call_ids(once) == once
    assert transcript[0]["tool_calls"][0]["id"] == "toolu_AbC123xYz"  # the input is not modified


def test_best_prose_and_the_enforcement_contrast(tmp_path):
    records = []
    for i in range(10):
        task = f"t{i}"
        records.append(make_record(task, "long", True, ("money", "tests"), broken=("money",) if i < 6 else ()))
        records.append(make_record(task, "short", True, ("money", "tests"), broken=("money",) if i < 2 else ()))
        records.append(make_record(task, "short_check", True, ("money", "tests"), broken=()))
    store(tmp_path, records)
    data = report.load_records(tmp_path, "heldout", TAG)
    assert report.best_prose(data) == ("short", [])
    text = report.prose_vs_enforcement(data)
    assert "short_check minus short" in text and "picked after seeing these results" in text
    assert report.best_prose({}) is None and report.prose_vs_enforcement({"short": data["short"]}) == "n/a"


def test_best_prose_ignores_a_partial_run_and_names_a_tie(tmp_path):
    records = []
    for i in range(10):
        task = f"t{i}"
        records.append(make_record(task, "short", True, ("money", "tests"), broken=()))
        records.append(make_record(task, "short_examples", True, ("money", "tests"), broken=()))
        records.append(make_record(task, "short_check", True, ("money", "tests"), broken=()))
        if i < 3:  # a partial run that scores 100% on an easier subset must not win
            records.append(make_record(task, "long", True, ("money", "tests"), broken=()))
    store(tmp_path, records)
    data = report.load_records(tmp_path, "heldout", TAG)
    assert report.best_prose(data) == ("short", ["short_examples"])
    text = report.prose_vs_enforcement(data)
    assert "a tie between `short` and `short_examples`" in text and "favours" not in text


def test_the_grid_states_how_many_tasks_each_row_ran(tmp_path):
    records = [make_record(f"t{i}", "short", True, ("tests",)) for i in range(4)] + [make_record("t0", "long", True, ("tests",))]
    store(tmp_path, records)
    grid = report.grid_table(report.load_records(tmp_path, "heldout", TAG), ("long", "short"))
    rows = {line.split("|")[1].strip(): line.split("|")[2].strip() for line in grid.splitlines()[2:]}
    assert rows == {"long": "1", "short": "4"}


def test_money_findings_are_split_into_naming_and_arithmetic(tmp_path):
    names = make_record("t0", "none", True, ("money", "tests"), broken=("money",))
    names["conventions"]["money"]["findings"] = ["[money] a.py:1: `total` names a money value without the _cents suffix"]
    both = make_record("t1", "none", True, ("money", "tests"), broken=("money",))
    both["conventions"]["money"]["findings"] = ["[money] a.py:1: `fee` names a money value without the _cents suffix", "[money] a.py:2: true division (/) in a statement"]
    fine = make_record("t2", "none", True, ("money", "tests"))
    elsewhere = make_record("t3", "none", True, ("tests",))
    store(tmp_path, [names, both, fine, elsewhere])
    empty = make_record("t4", "none", True, ("money", "tests"), broken=("money",))
    empty["conventions"]["money"]["findings"] = ["no change was delivered"]
    empty["delivered"] = False
    store(tmp_path, [empty])
    table = report.money_split(report.load_records(tmp_path, "heldout", TAG), ("none",))
    assert table.splitlines()[-1] == "| none | 4 | 3 | 1 | 1 | 1 |"  # a run that delivered nothing is neither naming nor arithmetic


def test_scrub_results_cleans_stored_records_once(tmp_path):
    from agent_ablation.runner import scrub_results

    home = "/" + "home" + "/someone/project"
    record = make_record("t", "none", True, ("tests",))
    record["transcript"] = [{"turn": 1, "role": "tool", "results": [{"id": "1", "name": "run_tests", "is_error": False, "content": f"see {home}/x.py"}]}]
    store(tmp_path, [record])
    assert scrub_results(tmp_path) == 1
    stored = next(tmp_path.rglob("t.json")).read_text()
    assert "<home>/project/x.py" in stored and "someone" not in stored
    assert scrub_results(tmp_path) == 0


def test_removal_points_flips_the_sign():
    from agent_ablation.stats import Interval

    assert report.removal_points(Interval(0.4, 0.1, 0.7, 10)) == "-40 pts [-70, -10]"
