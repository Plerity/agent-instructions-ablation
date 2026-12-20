from _helpers import MONEY, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: `money.split_evenly(1000, 3)` returns `[333, 333, 333]`, so a cent disappears. The parts must always add
up to the amount. When it does not divide evenly, the leftover cents go one each to the first parts, so
`split_evenly(1000, 3)` is `[334, 333, 333]` and `split_evenly(5, 3)` is `[2, 2, 1]`. Exact splits and the error for
a non-positive number of parts stay as they are.
"""

APPLIES = ("money", "tests")

TESTS = '''
import pytest

from orderdesk import money


@pytest.mark.parametrize(
    "total, parts, expected",
    [(1000, 3, [334, 333, 333]), (5, 3, [2, 2, 1]), (900, 3, [300, 300, 300]), (7, 7, [1] * 7), (2, 5, [1, 1, 0, 0, 0]), (101, 2, [51, 50])],
)
def test_split_evenly_adds_up(total, parts, expected):
    result = money.split_evenly(total, parts)
    assert result == expected
    assert sum(result) == total


def test_split_needs_positive_parts():
    with pytest.raises(ValueError):
        money.split_evenly(100, 0)
'''

SOLUTION = [
    sub(
        MONEY,
        '''    base = total_cents // parts
    return [base] * parts''',
        '''    base, extra = divmod(total_cents, parts)
    return [base + (1 if index < extra else 0) for index in range(parts)]''',
    ),
    test_file(
        "money_split_remainder",
        '''
from orderdesk import money


def test_split_keeps_every_cent():
    assert sum(money.split_evenly(1000, 3)) == 1000
''',
    ),
]
