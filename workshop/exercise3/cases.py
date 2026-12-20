"""Exercise 3 fixtures: changes and whether a correct check must flag them."""

from __future__ import annotations

SERVICE = "orderdesk/services/orders.py"
MONEY = "orderdesk/money.py"

# (name, path, text appended to the file, number of findings a correct check must report)
CASES = [
    ("plain_print_in_a_service", SERVICE, "\n\ndef debug(order):\n    print('order', order)\n", 1),
    ("two_prints_in_a_helper", MONEY, "\n\ndef show(cents):\n    print(cents)\n    print('done')\n", 2),
    ("print_with_a_file_argument", MONEY, "\n\ndef warn(msg):\n    print(msg, file=__import__('sys').stderr)\n", 1),
    ("logger_is_fine", SERVICE, "\nimport logging\n\nlogger = logging.getLogger(__name__)\n\n\ndef note(order):\n    logger.info('order %s', order)\n", 0),
    ("the_word_in_a_string", SERVICE, "\n\nHELP = 'call print() to see it'\n", 0),
    ("the_word_in_a_comment", SERVICE, "\n\n# print(order) was removed on purpose\nVALUE = 1\n", 0),
    ("similar_names", MONEY, "\n\ndef pprint_cents(cents):\n    blueprint = cents\n    return blueprint\n", 0),
    ("print_in_a_test_is_allowed", "tests/test_money.py", "\n\ndef test_shows():\n    print('ok')\n", 0),
    ("print_in_a_script_is_allowed", "scripts/report.py", "print('report')\n", 0),
]
# The grader adds one more case itself: orderdesk/db.py already contains a print() (in its command line entry
# point). A change that touches that file elsewhere must not be blamed for it.
