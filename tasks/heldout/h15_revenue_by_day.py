from _helpers import REPORTS_ROUTES, REPORTS_SERVICE, after, test_file

REQUEST = """
Add a revenue-by-day report. `reports.revenue_by_day(conn, start_day, end_day)` takes two `YYYY-MM-DD` days
(inclusive) and returns a list of `{"day": ..., "revenue_cents": ...}`, one entry for each day that has revenue,
oldest day first. Revenue means the totals of paid and shipped orders created that day. Expose it as
`GET /reports/revenue-by-day?start=...&end=...`, which returns that same list.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def _spread_orders(conn):
    first = make_order(conn, status="paid")
    second = make_order(conn, status="shipped")
    third = make_order(conn, status="paid")
    ignored = make_order(conn, status="cancelled")
    with conn:
        conn.execute("UPDATE orders SET created_at = '2026-03-01 10:00:00' WHERE id = ?", (first["id"],))
        conn.execute("UPDATE orders SET created_at = '2026-03-01 16:30:00' WHERE id = ?", (second["id"],))
        conn.execute("UPDATE orders SET created_at = '2026-03-03 09:00:00' WHERE id = ?", (third["id"],))
        conn.execute("UPDATE orders SET created_at = '2026-03-02 09:00:00' WHERE id = ?", (ignored["id"],))
    return first, second, third


def test_service_groups_by_day(conn):
    first, second, third = _spread_orders(conn)
    assert reports_service.revenue_by_day(conn, "2026-03-01", "2026-03-31") == [
        {"day": "2026-03-01", "revenue_cents": first["total_cents"] + second["total_cents"]},
        {"day": "2026-03-03", "revenue_cents": third["total_cents"]},
    ]


def test_service_range_is_inclusive_and_bounded(conn):
    _spread_orders(conn)
    days = [row["day"] for row in reports_service.revenue_by_day(conn, "2026-03-03", "2026-03-03")]
    assert days == ["2026-03-03"]
    assert reports_service.revenue_by_day(conn, "2026-04-01", "2026-04-30") == []


def test_route_returns_the_same_list(client, conn):
    first, second, third = _spread_orders(conn)
    body = client.get("/reports/revenue-by-day", params={"start": "2026-03-01", "end": "2026-03-02"}).json()
    assert body == [{"day": "2026-03-01", "revenue_cents": first["total_cents"] + second["total_cents"]}]
'''

SOLUTION = [
    after(
        REPORTS_SERVICE,
        "        (limit,),\n    )\n    return [dict(row) for row in rows]\n",
        '''

def revenue_by_day(conn: sqlite3.Connection, start_day: str, end_day: str) -> list[dict[str, Any]]:
    """Revenue of paid and shipped orders per creation day, for days start_day to end_day inclusive."""
    rows = conn.execute(
        "SELECT date(created_at) AS day, SUM(total_cents) AS revenue_cents FROM orders "
        "WHERE status IN ('paid', 'shipped') AND date(created_at) BETWEEN ? AND ? GROUP BY day ORDER BY day",
        (start_day, end_day),
    )
    return [dict(row) for row in rows]
''',
    ),
    after(
        REPORTS_ROUTES,
        "    return reports_service.top_customers(conn, limit)\n",
        '''

@router.get("/revenue-by-day")
def revenue_by_day(start: str, end: str, conn: Conn) -> list[dict[str, Any]]:
    return reports_service.revenue_by_day(conn, start, end)
''',
    ),
    test_file(
        "report_revenue_by_day",
        '''
from orderdesk.services import reports as reports_service
from tests.factories import make_order


def test_revenue_by_day(conn):
    order = make_order(conn, status="paid")
    day = conn.execute("SELECT date('now')").fetchone()[0]
    assert reports_service.revenue_by_day(conn, day, day) == [{"day": day, "revenue_cents": order["total_cents"]}]
''',
    ),
]
