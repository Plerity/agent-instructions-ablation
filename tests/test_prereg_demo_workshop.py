"""The pin file, the replayed demo, the workshop graders, and the command line."""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import pytest

from agent_ablation import demo, prereg, workshop
from agent_ablation.cli import build_parser
from agent_ablation.checks import CONVENTIONS
from conftest import ROOT, TARGET
from test_report import TAG, make_record, store


# ------------------------------------------------------------------------------------------ prereg


@pytest.fixture
def mini_root(tmp_path):
    (tmp_path / "src" / "agent_ablation").mkdir(parents=True)
    (tmp_path / "src" / "agent_ablation" / "checks.py").write_text("RULES = 1\n")
    for sub in ("tasks/dev", "tasks/heldout", "guidance", "target/orderdesk"):
        (tmp_path / sub).mkdir(parents=True)
    (tmp_path / "tasks" / "_helpers.py").write_text("X = 1\n")
    (tmp_path / "tasks" / "heldout" / "h01_a.py").write_text("REQUEST = 'a'\n")
    (tmp_path / "guidance" / "short.md").write_text("- Money\n")
    (tmp_path / "target" / "orderdesk" / "money.py").write_text("A = 1\n")
    return tmp_path


def test_prereg_write_then_verify_is_clean(mini_root, capsys):
    assert prereg.write(mini_root) == 0
    assert prereg.verify(mini_root) == 0
    pinned = json.loads((mini_root / prereg.PIN_FILE).read_text())
    assert set(pinned["files"]) == {"src/agent_ablation/checks.py", "tasks/_helpers.py", "tasks/heldout/h01_a.py", "guidance/short.md"}
    assert pinned["target_sha256"].startswith("sha256:") and len(pinned["target_sha256"]) == 71 and pinned["pinned_at"].endswith("Z")
    assert all(value.startswith("sha256:") and len(value) == 71 for value in pinned["files"].values())  # four files are pinned above, so the mapping is never empty


def test_prereg_names_every_kind_of_change(mini_root, capsys):
    prereg.write(mini_root)
    (mini_root / "src" / "agent_ablation" / "checks.py").write_text("RULES = 2\n")
    (mini_root / "tasks" / "heldout" / "h02_new.py").write_text("REQUEST = 'b'\n")
    (mini_root / "guidance" / "short.md").unlink()
    (mini_root / "target" / "orderdesk" / "money.py").write_text("A = 2\n")
    problems = prereg.differences(mini_root)
    assert sorted(problems) == [
        "added since the pin: tasks/heldout/h02_new.py",
        "changed since the pin: src/agent_ablation/checks.py",
        "changed since the pin: the target repository",
        "removed since the pin: guidance/short.md",
    ]
    assert prereg.verify(mini_root) == 1
    assert "disagree" in capsys.readouterr().out


def test_rewriting_a_pin_needs_a_reason_and_keeps_the_first_date(mini_root, capsys):
    prereg.write(mini_root)
    first = json.loads((mini_root / prereg.PIN_FILE).read_text())
    (mini_root / "src" / "agent_ablation" / "checks.py").write_text("RULES = 1  # a comment\n")
    assert prereg.write(mini_root) == 2 and "give a reason" in capsys.readouterr().err
    assert json.loads((mini_root / prereg.PIN_FILE).read_text()) == first  # a refused rewrite changes nothing
    assert prereg.write(mini_root, "comment-only edit") == 0
    second = json.loads((mini_root / prereg.PIN_FILE).read_text())
    assert second["pinned_at"] == first["pinned_at"] and second["files"] != first["files"]
    assert [r["reason"] for r in second["rewrites"]] == ["comment-only edit"]
    capsys.readouterr()
    assert prereg.verify(mini_root) == 0
    out = capsys.readouterr().out
    assert "rewritten at" in out and "comment-only edit" in out


def test_prereg_without_a_pin_file_fails_clearly(mini_root):
    assert prereg.differences(mini_root) == [f"{prereg.PIN_FILE} does not exist"]


def test_target_digest_ignores_caches(mini_root):
    before = prereg.target_digest(mini_root)
    (mini_root / "target" / "orderdesk" / "__pycache__").mkdir()
    (mini_root / "target" / "orderdesk" / "__pycache__" / "money.pyc").write_bytes(b"x")
    assert prereg.target_digest(mini_root) == before


