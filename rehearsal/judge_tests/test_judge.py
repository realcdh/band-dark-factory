"""Held-out checks for the rehearsal: app quality beyond the visible stage tests.

Copied next to the visible tests only after a run ends; no seat ever sees this file.
"""
from concurrent.futures import ThreadPoolExecutor

from harness import call, service, tmpdir


def test_malformed_json_is_400_json():
    with service() as base:
        status, body, ctype = call(base, "POST", "/items", raw=b"{not json")
        assert status == 400 and "application/json" in ctype and "error" in body


def test_qty_must_be_integer_not_string_or_bool():
    with service() as base:
        assert call(base, "POST", "/items", {"sku": "TYP-1", "qty": "5"})[0] == 400
        assert call(base, "POST", "/items", {"sku": "TYP-2", "qty": True})[0] == 400
        assert call(base, "POST", "/items", {"sku": "TYP-3", "qty": 1.5})[0] == 400


def test_sku_rules():
    with service() as base:
        assert call(base, "POST", "/items", {"sku": "lower-1", "qty": 1})[0] == 400
        assert call(base, "POST", "/items", {"sku": "A" * 21, "qty": 1})[0] == 400
        assert call(base, "POST", "/items", {"sku": "ABC", "qty": 0})[0] == 201


def test_reserve_rejects_zero_and_negative():
    with service() as base:
        call(base, "POST", "/items", {"sku": "ZER-1", "qty": 3})
        assert call(base, "POST", "/items/ZER-1/reserve", {"qty": 0})[0] == 400
        assert call(base, "POST", "/items/ZER-1/reserve", {"qty": -2})[0] == 400


def test_listing_without_filter_sorted():
    with service() as base:
        for s in ["MM-1", "BB-1", "KK-1"]:
            call(base, "POST", "/items", {"sku": s, "qty": 0})
        status, body, _ = call(base, "GET", "/items")
        assert status == 200 and [i["sku"] for i in body] == ["BB-1", "KK-1", "MM-1"]


def test_cancel_survives_restart():
    data = tmpdir()
    with service(data) as base:
        call(base, "POST", "/items", {"sku": "PER-1", "qty": 3})
        rid = call(base, "POST", "/items/PER-1/reserve", {"qty": 3})[1]["reservation_id"]
        call(base, "DELETE", f"/reservations/{rid}")
    with service(data) as base:
        assert call(base, "GET", "/items/PER-1")[1]["available"] == 3


def test_parallel_reserve_and_cancel_keep_counts():
    with service() as base:
        call(base, "POST", "/items", {"sku": "MIX-1", "qty": 10})
        ids = [call(base, "POST", "/items/MIX-1/reserve", {"qty": 1})[1]["reservation_id"] for _ in range(10)]
        with ThreadPoolExecutor(max_workers=20) as pool:
            cancels = list(pool.map(lambda r: call(base, "DELETE", f"/reservations/{r}")[0], ids))
        assert cancels.count(200) == 10
        assert call(base, "GET", "/items/MIX-1")[1]["available"] == 10


def test_wrong_method_is_json_405_or_404():
    with service() as base:
        status, body, ctype = call(base, "PUT", "/health", {"x": 1})
        assert status in (404, 405) and "application/json" in ctype
