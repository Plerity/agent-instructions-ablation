"""Turn stored run records into the tables in the README: grids, differences with intervals, leave-one-out."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

from .checks import CONVENTIONS
from .guidance import LOO_VARIANTS, MAIN_VARIANTS
from .stats import Interval, Pair, bootstrap_diff, bootstrap_rate, exact_rate, plain_percent, signed_points

METRICS = ("success", "adherence") + CONVENTIONS
CONTRASTS = (
    ("long", "none"),
    ("short", "none"),
    ("short_examples", "none"),
    ("short_check", "none"),
    ("short", "long"),
    ("short_examples", "short"),
    ("short_check", "short"),
)
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")  # the "tokens" column sums all four
BRACKET_NOTE = (
    "Brackets are 95% bootstrap intervals over tasks. `[100, 100]` or `[0, 0]` means every task agreed, not certainty "
    "(40 of 40 would still leave an exact lower bound near 91%). Percentages come from exact counts and are rounded half up."
)
PRICE_NOTE = "token counts are exact (from the API); dollar figures use assumed list prices and are an estimate"


def load_records(
    results_dir: Path, split: str, model_tag: str, seeds: tuple[int, ...] | None = (0,)
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """{variant: {task_id: [record per seed]}} for one model. By default only seed 0 (the primary run); None means every seed."""
    out: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    base = results_dir / split / model_tag
    if not base.is_dir():
        return {}
    for path in sorted(base.glob("*/*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if seeds is None or record["seed"] in seeds:
            out[record["variant"]][record["task"]].append(record)
    return {v: dict(t) for v, t in out.items()}


def repeat_summary(results_dir: Path, split: str, model_tag: str, variant: str, first: int = 0, second: int = 1) -> str:
    """How much a rerun of the same variant differs: pass/fail agreement, identical diffs, conventions followed."""
    data = load_records(results_dir, split, model_tag, seeds=(first, second))
    tasks = sorted(t for t, rs in data.get(variant, {}).items() if {r["seed"] for r in rs} == {first, second})
    if not tasks:
        return f"No task has both seed {first} and seed {second} for {variant}.\n"
    by_seed = {s: {t: next(r for r in data[variant][t] if r["seed"] == s) for t in tasks} for s in (first, second)}

    def followed(seed: int) -> tuple[int, int]:
        pairs = [c for r in by_seed[seed].values() for c in r["conventions"].values() if c["applies"]]
        return sum(1 for c in pairs if c["passed"]), len(pairs)

    passed = {s: sum(1 for r in by_seed[s].values() if r["tests"]["success"]) for s in (first, second)}
    same = sum(1 for t in tasks if by_seed[first][t]["tests"]["success"] == by_seed[second][t]["tests"]["success"])
    identical = sum(1 for t in tasks if by_seed[first][t]["diff"] == by_seed[second][t]["diff"])
    a, b = followed(first), followed(second)
    return (
        f"{variant}, seed {first} against seed {second}, {len(tasks)} tasks: tasks passed {passed[first]} and {passed[second]} "
        f"(the same outcome on {same} tasks); conventions followed {a[0]} and {b[0]} of {a[1]}; identical diffs on {identical} tasks.\n"
    )


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def task_pair(records: list[dict[str, Any]], metric: str) -> Pair:
    """(numerator, denominator) of one task for one metric, averaged over its seeds."""
    if metric == "success":
        return (_mean([1.0 if r["tests"]["success"] else 0.0 for r in records]), 1.0)
    names = CONVENTIONS if metric == "adherence" else (metric,)
    nums: list[float] = []
    dens: list[float] = []
    for r in records:
        applicable = [r["conventions"][c] for c in names if r["conventions"][c]["applies"]]
        nums.append(float(sum(1 for c in applicable if c["passed"])))
        dens.append(float(len(applicable)))
    return (_mean(nums), _mean(dens))


def aligned(
    data: dict[str, dict[str, list[dict[str, Any]]]], variant_a: str, variant_b: str, metric: str
) -> tuple[list[Pair], list[Pair]] | None:
    if variant_a not in data or variant_b not in data:
        return None
    tasks = sorted(set(data[variant_a]) & set(data[variant_b]))
    pairs_a = [task_pair(data[variant_a][t], metric) for t in tasks]
    pairs_b = [task_pair(data[variant_b][t], metric) for t in tasks]
    keep = [i for i in range(len(tasks)) if pairs_a[i][1] > 0 and pairs_b[i][1] > 0]
    if not keep:
        return None
    return [pairs_a[i] for i in keep], [pairs_b[i] for i in keep]


def cell(data: dict[str, dict[str, list[dict[str, Any]]]], variant: str, metric: str) -> Interval | None:
    if variant not in data:
        return None
    pairs = [p for p in (task_pair(r, metric) for r in data[variant].values()) if p[1] > 0]
    return bootstrap_rate(pairs) if pairs else None


def mean_usage(data: dict[str, dict[str, list[dict[str, Any]]]], variant: str) -> dict[str, float]:
    records = [r for rs in data[variant].values() for r in rs]
    return {
        "turns": _mean([float(r["turns"]) for r in records]),
        "tokens": _mean([float(sum(r["usage"].get(k, 0) for k in USAGE_KEYS)) for r in records]),
        "output_tokens": _mean([float(r["usage"]["output_tokens"]) for r in records]),
        "rejections": _mean([float(r.get("check_rejections", 0)) for r in records]),
        "runs": float(len(records)),
        "tasks": float(len(data[variant])),
    }


def _fmt(interval: Interval | None) -> str:
    return "n/a" if interval is None else interval.percent()


def verdict(interval: Interval) -> str:
    """Plain wording for a difference: separated from zero, identical on every task, or not separated."""
    if interval.separated_from_zero:
        return "interval excludes 0"
    if interval.estimate == interval.low == interval.high == 0:
        return "no difference on any task"
    return "interval includes 0"


def grid_table(data: dict[str, dict[str, list[dict[str, Any]]]], variants: tuple[str, ...]) -> str:
    header = "| variant | tasks run | tasks passed | all conventions | " + " | ".join(CONVENTIONS) + " | turns | tokens |"
    lines = [header, "|" + "---|" * (len(CONVENTIONS) + 6)]
    for variant in variants:
        if variant not in data:
            continue
        usage = mean_usage(data, variant)
        row = [variant, f"{len(data[variant])}", _fmt(cell(data, variant, "success")), _fmt(cell(data, variant, "adherence"))]
        row += [_fmt(cell(data, variant, c)) for c in CONVENTIONS]
        row += [f"{usage['turns']:.1f}", f"{usage['tokens']:,.0f}"]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def narrow_grid_table(data: dict[str, dict[str, list[dict[str, Any]]]], variants: tuple[str, ...]) -> str:
    """A grid that fits a terminal: tasks passed, conventions followed, the tests line, mean turns."""
    lines = ["| variant | tasks passed | conventions followed | new test added | turns |", "|---|---|---|---|---|"]
    for variant in variants:
        if variant not in data:
            continue
        usage = mean_usage(data, variant)
        row = [variant, _fmt(cell(data, variant, "success")), _fmt(cell(data, variant, "adherence")), _fmt(cell(data, variant, "tests")), f"{usage['turns']:.1f}"]
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def contrast_table(data: dict[str, dict[str, list[dict[str, Any]]]], contrasts: tuple[tuple[str, str], ...] = CONTRASTS) -> str:
    lines = ["| contrast | metric | difference [95% interval] | reading |", "|---|---|---|---|"]
    for a, b in contrasts:
        for metric in METRICS:
            pair = aligned(data, a, b, metric)
            if pair is None:
                continue
            interval = bootstrap_diff(pair[0], pair[1])
            lines.append(f"| {a} minus {b} | {metric} ({interval.n_tasks} tasks) | {interval.points()} | {verdict(interval)} |")
    return "\n".join(lines)


PROSE_VARIANTS = ("long", "short", "short_examples")


def best_prose(data: dict[str, dict[str, list[dict[str, Any]]]]) -> tuple[str, list[str]] | None:
    """The written-only variant with the highest overall adherence, and the others that tie with it.

    Only variants run on every task are considered, so a partial run cannot win by covering easier tasks. Ties
    resolve to the first listed. The choice is made after seeing the results.
    """
    full = max((len(data[v]) for v in PROSE_VARIANTS if v in data), default=0)
    cells = [(cell(data, v, "adherence"), v) for v in PROSE_VARIANTS if v in data and len(data[v]) == full]
    scored = [(c.estimate, v) for c, v in cells if c is not None]
    if not scored:
        return None
    top = max(estimate for estimate, _ in scored)
    winners = [v for estimate, v in scored if estimate == top]
    return winners[0], winners[1:]


def prose_vs_enforcement(data: dict[str, dict[str, list[dict[str, Any]]]]) -> str:
    chosen = best_prose(data)
    if chosen is None or "short_check" not in data:
        return "n/a"
    best, tied = chosen
    if tied:
        note = f"Best written-only variant here: a tie between `{best}` and {', '.join(f'`{v}`' for v in tied)}; `{best}` is used."
    else:
        note = f"Best written-only variant here: `{best}`, picked after seeing these results, which favours the written side slightly."
    return note + "\n\n" + contrast_table(data, (("short_check", best),))


def money_split(data: dict[str, dict[str, list[dict[str, Any]]]], variants: tuple[str, ...] = MAIN_VARIANTS) -> str:
    """Money misses split into naming findings, arithmetic or type findings (float, Decimal, `/`, REAL columns), and runs
    that delivered no change (which count as missing every convention they offered but broke none)."""
    lines = [
        "| variant | runs offering money | runs with a money finding | naming only | with arithmetic or type | no change delivered |",
        "|---|---|---|---|---|---|",
    ]

    def is_naming(finding: str) -> bool:
        return "suffix" in finding or "does not end in _cents" in finding

    for variant in variants:
        if variant not in data:
            continue
        offered = [r for rs in data[variant].values() for r in rs if r["conventions"]["money"]["applies"]]
        failing = [r for r in offered if not r["conventions"]["money"]["passed"]]
        empty = [r for r in failing if not r.get("delivered", True)]
        arithmetic = [
            r for r in failing if r.get("delivered", True) and any(not is_naming(f) for f in r["conventions"]["money"]["findings"])
        ]
        naming = len(failing) - len(arithmetic) - len(empty)
        lines.append(f"| {variant} | {len(offered)} | {len(failing)} | {naming} | {len(arithmetic)} | {len(empty)} |")
    return "\n".join(lines)


def loo_rows(data: dict[str, dict[str, list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for convention in CONVENTIONS:
        variant = f"short_minus_{convention}"
        own = aligned(data, "short", variant, convention)
        if own is None:
            continue
        own_interval = bootstrap_diff(own[0], own[1])
        spill = aligned(data, "short", variant, "adherence")
        # adherence on the other five conventions, with the removed one left out of both sides
        other_a: list[Pair] = []
        other_b: list[Pair] = []
        for task in sorted(set(data["short"]) & set(data[variant])):
            a_pairs = _pair_without(data["short"][task], convention)
            b_pairs = _pair_without(data[variant][task], convention)
            if a_pairs[1] > 0 and b_pairs[1] > 0:
                other_a.append(a_pairs)
                other_b.append(b_pairs)
        other_interval = bootstrap_diff(other_a, other_b) if other_a and spill else None
        rows.append(
            {
                "convention": convention,
                "with_line": exact_rate(own[0]),
                "without_line": exact_rate(own[1]),
                "own": own_interval,
                "others": other_interval,
            }
        )
    return rows


def _pair_without(records: list[dict[str, Any]], skipped: str) -> Pair:
    nums, dens = [], []
    for r in records:
        applicable = [c for name, c in r["conventions"].items() if name != skipped and c["applies"]]
        nums.append(float(sum(1 for c in applicable if c["passed"])))
        dens.append(float(len(applicable)))
    return (_mean(nums), _mean(dens))


def loo_table(data: dict[str, dict[str, list[dict[str, Any]]]]) -> str:
    lines = [
        "| line removed | that convention, line kept | line removed | change when the line is removed [95% interval] | reading | the other five conventions, change [95% interval] |",
        "|---|---|---|---|---|---|",
    ]
    for row in loo_rows(data):
        own: Interval = row["own"]
        others: Interval | None = row["others"]
        spill = "n/a" if others is None else removal_points(others)
        lines.append(
            f"| {row['convention']} | {plain_percent(row['with_line'])}% | {plain_percent(row['without_line'])}% | "
            f"{removal_points(own)} | {verdict(own)} | {spill} |"
        )
    return "\n".join(lines)


def removal_points(interval: Interval) -> str:
    """The interval is for (line kept minus line removed); show it as the change caused by removing the line."""
    return f"{signed_points(-interval.estimate)} pts [{signed_points(-interval.high)}, {signed_points(-interval.low)}]"


def outcomes_table(data: dict[str, dict[str, list[dict[str, Any]]]], variants: tuple[str, ...] = MAIN_VARIANTS + LOO_VARIANTS) -> str:
    """How runs ended, and how often green tests hid a broken convention (the case the checks exist to see)."""
    lines = [
        "| variant | runs | finished | turn limit | other stop | tests green, a convention broken | no change delivered | mean pre-edit rejections |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for variant in variants:
        if variant not in data:
            continue
        records = [r for rs in data[variant].values() for r in rs]
        finished = sum(1 for r in records if r["stop_reason"] == "finish")
        limit = sum(1 for r in records if r["stop_reason"] == "turn_limit")
        hidden = sum(
            1 for r in records if r["tests"]["success"] and any(c["applies"] and not c["passed"] for c in r["conventions"].values())
        )
        empty = sum(1 for r in records if not r.get("delivered", True))
        rejections = _mean([float(r.get("check_rejections", 0)) for r in records])
        lines.append(
            f"| {variant} | {len(records)} | {finished} | {limit} | {len(records) - finished - limit} | {hidden} | {empty} | {rejections:.1f} |"
        )
    return "\n".join(lines)


def run_window(data: dict[str, dict[str, list[dict[str, Any]]]]) -> tuple[str, str]:
    stamps = sorted(r["finished_at"] for v in data.values() for rs in v.values() for r in rs)
    return (stamps[0][:10], stamps[-1][:10]) if stamps else ("", "")


def spend_summary(data: dict[str, dict[str, list[dict[str, Any]]]]) -> dict[str, int]:
    totals = {"input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0, "runs": 0}
    for variants in data.values():
        for records in variants.values():
            for r in records:
                totals["runs"] += 1
                for key in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"):
                    totals[key] += r["usage"].get(key, 0)
    return totals


def compact(results_dir: Path, split: str, model_tag: str) -> str:
    """The headline grid only: one model, the main variants, with the model ids and the run window."""
    data = load_records(results_dir, split, model_tag)
    if not data:
        return f"No records under {results_dir / split / model_tag}.\n"
    first, last = run_window(data)
    models = sorted({r["model"] for v in data.values() for rs in v.values() for r in rs})
    counts = {v: len(data[v]) for v in MAIN_VARIANTS if v in data}
    sizes = ", ".join(f"{v}: {n} tasks" for v, n in counts.items())
    return f"{', '.join(models)}, {first} to {last} ({sizes})\n\n{grid_table(data, MAIN_VARIANTS)}\n\n{BRACKET_NOTE}\n"


def render(results_dir: Path, split: str, model_tag: str) -> str:
    data = load_records(results_dir, split, model_tag)
    if not data:
        return f"No records under {results_dir / split / model_tag}.\n"
    first, last = run_window(data)
    models = sorted({r["model"] for v in data.values() for rs in v.values() for r in rs})
    seeds = sorted({r["seed"] for v in data.values() for rs in v.values() for r in rs})
    tasks = sorted({t for v in data.values() for t in v})
    parts = [
        f"## {model_tag} on the {split} tasks",
        "",
        f"Model: {', '.join(models)}. Runs {first} to {last}. {len(tasks)} tasks, seeds {seeds}.",
        "",
        "### Grid",
        "",
        BRACKET_NOTE,
        "",
        grid_table(data, MAIN_VARIANTS),
        "",
        "### How runs ended",
        "",
        outcomes_table(data),
        "",
        "### Money findings: naming against arithmetic",
        "",
        money_split(data),
        "",
        "### Differences",
        "",
        contrast_table(data),
        "",
        "### Enforcement against the best written-only variant",
        "",
        prose_vs_enforcement(data),
    ]
    if any(v in data for v in LOO_VARIANTS):
        parts += ["", "### Leave-one-out", "", loo_table(data)]
    return "\n".join(parts) + "\n"
