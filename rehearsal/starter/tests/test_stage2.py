from harness import call, service


def test_create_and_get_item():
    with service() as base:
        status, body, _ = call(base, "POST", "/items", {"sku": "AB-100", "qty": 7})
        assert status == 201
        assert body == {"sku": "AB-100", "qty": 7, "reserved": 0, "available": 7}
        status, body, _ = call(base, "GET", "/items/AB-100")
        assert status == 200
        assert body["available"] == 7


def test_validation_duplicate_and_missing():
    with service() as base:
        assert call(base, "POST", "/items", {"sku": "x", "qty": 1})[0] == 400
        assert call(base, "POST", "/items", {"sku": "GOOD-1", "qty": -1})[0] == 400
        assert call(base, "POST", "/items", {"sku": "GOOD-1", "qty": 1})[0] == 201
        assert call(base, "POST", "/items", {"sku": "GOOD-1", "qty": 1})[0] == 409
        assert call(base, "GET", "/items/NOPE-9")[0] == 404
