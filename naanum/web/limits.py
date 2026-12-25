"""Works out who is asking, and refuses oversized requests while they arrive."""

from fastapi.responses import JSONResponse

from naanum.web.errors import ApiError


def visitor_address(connected: str | None, forwarded: list[str], hops: int) -> str | None:
    """The visitor's address, believing only what the host's own proxies added to X-Forwarded-For.

    Each proxy adds one entry at the end. Anything before those was written by the visitor.
    """
    if hops == 0:
        return connected
    entries = [entry.strip() for header in forwarded for entry in header.split(",")]
    return entries[-hops] if len(entries) >= hops else None


class BodyLimit:
    def __init__(self, app, max_bytes: int):
        self._app = app
        self._max = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self._app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self._max:
            return await self._refuse(scope, receive, send)

        received, exceeded, started = 0, False, False

        async def counted_receive():
            nonlocal received, exceeded
            if exceeded:
                return {"type": "http.disconnect"}
            message = await receive()
            received += len(message.get("body", b""))
            if received > self._max:
                exceeded = True
                return {"type": "http.disconnect"}
            return message

        async def guarded_send(message):
            nonlocal started
            if exceeded and not started:
                return
            started = True
            await send(message)

        try:
            await self._app(scope, counted_receive, guarded_send)
        except Exception:
            if not exceeded:
                raise
        if exceeded and not started:
            await self._refuse(scope, receive, send)

    async def _refuse(self, scope, receive, send):
        error = ApiError("too_long")
        reply = JSONResponse(error.body(), error.status, {"Connection": "close"})
        await reply(scope, receive, send)
