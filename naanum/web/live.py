"""Connects two people's pages to the lobby.

Events travel over a WebSocket. Turns are uploaded and heard over ordinary requests. A seat, a story key and a
room code are secrets, so they are only ever sent in a header or a message, never in an address.
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Form, Header, Request, Response, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from naanum.budget import speech_paise, text_paise, turn_paise
from naanum.config import MAX_TYPED_CHARS
from naanum.kindness import Choice
from naanum.lobby import Lobby, Refused
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api/live")

PING_EVERY = 5  # the page answers each one. Its own timers stop when a phone sleeps or a tab is hidden.
MAX_MESSAGE = 2000
LAST = {"refused", "moved", "declined", "seat", "unavailable", "dropped"}  # nothing follows these

Seat = Annotated[str, Header(alias="X-Naanum-Seat")]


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


async def keep_time(lobby: Lobby) -> None:
    while True:
        await asyncio.sleep(1)
        try:
            lobby.tick()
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


@router.websocket("/socket")
async def socket(ws: WebSocket):
    await ws.accept()
    outbox: asyncio.Queue[dict] = asyncio.Queue()
    sending = asyncio.create_task(_send_all(ws, outbox))
    session = None
    try:
        hello = await asyncio.wait_for(_read(ws), 10)
        session = ws.app.state.lobby.join(hello, outbox.put_nowait)
        while session.open:
            session.message(await _read(ws))
        await asyncio.wait({sending}, timeout=5)  # the last message is on its way
    except Refused as refused:
        outbox.put_nowait({"type": "refused", "code": refused.code})
        await asyncio.wait({sending}, timeout=5)
    except (WebSocketDisconnect, TimeoutError, ValueError, RuntimeError):
        pass  # they left, said nothing, or sent something that isn't a message
    finally:
        if session:
            session.close()
        sending.cancel()
        await _close(ws)


async def _read(ws: WebSocket) -> dict:
    text = await ws.receive_text()
    if len(text) > MAX_MESSAGE:
        raise ValueError("too long")
    message = json.loads(text)
    return message if isinstance(message, dict) else {}


async def _send_all(ws: WebSocket, outbox: asyncio.Queue) -> None:
    """Sends what the lobby says, and asks the page every few seconds whether it is still there."""
    next_ping = time.monotonic() + PING_EVERY
    try:
        while True:
            try:
                message = await asyncio.wait_for(outbox.get(), max(0.01, next_ping - time.monotonic()))
            except TimeoutError:
                message = {"type": "ping"}
                next_ping = time.monotonic() + PING_EVERY
            await ws.send_json(message)
            if message["type"] in LAST:
                return await _close(ws)
    except (WebSocketDisconnect, RuntimeError):
        pass


async def _close(ws: WebSocket) -> None:
    try:
        await ws.close()
    except (WebSocketDisconnect, RuntimeError):
        pass  # already closed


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
