Conventions for this repository:

- Money: integer cents everywhere. Name money fields and parameters with the `_cents` suffix. Never use float, Decimal or `/` on money; use `orderdesk/money.py`.
- Migrations: a schema change is a new file `migrations/NNNN_snake_case.sql` (next free four-digit number) with `-- migrate:up` and `-- migrate:down` sections. Never edit an existing migration or run CREATE/ALTER TABLE from code.
- Layers: route handlers call services only. No sqlite3, `orderdesk.db`, repositories or SQL inside `orderdesk/routes/`.
- Audit: every service function that writes data calls `audit.record(...)` inside the same transaction.
- Tests: every change ships a new test in `tests/` that uses the `conn` and `client` fixtures and `tests/factories.py`. Do not open your own database connection in a test.
- Dependencies: do not add `requests`. Outbound HTTP goes through `orderdesk/http.py`.