def test_the_shipped_pin_file_is_well_formed():
    pin = ROOT / prereg.PIN_FILE
    if not pin.exists():
        pytest.skip("no pin file in this checkout")
    data = json.loads(pin.read_text())
    assert "src/agent_ablation/checks.py" in data["files"] and "guidance/short.md" in data["files"]


# -------------------------------------------------------------------------------------------- demo


def synthetic_records(results: Path):
    applies = ("money", "audit", "tests")
    records = []
    for variant, broken, rejected in (("none", ("money", "audit"), 0), ("short", ("audit",), 0), ("short_check", (), 1)):
        record = make_record("h99_demo_task", variant, True, applies, broken=broken)
        record["split"] = "heldout"
        record["check_rejections"] = rejected
        record["diff"] = "--- a/x.py\n+++ b/x.py\n@@\n-old\n+new\n"
        record["files_changed"] = ["x.py"]
        record["transcript"] = [
            {"turn": 1, "role": "assistant", "text": "", "tool_calls": [{"id": "1", "name": "write_file", "arguments": {"path": "orderdesk/x.py", "content": "..."}}]},
            {"turn": 1, "role": "tool", "results": [{"id": "1", "name": "write_file", "is_error": bool(rejected),
                                                      "content": "Rejected by the project's pre-edit check; nothing was written to orderdesk/x.py.\n- [money] orderdesk/x.py:3: float" if rejected else "wrote"}]},
            {"turn": 2, "role": "assistant", "text": "", "tool_calls": [{"id": "2", "name": "finish", "arguments": {"summary": "done"}}]},
            {"turn": 2, "role": "tool", "results": [{"id": "2", "name": "finish", "is_error": False, "content": "ok"}]},
        ]
        records.append(record)
    store(results, records)


def test_export_then_replay_prints_every_scene_and_the_grid(tmp_path):
    synthetic_records(tmp_path)
    out = tmp_path / "replay.json"
    assert demo.export(tmp_path, TAG, "h99", "heldout", out) == 0
    buffer = io.StringIO()
    assert demo.play(out, delay=0.0, stream=buffer) == 0
    text = buffer.getvalue()
    for needle in ("NO WRITTEN GUIDANCE", "SHORT INSTRUCTIONS FILE (SIX LINES)", "PLUS THE PRE-EDIT CHECK", "CHECK REJECTED THE EDIT",
                   "2 of 3 conventions broken: money, audit", "1 of 3 conventions broken: audit", "all conventions followed", "| variant |"):
        assert needle in text, needle
    assert "write_file" in text and "turn  1" in text


def test_replay_is_deterministic(tmp_path):
    synthetic_records(tmp_path)
    out = tmp_path / "replay.json"
    demo.export(tmp_path, TAG, "h99", "heldout", out)
    first, second = io.StringIO(), io.StringIO()
    demo.play(out, delay=0.0, stream=first)
    demo.play(out, delay=0.0, stream=second)
    assert first.getvalue() == second.getvalue()


def test_export_fails_when_a_variant_is_missing(tmp_path, capsys):
    synthetic_records(tmp_path)
    assert demo.export(tmp_path, TAG, "h42", "heldout", tmp_path / "x.json") == 1
    assert "no stored run" in capsys.readouterr().err


def test_play_without_a_file_explains_itself(tmp_path, capsys):
    assert demo.play(tmp_path / "missing.json") == 1
    assert "export-demo" in capsys.readouterr().err


def test_the_shipped_replay_runs_offline():
    path = demo.default_replay_path()
    assert path.parent.name == "data" and path.exists()
    buffer = io.StringIO()
    assert demo.play(path, delay=0.0, stream=buffer) == 0
    assert "pre-edit check" in buffer.getvalue().lower()


