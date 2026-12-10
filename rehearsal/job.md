# Rehearsal job — stock reservation service

This is a practice job written by us to rehearse the factory before the real task is revealed.
It is task detail, so it lives here and in the room, never in a mandate.

Build an HTTP JSON service in Python using only the standard library. It starts with
`python3 -m app` from the repository root, listens on `127.0.0.1` at the port in the `PORT`
environment variable, and keeps its data in a file inside `DATA_DIR` when that variable is set
(in memory otherwise). Every response body is JSON, errors included: `{"error": "<reason>"}`.

The tests in `tests/` are the acceptance tests. Do not edit them.

Stages (write them into `stages.txt` as `<id> | <goal> | <command>`):

1. `GET /health` returns `{"status": "ok"}`; unknown paths return a JSON 404.
   Command: `python3 -m pytest -q tests/test_stage1.py`
2. Items. `POST /items` with `{"sku", "qty"}` creates an item and returns 201 with
   `{"sku", "qty", "reserved", "available"}`. `sku` matches `^[A-Z0-9-]{3,20}$`; `qty` is an
   integer ≥ 0; anything else is 400. A second create of the same sku is 409.
   `GET /items/<sku>` returns the item or 404.
   Command: `python3 -m pytest -q tests/test_stage2.py`
3. Reservations. `POST /items/<sku>/reserve` with `{"qty"}` (integer ≥ 1) returns 201 with
   `{"reservation_id", "sku", "qty"}` and lowers `available`. Not enough stock is 409; unknown sku
   is 404. Parallel requests must never oversell.
   Command: `python3 -m pytest -q tests/test_stage3.py`
4. `DELETE /reservations/<id>` releases stock (200; unknown or already released is 404).
   `GET /items` lists items sorted by sku, with optional `?min_available=N`. Items and
   reservations survive a restart when `DATA_DIR` is set.
   Command: `python3 -m pytest -q tests/test_stage4.py`

Readiness for the clean-start check: port open, process alive after 30 seconds.
Start command: `python3 -m app` with `PORT=8080`.
