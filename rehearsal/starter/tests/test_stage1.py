from harness import call, service


def test_health():
    with service() as base:
        status, body, _ = call(base, "GET", "/health")
        assert status == 200
        assert body == {"status": "ok"}


def test_unknown_path_is_json_404():
    with service() as base:
        status, body, ctype = call(base, "GET", "/nope")
        assert status == 404
        assert "application/json" in ctype
        assert isinstance(body, dict) and "error" in body
