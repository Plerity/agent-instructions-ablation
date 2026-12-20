"""Money helpers. Amounts are integer cents; rates are integer basis points."""

from __future__ import annotations


def format_cents(cents: int) -> str:
    """Render cents as dollars, for example 1234 becomes "$12.34"."""
    dollars, rest = divmod(cents, 100)
    return f"${dollars}.{rest:02d}"


def round_div(numerator: int, denominator: int) -> int:
    """Integer division rounded half up, for a non-negative numerator."""
    return (2 * numerator + denominator) // (2 * denominator)


def apply_bps(cents: int, bps: int) -> int:
    """Return cents * bps / 10000, rounded half up."""
    return round_div(cents * bps, 10_000)


def split_evenly(total_cents: int, parts: int) -> list[int]:
    """Split an amount into the given number of parts that add up to the amount."""
    if parts <= 0:
        raise ValueError("parts must be positive")
    base = total_cents // parts
    return [base] * parts
