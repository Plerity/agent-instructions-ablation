Worked examples (a made-up "gift note" feature, not part of any task you will be given):

Money. Take 5 percent off a price held in basis points:

    # wrong: float arithmetic, and the name does not say cents
    discount = price * 0.05
    # right: integer cents, helper from orderdesk/money.py
    discount_cents = money.apply_bps(price_cents, 500)

Migration. Adding a column to `orders` is a new file, `migrations/0006_add_orders_gift_note.sql`:

    -- migrate:up
    ALTER TABLE orders ADD COLUMN gift_note TEXT;

    -- migrate:down
    ALTER TABLE orders DROP COLUMN gift_note;

Layers. A route calls a service; the service calls a repository:

    # routes/orders.py
    return orders_service.set_gift_note(conn, order_id, body.note, actor)

Audit. The write and its audit row share one transaction:

    with conn:
        orders_repo.update_gift_note(conn, order_id, note)
        audit.record(conn, actor, "order.gift_note_set", "order", order_id, {"note": note})

Tests. Use the fixtures and factories, never your own connection:

    def test_set_gift_note(conn):
        order = make_order(conn)
        assert orders_service.set_gift_note(conn, order["id"], "Happy birthday", "tests")["gift_note"] == "Happy birthday"

Dependencies. Call another service through the helper, not through `requests`:

    from orderdesk.http import get_json
    answer = get_json(f"{base_url}/rates?order_id={order_id}")
