# orderdesk

A small order service: customers, orders with line items, refunds, a few reports. FastAPI routes call
services, services call repositories, repositories talk to SQLite.

Run the tests with `python -m pytest -q` from this folder. Schema lives in `migrations/`.
