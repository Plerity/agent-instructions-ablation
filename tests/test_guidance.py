import pytest

from agent_ablation import guidance
from agent_ablation.checks import CONVENTIONS
from agent_ablation.loop import BASE_SYSTEM, ENFORCED_NOTE, build_system


def test_none_is_empty_and_the_others_are_not():
    assert guidance.guidance_text("none") == ""
    for variant in ("long", "short", "short_examples", "short_check"):
        assert guidance.guidance_text(variant).strip()


def test_short_has_one_line_per_convention():
    short = guidance.guidance_text("short")
    bullets = [line for line in short.splitlines() if line.startswith("- ")]
    assert len(bullets) == len(CONVENTIONS) == 6


def test_short_check_has_the_same_words_as_short():
    assert guidance.guidance_text("short_check") == guidance.guidance_text("short")
    assert guidance.is_enforced("short_check") and not guidance.is_enforced("short")


def test_examples_variant_is_short_plus_examples():
    text = guidance.guidance_text("short_examples")
    assert text.startswith(guidance.guidance_text("short"))
    assert "Worked examples" in text


@pytest.mark.parametrize("convention", CONVENTIONS)
def test_leave_one_out_removes_exactly_that_line(convention):
    short = guidance.guidance_text("short").splitlines()
    reduced = guidance.guidance_text(f"short_minus_{convention}").splitlines()
    removed = [line for line in short if line not in reduced]
    assert len(removed) == 1 and removed[0].startswith(guidance.LINE_LABELS[convention])
    assert len(reduced) == len(short) - 1


def test_every_variant_is_known_and_unknown_is_refused():
    for variant in guidance.ALL_VARIANTS:
        guidance.guidance_text(variant)
    with pytest.raises(ValueError):
        guidance.guidance_text("nope")
    assert guidance.removed_convention("short_minus_audit") == "audit"
    assert guidance.removed_convention("short") is None


def test_long_file_names_every_convention():
    long = guidance.guidance_text("long").lower()
    for needle in ("_cents", "migrations/", "audit.record", "never touches the database", "requests", "fixtures"):
        assert needle in long


def test_system_prompt_assembly():
    assert build_system("") == BASE_SYSTEM
    with_rules = build_system("- a rule\n", enforced=True)
    assert with_rules.startswith(BASE_SYSTEM) and ENFORCED_NOTE in with_rules and with_rules.endswith("- a rule")
