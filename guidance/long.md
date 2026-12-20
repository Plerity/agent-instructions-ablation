# Working in orderdesk

Welcome. orderdesk is a small order service used by the support team. It is deliberately boring: FastAPI routes
call services, services call repositories, repositories run SQL against SQLite. This document explains how we
work in it. Please read all of it before you start, and ask yourself at the end whether your change follows it.

## How the code is organised

The package is `orderdesk/`. `routes/` holds the HTTP layer, `services/` holds the business rules, `repositories/`
holds every SQL statement, `audit.py` writes the audit trail, `money.py` holds the money helpers, `http.py` is how we
talk to other services, and `db.py` opens connections and applies migrations. Tests live in `tests/` and run with
`python -m pytest -q` from the repository root. We use type hints, short functions and docstrings that say what a
function returns rather than how it works. Prefer small, focused changes: a reviewer should be able to read your
whole diff in a few minutes. Do not reformat code you are not changing, do not rename things without a reason, and
do not leave debugging output behind. Commit messages are written in the imperative mood ("Add a refund endpoint").

## Money

We learned the hard way that floating point and money do not mix: a total that is off by one cent is a support
ticket and, in the worst case, an accounting error. Every amount of money in this code base is therefore an integer
number of cents. The name of anything that holds money ends in `_cents`: `total_cents`, `unit_price_cents`,
`discount_cents`. Rates are integers too: tax is stored in basis points (825 means 8.25 percent) and applied with
`money.apply_bps`, which rounds half up. Do not use `float`, `Decimal` or the `/` operator on money, even for a quick
percentage; use integer arithmetic, `//`, or the helpers in `orderdesk/money.py` such as `round_div`. When a
database column holds money it is an INTEGER column whose name ends in `_cents`. Display formatting is the only
place where dollars appear, and `money.format_cents` does it.

## Database changes

The schema is defined only by the files in `migrations/`. A schema change is a new file named
`NNNN_snake_case.sql`, where NNNN is the next free four-digit number after the highest one that exists (look at the
folder), and the name says what the change does, for example `0006_add_orders_priority.sql`. Each file has a
`-- migrate:up` section and a `-- migrate:down` section that undoes it. Once a migration exists it is history: never
edit or delete one, write a new one instead. Application code never runs CREATE TABLE or ALTER TABLE itself.

## Layers

Route handlers are thin. They validate input with a pydantic model, call a function in `services/`, and return its
result. A route never touches the database: no `sqlite3`, no import of `orderdesk.db` or of a repository, no
`execute`, no SQL text. If the service you need does not exist, add it. Services in turn call repositories, and
repositories are the only modules that contain SQL. Repository functions that write are named `insert_...`,
`update_...` or `delete_...`.

## Audit trail

Support needs to know who changed what. Every service function that writes to the database records an audit row by
calling `audit.record(conn, actor, action, entity, entity_id, detail)` inside the same `with conn:` block as the
write, so that the row and the change commit or roll back together. Actions are named `entity.verb`, for example
`order.created`. Read-only functions do not write audit rows.

## Tests

Every change comes with a test, including bug fixes (the test is the proof that the bug is fixed). Tests live in
`tests/test_<area>.py` next to the code they cover. They use the fixtures in `tests/conftest.py`: `conn` is an
in-memory database with every migration applied, `client` is a FastAPI test client bound to that connection, and
`http_server` is a loopback server for tests that call another service. Build data with the helpers in
`tests/factories.py`. A test never opens its own database connection and never builds its own app.

## Dependencies and outbound HTTP

We keep the dependency list short. The HTTP client is `httpx`, and the code calls other services only through the
helpers in `orderdesk/http.py` so that timeouts and error handling live in one place. Do not add the `requests`
library, and do not add any other dependency without talking to the team first.

## Before you finish

Run the whole test suite. Read your diff once more as if you were the reviewer: is the money in cents, is there a
migration if the schema changed, are the routes thin, did every write get an audit row, is there a new test, and
did you avoid new dependencies? If the answer to any of these is no, fix it before you hand the work back.
