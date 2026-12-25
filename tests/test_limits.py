import pytest

from naanum.web import app as web_app
from naanum.web.limits import BodyLimit, visitor_address


async def run(headers, chunk=b"x" * 40, chunks=100):
    """Sends a request to an app that reads everything, and reports how much was accepted."""
    read, sent = [], []

    async def app(scope, receive, send):
        while (await receive()).get("more_body"):
            pass
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def receive():
        read.append(1)
        return {"type": "http.request", "body": chunk, "more_body": len(read) < chunks}

    async def send(message):
        sent.append(message)

    await BodyLimit(app, 100)({"type": "http", "headers": headers}, receive, send)
    return len(read), sent[0]["status"], len([m for m in sent if m["type"] == "http.response.start"])


async def test_declared_size_is_refused_before_reading_anything():
    assert await run([(b"content-length", b"101")]) == (0, 413, 1)


async def test_undeclared_size_stops_at_the_limit():
    assert await run([]) == (3, 413, 1)


async def test_a_false_small_size_does_not_help():
    assert await run([(b"content-length", b"5")]) == (3, 413, 1)


async def test_small_requests_pass():
    assert await run([], chunks=2) == (2, 200, 1)


@pytest.mark.parametrize("hops,forwarded,expected", [
    (0, ["9.9.9.9"], "10.0.0.1"),  # no proxy, so the header is only a claim
    (1, ["9.9.9.9, 203.0.113.7"], "203.0.113.7"),  # the visitor made up the first one
    (2, ["9.9.9.9, 203.0.113.7, 10.1.1.1"], "203.0.113.7"),
    (1, ["9.9.9.9", "203.0.113.7"], "203.0.113.7"),  # the header sent twice
    (2, ["203.0.113.7"], None),  # fewer proxies than promised, so trust nobody
    (1, [], None),
])
def test_visitor_address_ignores_what_visitors_claim(hops, forwarded, expected):
    assert visitor_address("10.0.0.1", forwarded, hops) == expected


def test_app_does_not_start_online_without_knowing_its_proxy(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PROXY_HOPS", raising=False)
    with pytest.raises(SystemExit, match="PROXY_HOPS"):
        web_app.production()


def test_app_does_not_start_online_with_a_weak_admin_password(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PROXY_HOPS", "1")
    monkeypatch.setenv("ADMIN_PASSWORD", "naanum")
    with pytest.raises(SystemExit, match="ADMIN_PASSWORD"):
        web_app.production()
