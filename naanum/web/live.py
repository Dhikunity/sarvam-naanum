"""Connects two people's pages to the lobby.

Everything travels over ordinary requests, because some hosts allow nothing else. A page asks for what is new, and
asks again as soon as it is answered. A seat, a line, a story key and a room code are secrets, so they are only ever
sent in a header or a message, never in an address.
"""

import asyncio
import json
import logging
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Form, Header, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel

from naanum.budget import speech_paise, text_paise, turn_paise
from naanum.config import MAX_TYPED_CHARS
from naanum.kindness import Choice
from naanum.lobby import Lobby, Refused
from naanum.web.errors import ApiError
from naanum.web.lines import Line, Lines
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api/live")

HOLD = 5  # seconds an answer waits for news. Well under the lobby's SILENT_AFTER, because asking is how a page says it is there.
MAX_MESSAGE = 2000

Seat = Annotated[str, Header(alias="X-Naanum-Seat")]
OnLine = Annotated[str, Header(alias="X-Naanum-Line")]


class Room(BaseModel):
    code: str
    story: int


class Languages(BaseModel):
    language: str
    other: str


class Chosen(BaseModel):
    choice: Choice


class Report(BaseModel):
    reason: str


async def keep_time(lobby: Lobby, tidy: Callable[[], None] = lambda: None) -> None:
    while True:
        await asyncio.sleep(1)
        try:
            lobby.tick()
            tidy()
        except Exception:  # one failure must not stop every talk's time limit
            logging.getLogger("naanum").exception("Live talk timekeeping failed")


@router.get("")
async def what_is_on(request: Request):
    return {"both": _lobby(request).is_on}


@router.post("/available")
async def available(request: Request, room: Room):
    return {"available": _lobby(request).is_available(room.code, room.story)}


@router.post("/both")
async def both(request: Request, languages: Languages):
    if not _lobby(request).is_on:
        raise ApiError("not_available")
    if not request.app.state.budget.allow_start(request.state.network, "talk", datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    with _plainly():
        return _lobby(request).open_both(languages.language, languages.other)


@router.post("/turn")
async def turn(request: Request, seat: Seat = "", audio: UploadFile | None = None, text: Annotated[str, Form()] = ""):
    lobby, text = _lobby(request), text.strip()
    with _plainly():
        speaks = lobby.may_speak(seat)
    if len(text) > MAX_TYPED_CHARS:
        raise ApiError("too_long")
    if text:
        wav, cost = b"", turn_paise(len(text), speaks)
    elif audio is None:
        raise ApiError("silent")
    else:
        wav, length = await read_recording(audio)
        cost = speech_paise(length) + turn_paise(round(length * 15), speaks)  # people say about 15 letters a second
    with _plainly():
        return await lobby.speak(seat, wav=wav, typed=text, pay=lambda: _spend_on(request, seat, cost),
                                 pay_more=lambda letters: _spend_on(request, seat, text_paise(letters)))


@router.post("/choice")
async def choose(request: Request, chosen: Chosen, seat: Seat = ""):
    with _plainly():
        return await _lobby(request).choose(seat, chosen.choice)


@router.post("/report", status_code=204)
async def report(request: Request, about: Report, seat: Seat = ""):
    with _plainly():
        _lobby(request).report(seat, about.reason)
    return Response(status_code=204)


@router.get("/audio/{turn_id}")
async def audio(request: Request, turn_id: int, seat: Seat = ""):
    with _plainly():
        return Response(_lobby(request).audio(seat, turn_id), media_type="audio/mpeg")


@router.post("/voice/{turn_id}")
async def voice(request: Request, turn_id: int, seat: Seat = ""):
    lobby = _lobby(request)
    with _plainly():
        made = await lobby.voice(seat, turn_id, pay=lambda letters: _spend_on(request, seat, text_paise(letters)))
        return Response(made, media_type="audio/mpeg")


@router.post("/join")
async def join(request: Request):
    """The first message says who this page is. The answer has its line, or says why there is none."""
    lines, (token, line) = _lines(request), _lines(request).open()
    try:
        line.session = _lobby(request).join(await _message(request), line.send)
    except Refused as refused:
        lines.drop(token)
        return {"line": None, "messages": [{"n": 1, "message": {"type": "refused", "code": refused.code}}]}
    except BaseException:
        lines.drop(token)
        raise
    return {"line": token, "messages": line.waiting()}


@router.get("/next")
async def news(request: Request, after: Annotated[int, Query(ge=0)] = 0, line: OnLine = ""):
    """What happened after that message. Waits a few seconds when nothing has. Asking also says that the page is still there."""
    mine = _line(request, line)
    mine.session.message({"type": "here"})
    return {"messages": await mine.after(after, HOLD)}


@router.post("/say", status_code=204)
async def say(request: Request, line: OnLine = ""):
    mine, message = _line(request, line), await _message(request)
    if message.get("type") == "bye":
        mine.session.close()
        _lines(request).drop(line)
    else:
        mine.session.message(message, there=False)  # only reading shows that, or messages could pile up for a page that never does
    return Response(status_code=204)


async def _message(request: Request) -> dict:
    text = await request.body()
    if len(text) > MAX_MESSAGE:
        raise ApiError("too_long")
    try:
        message = json.loads(text)
    except ValueError:
        message = None
    if not isinstance(message, dict):
        raise RequestValidationError([])
    return message


def _line(request: Request, token: str) -> Line:
    if (line := _lines(request).find(token)) is None:
        raise ApiError("over")
    return line


def _lines(request: Request) -> Lines:
    return request.app.state.lines


class _plainly:
    """Turns the lobby's refusals into the reasons the pages know."""

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if isinstance(error, Refused):
            raise ApiError("language" if error.code == "invalid" else error.code) from None
        return False


def _lobby(request: Request) -> Lobby:
    return request.app.state.lobby


def _spend_on(request: Request, seat: str, paise: float) -> None:
    """Trying both sides is public. Talks with a room code have a daily limit of their own."""
    talk = _lobby(request).whose_money(seat)
    if talk is None:
        _spend(request, paise)
    elif not request.app.state.budget.allow_live(talk, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")


def _spend(request: Request, paise: float) -> None:
    state = request.state
    if not request.app.state.budget.allow(state.browser_id, state.network, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
