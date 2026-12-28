"""Puts the app together.

Run with: uvicorn --factory naanum.web.app:production --no-proxy-headers
The app reads the proxy header itself, using PROXY_HOPS, so uvicorn must not change the address first.
"""

import asyncio
import logging
import os
import re
import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from naanum.budget import Budget, network_of
from naanum.config import Settings
from naanum.db import connect
from naanum.keep import Keeper, NotKept
from naanum.lobby import Lobby
from naanum.notices import Notices
from naanum.progress import HEADER, Progress, Watched
from naanum.publishing import preload
from naanum.questions import QuestionStore
from naanum.sarvam import Sarvam
from naanum.stories import StoryStore
from naanum.stratus import opener
from naanum.web import admin, live, notices, seeker, teller
from naanum.web.errors import ApiError
from naanum.web.lines import Lines
from naanum.web.limits import BodyLimit, Guesses, visitor_address
from naanum.webpush import Post

BROWSER_COOKIE = "naanum_browser"
UPLOAD_SECONDS = 20  # a recording is small, so a slower upload has stalled
MAX_BODY_BYTES = 5_000_000
STATIC = Path(__file__).parent.parent / "static"

# Pages load nothing from other companies, so nobody else learns that someone opened Naanum.
_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'; object-src 'none'; "
                               # A storyteller's own recordings are fetched with their private key, then played from memory.
                               "media-src 'self' blob:",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def create_app(settings: Settings, client: Sarvam, conn: sqlite3.Connection, keeper: Keeper | None = None, post: Post | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ticking = asyncio.create_task(live.keep_time(app.state.lobby, app.state.lines.tidy))
        yield
        ticking.cancel()
        await app.state.notices.close()
        if keeper:
            await keeper.close()

    client, progress = Watched(client), Progress()
    app = FastAPI(title="Naanum", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.client = client
    app.state.stories = StoryStore(conn, settings.data_dir)
    app.state.questions = QuestionStore(conn, app.state.stories)
    app.state.budget = Budget(conn, settings)
    app.state.lobby = Lobby(client, app.state.stories, settings)
    app.state.lines = Lines()
    app.state.notices = Notices(conn, app.state.stories, post or Post(), changed=keeper.save_soon if keeper else lambda: None)
    app.state.samples_lock = asyncio.Lock()
    app.state.guesses = Guesses()
    app.state.finishing = set()  # waiting answers being turned into clips right now
    app.include_router(seeker.router)
    app.include_router(teller.router)
    app.include_router(notices.router)
    app.include_router(live.router)
    app.include_router(admin.door)
    app.include_router(admin.router)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    async def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/tell")
    async def tell():
        return FileResponse(STATIC / "teller.html")

    @app.get("/live")
    async def talk():
        return FileResponse(STATIC / "live.html")

    @app.get("/helper")
    async def helper():
        # The only page that may connect anywhere else: straight to Sarvam, for the talk with its Voice Agent.
        rules = _HEADERS["Content-Security-Policy"] + "; connect-src 'self' wss://*.sarvam.ai"
        return FileResponse(STATIC / "helper.html", headers={"Content-Security-Policy": rules})

    @app.get("/sign")
    async def in_signs():
        return FileResponse(STATIC / "sign.html")

    @app.get("/sign/check")
    async def check_signs():
        return FileResponse(STATIC / "check.html")

    @app.get("/both")
    async def both_sides():
        return FileResponse(STATIC / "both.html")

    @app.get("/sw.js")  # at the top, because a worker looks after only the pages below its own address
    async def worker():
        return FileResponse(STATIC / "sw.js", media_type="text/javascript")

    @app.get("/api/steps/{name}")
    async def steps(name: str):
        """How far a request has come, for the page that sent it."""
        return JSONResponse({"steps": progress.steps(name)}, headers={"Cache-Control": "no-store"})

    @app.exception_handler(ApiError)
    async def plain_error(_: Request, error: ApiError):
        return JSONResponse(error.body(), error.status)

    @app.exception_handler(RequestValidationError)
    async def bad_request(_: Request, error: RequestValidationError):
        # The usual reply repeats what was sent. Ours never does.
        return JSONResponse({"code": "invalid", "message": "That request wasn't complete."}, 422)

    @app.exception_handler(HTTPException)
    async def lost(request: Request, error: HTTPException):
        if error.status_code == 404 and not request.url.path.startswith(("/api", "/admin", "/static")):
            return FileResponse(STATIC / "lost.html", 404)
        return await http_exception_handler(request, error)

    async def kept(request: Request, call_next):
        """Answers once everything is here, and after a change only once the change is kept."""
        if keeper is None or not request.url.path.startswith(("/api", "/admin")) or request.url.path.startswith("/api/steps"):
            return await call_next(request)
        if request.url.path in ("/api/live/next", "/api/live/say"):  # asked for every few seconds, and only about talks held in memory
            reply = await call_next(request)
            if keeper.changed:
                keeper.save_soon()
            return reply
        writing = request.method not in ("GET", "HEAD")
        try:
            if writing:  # read first, so that a slow upload is never a change in progress
                try:
                    async with asyncio.timeout(UPLOAD_SECONDS):
                        await request.body()
                except (TimeoutError, ClientDisconnect):
                    raise NotKept from None
            copy = await keeper.ready(request.headers, writing=writing)
            try:
                reply = await call_next(request)
            finally:
                if writing:
                    keeper.done()
            if writing:
                await keeper.save(copy)
            elif keeper.changed:
                keeper.save_soon()
            return reply
        except NotKept:
            return await plain_error(request, ApiError("unavailable"))

    @app.middleware("http")
    async def remember_browser(request: Request, call_next):
        browser = request.cookies.get(BROWSER_COOKIE, "")
        known = re.fullmatch(r"[\w-]{22}", browser)
        request.state.browser_id = browser if known else secrets.token_urlsafe(16)
        connected = request.client.host if request.client else None
        forwarded = request.headers.getlist("x-forwarded-for")
        request.state.network = network_of(visitor_address(connected, forwarded, settings.proxy_hops or 0))
        with progress.follow(request.headers.get(HEADER, "")):
            reply = await kept(request, call_next)
        for name, value in _HEADERS.items():
            reply.headers.setdefault(name, value)
        reply.headers.setdefault("Cache-Control", "no-store" if request.url.path.startswith(("/admin", "/api/teller", "/api/live")) else "no-cache")
        if not known or request.url.path == "/":  # opening the app again keeps someone's timeline for longer
            reply.set_cookie(BROWSER_COOKIE, request.state.browser_id, max_age=60 * 60 * 24 * 90,
                             httponly=True, secure=True, samesite="lax")
        return reply

    app.add_middleware(BodyLimit, max_bytes=MAX_BODY_BYTES)  # added last, so it runs first
    return app


async def clear_old_recordings(stories: StoryStore, questions: QuestionStore) -> None:
    """Nobody's unfinished recording is kept for more than about a day, and no unanswered question for more than a month."""
    while True:
        clear_old_recordings_once(stories, questions)
        await asyncio.sleep(60 * 60)


def clear_old_recordings_once(stories: StoryStore, questions: QuestionStore) -> None:
    for clear in (stories.clear_unfinished, questions.clear_old):
        try:
            clear(datetime.now(timezone.utc))
        except Exception:  # one failure must not stop everything after it from being cleared
            logging.getLogger("naanum").exception("Clearing old recordings failed")


def fill(stories: StoryStore) -> None:
    """A sample that can't be added must never keep people from the real voices."""
    try:
        preload(stories, admin.SAMPLES)
    except Exception as error:
        logging.getLogger("naanum").error("adding the samples did not work: %s", type(error).__name__)


def production() -> FastAPI:
    settings = Settings.from_env()
    if settings.proxy_hops is None:
        raise SystemExit("Set PROXY_HOPS: 0 on your own computer, usually 1 on a host. See .env.example.")
    if settings.admin_password is not None and len(settings.admin_password) < 12:
        raise SystemExit("ADMIN_PASSWORD must be at least 12 characters. Anyone on the internet can try to guess it.")
    if any(len(code) < 12 for code in settings.room_codes):
        raise SystemExit("Every code in ROOM_CODES must be at least 12 characters, so nobody can guess one.")
    if os.environ.get("X_ZOHO_CATALYST_LISTEN_PORT") and not settings.bucket:
        raise SystemExit("Set BUCKET to the name of your Stratus bucket. Without it Catalyst deletes every voice after a few minutes.")
    client, conn = Sarvam(settings.sarvam_api_key), connect(settings.data_dir)

    def arrived():  # everything that was kept is here again
        clear_old_recordings_once(app.state.stories, app.state.questions)
        fill(app.state.stories)

    keeper = Keeper(conn, settings.data_dir, opener(settings.bucket),
                    after=arrived) if settings.bucket else None
    app = create_app(settings, client, conn, keeper)
    if keeper is None:
        fill(app.state.stories)

    keep_time = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        cleaning = asyncio.create_task(clear_old_recordings(app.state.stories, app.state.questions))
        async with keep_time(app):
            yield
        cleaning.cancel()
        await client.close()

    app.router.lifespan_context = lifespan
    return app
