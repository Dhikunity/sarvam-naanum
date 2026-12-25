"""Refuses oversized requests while they arrive, before anything is stored or read in full."""

from fastapi.responses import JSONResponse

from naanum.web.errors import ApiError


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
        reply = JSONResponse({"code": error.code, "message": error.message}, error.status, {"Connection": "close"})
        await reply(scope, receive, send)
