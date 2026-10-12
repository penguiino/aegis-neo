import httpx
import pytest

from aegis_neo.nasa import get_feed


def test_get_feed_sends_parameters_and_returns_json(monkeypatch):
    expected = {"near_earth_objects": {"2026-10-07": []}}
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return expected

    def fake_get(url, *, params, timeout):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("aegis_neo.nasa.httpx.get", fake_get)

    result = get_feed("test-key", "2026-10-07", "2026-10-07")

    assert result == expected
    assert captured["url"].endswith("/feed")
    assert captured["params"] == {
        "start_date": "2026-10-07",
        "end_date": "2026-10-07",
        "api_key": "test-key",
    }
    assert captured["timeout"] == 30.0


def test_get_feed_propagates_http_errors(monkeypatch):
    def fake_get(*args, **kwargs):
        request = httpx.Request("GET", "https://api.nasa.gov/test")
        response = httpx.Response(429, request=request)
        response.raise_for_status()

    monkeypatch.setattr("aegis_neo.nasa.httpx.get", fake_get)

    with pytest.raises(httpx.HTTPStatusError):
        get_feed("test-key", "2026-10-07", "2026-10-07")