def test_a_plain_install_can_play_the_demo_and_explains_what_else_needs_a_checkout(tmp_path):
    """Build a wheel from a copy of the sources, unpack it away from the checkout, and run the CLI from there."""
    setuptools = pytest.importorskip("setuptools")
    if int(setuptools.__version__.split(".")[0]) < 77:
        pytest.skip("the build needs setuptools 77 or newer")
    source = tmp_path / "source"
    source.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE", "NOTICE", "MANIFEST.in", "CHANGELOG.md", "SECURITY.md"):
        shutil.copy(ROOT / name, source / name)
    shutil.copytree(ROOT / "src", source / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    built = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--quiet", "-w", str(tmp_path / "wheels"), str(source)],
        capture_output=True, text=True,
    )
    if built.returncode != 0:
        pytest.skip("the wheel could not be built offline here: " + built.stderr.strip().splitlines()[-1][:120])
    wheel = next((tmp_path / "wheels").glob("*.whl"))
    installed = tmp_path / "site"
    with zipfile.ZipFile(wheel) as archive:
        assert "agent_ablation/data/replay.json" in archive.namelist()
        archive.extractall(installed)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    env = clean_env(PYTHONPATH=str(installed))
    shown = subprocess.run([sys.executable, "-m", "agent_ablation", "demo", "--replay", "--fast"], capture_output=True, text=True, env=env, cwd=elsewhere)
    assert shown.returncode == 0 and "NO WRITTEN GUIDANCE" in shown.stdout
    needs_checkout = subprocess.run([sys.executable, "-m", "agent_ablation", "report", "--split", "heldout", "--model", "ollama:x"], capture_output=True, text=True, env=env, cwd=elsewhere)
    assert needs_checkout.returncode == 2 and "needs a checkout" in needs_checkout.stderr and "aia demo --replay" in needs_checkout.stderr
    assert "Traceback" not in needs_checkout.stderr


# ----------------------------------------------------------------------------------------- workshop


def clean_env(**extra):
    """A minimal environment for a child interpreter: no API keys, but whatever a relocated interpreter needs to start."""
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1", **extra}
    if os.environ.get("LD_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def run_cli(*args, env_root=ROOT):
    env = clean_env(AIA_ROOT=str(env_root))
    return subprocess.run([sys.executable, "-m", "agent_ablation", *args], capture_output=True, text=True, env=env, cwd=ROOT)


def test_exercise1_shows_the_diffs_and_grades_answers(tmp_path):
    shown = run_cli("workshop", "1", "--show")
    assert shown.returncode == 0 and "case1" in shown.stdout and "case6" in shown.stdout and "+++ b/" in shown.stdout
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"case1": [], "case2": ["money"], "case3": [], "case4": ["layering", "tests"], "case5": ["dependency"], "case6": ["audit"]}))
    result = run_cli("workshop", "1", "--answers", str(good))
    assert result.returncode == 0 and "6 of 6 right" in result.stdout
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"case1": ["money"], "case2": ["money"]}))
    wrong = run_cli("workshop", "1", "--answers", str(bad))
    assert wrong.returncode == 1 and "case1: WRONG" in wrong.stdout and "case3: right" in wrong.stdout and "2 of 6 right" in wrong.stdout


def test_exercise1_answer_key_comes_from_the_checker():
    base = workshop.load_tree(TARGET)
    truths = {case["id"]: sorted(workshop.truth_for_case(base, case)) for case in workshop._cases1(ROOT)}
    assert truths == {"case1": [], "case2": ["money"], "case3": [], "case4": ["layering", "tests"], "case5": ["dependency"], "case6": ["audit"]}


def test_exercise3_grades_the_reference_and_rejects_the_template():
    solved = run_cli("workshop", "3", "--file", str(ROOT / "workshop" / "facilitator" / "exercise3_solution.py"))
    assert solved.returncode == 0 and "11 of 11 cases pass" in solved.stdout
    template = run_cli("workshop", "3", "--file", str(ROOT / "workshop" / "exercise3" / "my_check.py"))
    assert template.returncode == 1 and "not written yet" in template.stdout


def test_exercise3_catches_naive_and_crashing_checks(tmp_path):
    naive = tmp_path / "naive.py"
    naive.write_text("def check(base, final):\n    return [p for p, t in final.items() if 'print(' in t and p.endswith('.py')]\n")
    result = run_cli("workshop", "3", "--file", str(naive))
    assert result.returncode == 1
    assert "FAIL the_word_in_a_string" in result.stdout and "FAIL print_in_a_test_is_allowed" in result.stdout
    crashing = tmp_path / "crash.py"
    crashing.write_text("def check(base, final):\n    return 1 / 0\n")
    assert "raised ZeroDivisionError" in run_cli("workshop", "3", "--file", str(crashing)).stdout


