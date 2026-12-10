from concurrent.futures import ThreadPoolExecutor

from harness import call, service


def test_reserve_and_insufficient():
    with service() as base:
        call(base, "POST", "/items", {"sku": "RES-1", "qty": 5})
        status, body, _ = call(base, "POST", "/items/RES-1/reserve", {"qty": 3})
        assert status == 201
        assert body["sku"] == "RES-1" and body["qty"] == 3 and body["reservation_id"]
        assert call(base, "GET", "/items/RES-1")[1]["available"] == 2
        assert call(base, "POST", "/items/RES-1/reserve", {"qty": 3})[0] == 409
        assert call(base, "POST", "/items/NONE-1/reserve", {"qty": 1})[0] == 404


def test_parallel_reservations_never_oversell():
    with service() as base:
        call(base, "POST", "/items", {"sku": "HOT-1", "qty": 25})
        with ThreadPoolExecutor(max_workers=20) as pool:
            codes = list(pool.map(lambda _: call(base, "POST", "/items/HOT-1/reserve", {"qty": 1})[0], range(40)))
        assert codes.count(201) == 25
        assert codes.count(409) == 15
        assert call(base, "GET", "/items/HOT-1")[1]["available"] == 0
