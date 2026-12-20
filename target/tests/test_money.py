from orderdesk import money


def test_format_cents():
    assert money.format_cents(1234) == "$12.34"
    assert money.format_cents(5) == "$0.05"
    assert money.format_cents(0) == "$0.00"


def test_round_div_rounds_half_up():
    assert money.round_div(5, 2) == 3
    assert money.round_div(4, 3) == 1


def test_apply_bps():
    assert money.apply_bps(10_000, 825) == 825
    assert money.apply_bps(1_000, 825) == 83


def test_split_evenly_exact():
    assert money.split_evenly(900, 3) == [300, 300, 300]
