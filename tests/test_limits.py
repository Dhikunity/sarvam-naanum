from naanum.web.limits import BodyLimit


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
