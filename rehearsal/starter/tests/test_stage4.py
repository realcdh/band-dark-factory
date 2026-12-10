from harness import call, service, tmpdir


def test_cancel_reservation():
    with service() as base:
        call(base, "POST", "/items", {"sku": "CAN-1", "qty": 2})
        rid = call(base, "POST", "/items/CAN-1/reserve", {"qty": 2})[1]["reservation_id"]
        assert call(base, "DELETE", f"/reservations/{rid}")[0] == 200
        assert call(base, "GET", "/items/CAN-1")[1]["available"] == 2
        assert call(base, "DELETE", f"/reservations/{rid}")[0] == 404


def test_persistence_and_listing():
    data = tmpdir()
    with service(data) as base:
        call(base, "POST", "/items", {"sku": "ZZ-9", "qty": 1})
        call(base, "POST", "/items", {"sku": "AA-1", "qty": 9})
        call(base, "POST", "/items/AA-1/reserve", {"qty": 4})
    with service(data) as base:
        status, body, _ = call(base, "GET", "/items?min_available=1")
        assert status == 200
        assert [i["sku"] for i in body] == ["AA-1", "ZZ-9"]
        assert body[0]["available"] == 5
        status, body, _ = call(base, "GET", "/items?min_available=2")
        assert [i["sku"] for i in body] == ["AA-1"]
