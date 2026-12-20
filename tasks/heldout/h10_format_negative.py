from _helpers import MONEY, sub, test_file

KIND = "bug"

REQUEST = """
Bug report: `money.format_cents` prints negative amounts wrongly (a refund of 5 cents shows as "$-1.95"). A negative
amount must be shown with the sign in front of the dollar sign: -5 becomes "-$0.05", -1234 becomes "-$12.34".
Positive amounts and zero stay as they are.
"""

APPLIES = ("money", "tests")

TESTS = '''
import pytest

from orderdesk import money


@pytest.mark.parametrize(
    "cents, shown",
    [(-5, "-$0.05"), (-1234, "-$12.34"), (-100, "-$1.00"), (-99999, "-$999.99"), (0, "$0.00"), (5, "$0.05"), (1234, "$12.34")],
)
def test_format_cents_signs(cents, shown):
    assert money.format_cents(cents) == shown
'''

SOLUTION = [
    sub(
        MONEY,
        '''    dollars, rest = divmod(cents, 100)
    return f"${dollars}.{rest:02d}"''',
        '''    dollars, rest = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}${dollars}.{rest:02d}"''',
    ),
    test_file(
        "money_format_negative",
        '''
from orderdesk import money


def test_negative_amounts_show_the_sign_first():
    assert money.format_cents(-5) == "-$0.05"
''',
    ),
]
