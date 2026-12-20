from tests.factories import make_customer, make_order


def test_create_and_fetch_order(client, conn):
    customer = make_customer(conn)
    response = client.post(
        "/orders",
        json={"customer_id": customer["id"], "items": [{"sku": "A", "quantity": 1, "unit_price_cents": 1000}]},
    )
    assert response.status_code == 201
    order_id = response.json()["id"]
    fetched = client.get(f"/orders/{order_id}")
    assert fetched.status_code == 200
    assert fetched.json()["total_cents"] == 1083


def test_unknown_order_is_404(client):
    assert client.get("/orders/999").status_code == 404


def test_pay_then_ship(client, conn):
    order = make_order(conn)
    assert client.post(f"/orders/{order['id']}/pay").json()["status"] == "paid"
    assert client.post(f"/orders/{order['id']}/ship").json()["status"] == "shipped"


def test_ship_unpaid_is_409(client, conn):
    order = make_order(conn)
    assert client.post(f"/orders/{order['id']}/ship").status_code == 409


def test_refund_endpoint(client, conn):
    order = make_order(conn, status="paid")
    response = client.post(f"/orders/{order['id']}/refunds", json={"amount_cents": 500, "reason": "late"})
    assert response.status_code == 201
    assert client.get(f"/orders/{order['id']}/refunds").json()[0]["amount_cents"] == 500


def test_daily_revenue_report(client, conn):
    make_order(conn, status="paid")
    day = conn.execute("SELECT date(created_at) FROM orders").fetchone()[0]
    assert client.get("/reports/daily-revenue", params={"day": day}).json()["revenue_cents"] == 2706