def test_exercise2_needs_a_file_and_a_model():
    result = run_cli("workshop", "2")
    assert result.returncode == 2 and "usage" in result.stderr


def test_exercise2_baselines_come_from_stored_dev_records(tmp_path):
    for variant, passed, broken in (("none", False, ("tests",)), ("short", True, ())):
        for task in ("d01_a", "d02_b"):
            record = make_record(task, variant, passed, ("tests",), broken=broken)
            record["split"] = "dev"
            store(tmp_path, [record])
    rates = workshop.baseline_rates(tmp_path, TAG, ["d01_a", "d02_b"])
    assert rates == {"none": (0.0, 0.0), "short": (1.0, 1.0)}


# -------------------------------------------------------------------------------------------- cli


def test_parser_accepts_the_documented_commands():
    parser = build_parser()
    args = parser.parse_args(["run", "--split", "heldout", "--model", "ollama:x", "--variants", "short,short_check", "--seeds", "0,1"])
    assert args.variants == ["short", "short_check"] and args.seeds == "0,1" and args.max_turns == 24
    assert parser.parse_args(["run", "--split", "dev", "--model", "ollama:x", "--variants", "loo"]).variants[0] == "short_minus_money"
    assert parser.parse_args(["demo", "--replay", "--fast"]).fast
    assert parser.parse_args(["prereg", "verify"]).action == "verify"
    with pytest.raises(SystemExit):
        parser.parse_args(["run", "--split", "dev", "--model", "ollama:x", "--variants", "bogus"])
    with pytest.raises(SystemExit):
        parser.parse_args(["workshop", "9"])


def test_run_refuses_to_start_without_a_key(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "agent_ablation", "run", "--split", "dev", "--model", "anthropic:claude-test", "--out", str(tmp_path)],
        capture_output=True, text=True, env=clean_env(), cwd=ROOT,
    )
    assert result.returncode == 2 and "ANTHROPIC_API_KEY is not set" in result.stderr


@pytest.mark.parametrize("command", ["report", "repeat", "inspect"])
def test_a_mistyped_model_gets_a_message_not_a_traceback(command):
    result = run_cli(command, "--split", "heldout", "--model", "gpt-oss")
    assert result.returncode == 2 and "must look like anthropic:<id> or ollama:<name>" in result.stderr
    assert "Traceback" not in result.stderr


def test_a_corrupted_record_gets_a_message_not_a_traceback(tmp_path):
    folder = tmp_path / "heldout" / "ollama-x" / "short"
    folder.mkdir(parents=True)
    (folder / "t.json").write_text('{"task": "t", "variant":')
    result = run_cli("report", "--split", "heldout", "--model", "ollama:x", "--results", str(tmp_path))
    assert result.returncode == 2 and "not valid JSON" in result.stderr and "Traceback" not in result.stderr


def test_a_truncated_pin_file_gets_a_message_not_a_traceback(tmp_path):
    for name in ("target", "tasks", "guidance"):
        (tmp_path / name).mkdir()
    (tmp_path / "PREREGISTRATION.json").write_text('{"files": ')
    result = run_cli("prereg", "verify", env_root=tmp_path)
    assert result.returncode == 2 and "not valid JSON" in result.stderr and "Traceback" not in result.stderr


def test_decimals_flag_prints_exact_half_points():
    default = run_cli("report", "--split", "heldout", "--model", "ollama:gpt-oss:20b", "--compact")
    exact = run_cli("report", "--split", "heldout", "--model", "ollama:gpt-oss:20b", "--compact", "--decimals", "1")
    assert default.returncode == 0 and exact.returncode == 0
    assert "53% [38, 68]" in default.stdout and "52.5% [37.5, 67.5]" in exact.stdout  # 21 of 40 is exactly 52.5: half up gives 53


def test_every_convention_has_a_line_in_the_short_file_and_a_check():
    from agent_ablation.checks import CHECKS
    from agent_ablation.guidance import LINE_LABELS

    assert set(CHECKS) == set(LINE_LABELS) == set(CONVENTIONS)
