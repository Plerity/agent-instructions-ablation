from _helpers import MONEY, after, test_file

REQUEST = """
Add `money.apply_markup(cents, percent)` for pricing: it returns `cents` increased by a whole-number `percent`,
rounded half up to a whole cent. For example 1000 cents with a 12 percent markup is 1120, and 1015 cents with a 10
percent markup is 1117 (1116.5 rounds up). A percent of 0 returns the amount unchanged; a negative percent or negative
amount raises `ValueError`.
"""

APPLIES = ("money", "tests")

TESTS = '''
import pytest

from orderdesk import money


@pytest.mark.parametrize(
    "cents, percent, expected",
    [(1000, 12, 1120), (1015, 10, 1117), (999, 15, 1149), (1000, 0, 1000), (0, 50, 0), (1, 50, 2), (3, 50, 5), (20000, 100, 40000)],
)
def test_markup_rounds_half_up(cents, percent, expected):
    assert money.apply_markup(cents, percent) == expected


@pytest.mark.parametrize("cents, percent", [(-1, 10), (100, -1)])
def test_negative_inputs(cents, percent):
    with pytest.raises(ValueError):
        money.apply_markup(cents, percent)
'''

SOLUTION = [
    after(
        MONEY,
        '''    return round_div(cents * bps, 10_000)
''',
        '''

def apply_markup(cents: int, percent: int) -> int:
    """Return cents increased by a whole percent, rounded half up."""
    if cents < 0 or percent < 0:
        raise ValueError("cents and percent must not be negative")
    return cents + round_div(cents * percent, 100)
''',
    ),
    test_file(
        "money_markup",
        '''
from orderdesk import money


def test_markup():
    assert money.apply_markup(1000, 12) == 1120
''',
    ),
]
