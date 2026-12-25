"""Puts the app together. Run with: uvicorn --factory naanum.web.app:production"""

import re
import secrets
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from naanum.budget import Budget, network_of
from naanum.config import Settings
from naanum.db import connect
from naanum.sarvam import Sarvam
from naanum.stories import StoryStore
from naanum.web import seeker
from naanum.web.errors import ApiError
from naanum.web.limits import BodyLimit

BROWSER_COOKIE = "naanum_browser"
MAX_BODY_BYTES = 5_000_000


def create_app(settings: Settings, client: Sarvam, conn: sqlite3.Connection) -> FastAPI:
    app = FastAPI(title="Naanum", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.client = client
    app.state.stories = StoryStore(conn, settings.data_dir)
    app.state.budget = Budget(conn, settings)
    app.include_router(seeker.router)

    @app.exception_handler(ApiError)
    async def plain_error(_: Request, error: ApiError):
        return JSONResponse({"code": error.code, "message": error.message}, error.status)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_: Request, error: RequestValidationError):
        # The usual reply repeats what was sent. Ours never does.
        return JSONResponse({"code": "invalid", "message": "That request wasn't complete."}, 422)

    @app.middleware("http")
    async def remember_browser(request: Request, call_next):
        browser = request.cookies.get(BROWSER_COOKIE, "")
        known = re.fullmatch(r"[\w-]{22}", browser)
        request.state.browser_id = browser if known else secrets.token_urlsafe(16)
        # Behind a host's proxy this is only right with uvicorn's --proxy-headers and --forwarded-allow-ips.
        request.state.network = network_of(request.client.host if request.client else None)
        reply = await call_next(request)
        if not known:
            reply.set_cookie(BROWSER_COOKIE, request.state.browser_id, max_age=60 * 60 * 24 * 90,
                             httponly=True, secure=True, samesite="lax")
        return reply

    app.add_middleware(BodyLimit, max_bytes=MAX_BODY_BYTES)  # added last, so it runs first
    return app


def production() -> FastAPI:
    settings = Settings.from_env()
    client = Sarvam(settings.sarvam_api_key)
    app = create_app(settings, client, connect(settings.data_dir))

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await client.close()

    app.router.lifespan_context = lifespan
    return app
