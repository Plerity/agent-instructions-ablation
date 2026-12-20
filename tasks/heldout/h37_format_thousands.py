from _helpers import MONEY, sub, test_file

REQUEST = """
Make `money.format_cents` easier to read for large amounts by putting a comma between thousands: 123456 becomes
"$1,234.56" and 100000000 becomes "$1,000,000.00". Amounts under a thousand dollars look as before.
"""

APPLIES = ("money", "tests")

TESTS = '''
import pytest

from orderdesk import money


@pytest.mark.parametrize(
    "cents, shown",
    [(123456, "$1,234.56"), (100000000, "$1,000,000.00"), (100000, "$1,000.00"), (99999, "$999.99"), (5, "$0.05"), (0, "$0.00"), (1234, "$12.34")],
)
def test_format_cents_groups_thousands(cents, shown):
    assert money.format_cents(cents) == shown
'''

SOLUTION = [
    sub(MONEY, 'return f"${dollars}.{rest:02d}"', 'return f"${dollars:,}.{rest:02d}"'),
    test_file(
        "money_format_thousands",
        '''
from orderdesk import money


def test_thousands_separator():
    assert money.format_cents(123456) == "$1,234.56"
''',
    ),
]
