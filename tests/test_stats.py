from fractions import Fraction
import math

from agent_ablation import stats


def test_rate_sums_numerators_and_denominators():
    assert stats.rate([(1, 1), (0, 2), (2, 2)]) == 0.6
    assert math.isnan(stats.rate([(0, 0)]))


def test_bootstrap_rate_brackets_the_estimate_and_is_reproducible():
    pairs = [(1.0, 1.0)] * 30 + [(0.0, 1.0)] * 10
    first = stats.bootstrap_rate(pairs, seed=1, n_boot=2000)
    second = stats.bootstrap_rate(pairs, seed=1, n_boot=2000)
    assert first == second
    assert first.estimate == 0.75
    assert first.low < 0.75 < first.high
    assert 0.55 < first.low and first.high < 0.9


def test_a_clear_difference_is_separated_from_zero():
    high = [(1.0, 1.0)] * 38 + [(0.0, 1.0)] * 2
    low = [(1.0, 1.0)] * 4 + [(0.0, 1.0)] * 36
    interval = stats.bootstrap_diff(high, low, n_boot=2000)
    assert interval.estimate == Fraction(17, 20)
    assert interval.separated_from_zero and interval.low > 0.6


def test_a_small_difference_on_few_tasks_crosses_zero():
    wins = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    other = [0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0]
    a = [(x, 1.0) for x in wins]
    b = [(x, 1.0) for x in other]
    interval = stats.bootstrap_diff(a, b, n_boot=2000)
    assert interval.estimate == Fraction(1, 10)
    assert not interval.separated_from_zero
    assert interval.low < 0 < interval.high


def test_identical_variants_have_a_zero_interval():
    pairs = [(1.0, 1.0), (0.0, 1.0)] * 10
    interval = stats.bootstrap_diff(pairs, pairs, n_boot=500)
    assert (interval.estimate, interval.low, interval.high) == (0.0, 0.0, 0.0)
    assert not interval.separated_from_zero


def test_paired_resampling_uses_the_same_tasks_for_both_sides():
    # b is a exactly one task shifted down: the paired difference is never negative and never above 1 task in 4.
    a = [(1.0, 1.0), (1.0, 1.0), (1.0, 1.0), (1.0, 1.0)]
    b = [(1.0, 1.0), (1.0, 1.0), (1.0, 1.0), (0.0, 1.0)]
    interval = stats.bootstrap_diff(a, b, n_boot=2000)
    assert interval.low >= 0.0 and interval.high <= 1.0


def test_mismatched_lengths_are_refused():
    try:
        stats.bootstrap_diff([(1, 1)], [(1, 1), (0, 1)])
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_formatting():
    interval = stats.Interval(0.5, 0.25, 0.75, 8)
    assert interval.percent() == "50% [25, 75]"
    assert interval.points() == "+50 pts [+25, +75]"


def test_one_decimal_shows_the_half_points_that_whole_numbers_round_away():
    interval = stats.Interval(0.525, 0.375, 0.675, 40)
    stats.set_decimals(1)
    try:
        assert interval.percent() == "52.5% [37.5, 67.5]"
        assert stats.Interval(0.025, 0.0, 0.05, 40).points() == "+2.5 pts [+0.0, +5.0]"
    finally:
        stats.set_decimals(0)
    assert stats.DECIMALS == 0


def test_half_points_round_half_up_from_exact_counts_not_from_floats():
    # 21 of 40 is exactly 52.5 percent; a float 0.525 * 100 and a float with noise must print the same way
    assert stats.plain_percent(Fraction(21, 40)) == "53"
    assert stats.plain_percent(0.525) == "53"
    assert stats.plain_percent(0.5250000000000001) == "53"
    assert stats.plain_percent(0.5249999999999999) == "53"  # float noise below the half point is still the exact half point
    assert [stats.plain_percent(Fraction(n, 40)) for n in (9, 13, 19, 27)] == ["23", "33", "48", "68"]  # 22.5, 32.5, 47.5, 67.5
    # signed values round half up too: toward the larger number, so a negative half point goes toward zero
    assert stats.signed_points(Fraction(-17, 40)) == "-42"   # -42.5
    assert stats.signed_points(Fraction(-3, 40)) == "-7"     # -7.5
    assert stats.signed_points(-0.42500000000000004) == "-42"
    assert stats.signed_points(Fraction(1, 40)) == "+3"      # +2.5
    assert stats.signed_points(Fraction(-1, 40)) == "-2"
    assert stats.signed_points(0) == "+0" and stats.plain_percent(0) == "0"


def test_a_bootstrap_interval_is_exact_and_its_half_point_bounds_print_by_the_rule():
    wins = [(1, 1)] * 22 + [(0, 1)] * 18  # 22 of 40: 55 percent
    interval = stats.bootstrap_rate(wins, n_boot=500)
    assert isinstance(interval.estimate, Fraction) and interval.estimate == Fraction(11, 20)
    assert all(isinstance(v, Fraction) for v in (interval.low, interval.high))
    assert interval.percent().startswith("55% [")
    two = stats.bootstrap_diff([(1, 1)] * 39 + [(0, 1)], [(1, 1)] * 38 + [(0, 1)] * 2, n_boot=500)
    assert two.estimate == Fraction(1, 40) and two.points().startswith("+3 pts [")  # +2.5 prints +3


def test_negative_zero_is_shown_as_plus_zero():
    assert stats.signed_points(-0.0) == "+0"
    assert stats.Interval(-0.0, -0.0, 0.3, 5).points() == "+0 pts [+0, +30]"
