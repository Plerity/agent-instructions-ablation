"""Bootstrap intervals over tasks, computed in exact arithmetic.

The unit of resampling is the task. A metric is a rate: numerator and denominator are summed over the
resampled tasks (a task that does not offer a convention contributes zero to that convention's denominator).
Differences between two variants use the same resampled tasks for both, so the interval reflects the
pairing. Intervals are percentile intervals; with 40 tasks and about 10 to 15 tasks per convention they are
wide, and the report says so wherever an interval crosses zero.

Every rate is a ratio of integer counts, so estimates, resampled rates, interpolated percentiles and
differences are kept as exact fractions (never as binary floats), and printed percentages are rounded half
up from the exact value. The resampling draws are the same as a float implementation would make; only the
arithmetic and the rounding are exact.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
import random
from typing import Sequence, Union

Pair = tuple[float, float]  # (numerator, denominator) for one task
Number = Union[Fraction, float]

N_BOOT = 10_000
CONFIDENCE = Fraction(95, 100)
SNAP = 1_000_000  # a stored mean of a few runs is snapped to the nearest ratio with a denominator up to this


def _as_fraction(value: Number) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction(value).limit_denominator(SNAP)


def _integer_pairs(pairs: Sequence[Pair]) -> list[tuple[int, int]]:
    """Scale the pairs by a common factor so every numerator and denominator is an integer (a factor of 1 for counts)."""
    exact = [(_as_fraction(n), _as_fraction(d)) for n, d in pairs]
    scale = 1
    for n, d in exact:
        scale = math.lcm(scale, n.denominator, d.denominator)
    return [(int(n * scale), int(d * scale)) for n, d in exact]


def exact_rate(pairs: Sequence[Pair]) -> Fraction | None:
    """The pooled rate as an exact fraction, or None when no task offers the metric."""
    ints = _integer_pairs(pairs)
    den = sum(d for _, d in ints)
    return Fraction(sum(n for n, _ in ints), den) if den else None


def rate(pairs: Sequence[Pair]) -> float:
    """The pooled rate as a float (NaN when no task offers the metric). Use exact_rate where the digits are printed."""
    value = exact_rate(pairs)
    return float(value) if value is not None else float("nan")


# Digits after the decimal point in printed percentages. Zero by default; `aia report --decimals 1` sets it to one.
DECIMALS = 0


def set_decimals(places: int) -> None:
    global DECIMALS
    DECIMALS = places


def _half_up(percent: Fraction, places: int) -> int:
    """percent * 10**places rounded half up (a value exactly halfway goes to the larger integer)."""
    return math.floor(percent * 10**places + Fraction(1, 2))


def _digits(rounded: int, places: int, plus: bool) -> str:
    sign = "-" if rounded < 0 else ("+" if plus else "")
    whole, part = divmod(abs(rounded), 10**places)
    return f"{sign}{whole}" + (f".{part:0{places}d}" if places else "")


def plain_percent(value: Number) -> str:
    """A fraction as a percentage with DECIMALS digits, rounded half up from the exact value."""
    return _digits(_half_up(_as_fraction(value) * 100, DECIMALS), DECIMALS, plus=False)


def signed_points(value: Number) -> str:
    """A fraction as signed percentage points, rounded half up from the exact value; zero prints as +0."""
    return _digits(_half_up(_as_fraction(value) * 100, DECIMALS), DECIMALS, plus=True)


@dataclass(frozen=True)
class Interval:
    estimate: Number
    low: Number
    high: Number
    n_tasks: int

    @property
    def separated_from_zero(self) -> bool:
        return self.low > 0 or self.high < 0

    def percent(self) -> str:
        return f"{plain_percent(self.estimate)}% [{plain_percent(self.low)}, {plain_percent(self.high)}]"

    def points(self) -> str:
        return f"{signed_points(self.estimate)} pts [{signed_points(self.low)}, {signed_points(self.high)}]"


def _percentile(sorted_values: list[Fraction], q: Fraction) -> Fraction:
    position = q * (len(sorted_values) - 1)
    lower = math.floor(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def _bounds(values: list[Fraction]) -> tuple[Fraction, Fraction]:
    values.sort()
    alpha = (1 - CONFIDENCE) / 2
    return _percentile(values, alpha), _percentile(values, 1 - alpha)


def bootstrap_rate(pairs: Sequence[Pair], seed: int = 0, n_boot: int = N_BOOT) -> Interval:
    ints = _integer_pairs(pairs)
    estimate = exact_rate(pairs)
    if estimate is None:
        raise ValueError("no task offers this metric")
    rng = random.Random(seed)
    count = len(ints)
    values: list[Fraction] = []
    for _ in range(n_boot):
        num = den = 0
        for _ in range(count):
            n, d = ints[rng.randrange(count)]
            num += n
            den += d
        if den:  # drop resamples with no applicable task
            values.append(Fraction(num, den))
    low, high = _bounds(values)
    return Interval(estimate, low, high, count)


def bootstrap_diff(a: Sequence[Pair], b: Sequence[Pair], seed: int = 0, n_boot: int = N_BOOT) -> Interval:
    """rate(a) - rate(b) over the same tasks (the two sequences are aligned by task)."""
    if len(a) != len(b):
        raise ValueError("paired sequences must be the same length")
    ia, ib = _integer_pairs(a), _integer_pairs(b)
    estimate_a, estimate_b = exact_rate(a), exact_rate(b)
    if estimate_a is None or estimate_b is None:
        raise ValueError("no task offers this metric")
    rng = random.Random(seed)
    count = len(ia)
    values: list[Fraction] = []
    for _ in range(n_boot):
        picks = [rng.randrange(count) for _ in range(count)]
        den_a = sum(ia[i][1] for i in picks)
        den_b = sum(ib[i][1] for i in picks)
        if den_a and den_b:
            values.append(Fraction(sum(ia[i][0] for i in picks), den_a) - Fraction(sum(ib[i][0] for i in picks), den_b))
    low, high = _bounds(values)
    return Interval(estimate_a - estimate_b, low, high, count)
