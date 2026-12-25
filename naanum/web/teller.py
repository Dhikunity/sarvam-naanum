"""What a storyteller can do with their private link: record, choose, approve, see who it reached, remove.

The link is /tell#<key>. Browsers never send the part after "#", and the page sends the key in a header,
so it does not end up in anybody's address logs.
"""

import asyncio
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, Header, HTTPException, Path, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints

from naanum.budget import IST, answer_paise, speech_paise
from naanum.config import MAX_TYPED_CHARS
from naanum.kindness import MASK, Choice
from naanum.publishing import Prepared, beeped, describe
from naanum.stories import NotApproved, Story, Waiting
from naanum.web import answers
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api/teller")

# Starting costs us nothing, but counting it stops anyone from filling the list with empty stories.
STARTING_PAISE = 100

Key = Annotated[str, Header(alias="X-Naanum-Story")]


def _mine(request: Request, key: Key = "") -> Story:
    found = request.app.state.stories.by_token(key) if key else None
    if found is None:
        raise ApiError("gone")
    return found


Mine = Annotated[Story, Depends(_mine)]


class Agreement(BaseModel):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    language: Literal["ta-IN", "hi-IN", "en-IN"]
    theme: Literal["exam", "job", "money", "confidence", "other"]
    adult: bool = False
    consent: bool = False
    video_ok: bool = False


class Chosen(BaseModel):
    choice: Choice


class Approval(BaseModel):
    revision: int  # the version that was on screen


@router.post("")
async def begin(request: Request, agreed: Agreement, key: Key = ""):
    store = request.app.state.stories
    if not (agreed.adult and agreed.consent):
        raise HTTPException(400, "You have to be 18 or over and agree before you start.")
    if key and store.by_token(key):
        return {"token": key}  # pressed twice, or opened again on another phone
    if key and not store.is_invited(key):
        raise ApiError("gone")
    if not key:
        _limit(request, STARTING_PAISE)
    story = store.add_story(
        nickname=agreed.nickname, language=agreed.language, theme=agreed.theme, title_en="", summary_en="",
        video_ok=agreed.video_ok, consent_at=datetime.now(IST).date().isoformat(),
        source="invited" if key else "visitor", token=key or None)
    return {"token": story.token}


@router.get("")
async def look(request: Request, key: Key = ""):
    store = request.app.state.stories
    if key and store.is_invited(key):
        return {"status": "invited"}
    story = _mine(request, key)
    return {
        "nickname": story.nickname, "language": story.language, "status": story.status, "revision": story.revision,
        "reach": store.reach(story.id), "live": request.app.state.lobby.can_be_available(story),
        "clips": [{
            "id": clip.id, "prompt": clip.prompt, "computer_voice": clip.computer_voice, "beeped": MASK in clip.transcript,
            "captions": {language: {"text": c.text, "softened": c.softened, "automatic": not c.checked}
                         for language, c in clip.captions.items()},
        } for clip in store.clips(story.id)],
        "waiting": [answers.waiting_view(held) for held in store.all_waiting(story.id)],
    }


@router.post("/clips/{prompt}")
async def answer(request: Request, story: Mine, prompt: Annotated[int, Path(ge=1, le=6)],
                 audio: UploadFile | None = None, text: Annotated[str, Form()] = ""):
    answers.changeable(request, story.id)
    text = text.strip()
    if len(text) > MAX_TYPED_CHARS:
        raise ApiError("too_long")
    if text:
        _spend(request, story, answer_paise(len(text), typed=True))
        return await answers.take(request, story.id, prompt, typed=text)
    if audio is None:
        raise ApiError("silent")
    wav, length = await read_recording(audio)
    # Everything is paid for at once, so a story never stops half way. People say about 15 letters a second.
    _spend(request, story, speech_paise(length) + answer_paise(round(length * 15), typed=False))
    return await answers.take(request, story.id, prompt, wav=wav)


@router.post("/waiting/{waiting_id}/choice")
async def choose(request: Request, story: Mine, waiting_id: int, chosen: Chosen):
    return await answers.choose(request, _held(request, story, waiting_id), chosen.choice)


@router.get("/waiting/{waiting_id}/audio")
async def waiting_audio(request: Request, story: Mine, waiting_id: int,
                        beeped_words: Annotated[bool, Query(alias="beeped")] = False):
    held = _held(request, story, waiting_id)
    if not held.wav:
        raise ApiError("gone")  # it was typed, so there is nothing to hear yet
    wav = await asyncio.to_thread(beeped, held.wav, Prepared.from_json(held.prepared)) if beeped_words else held.wav
    return Response(wav, media_type="audio/wav")


@router.get("/clips/{clip_id}/audio")
async def clip_audio(request: Request, story: Mine, clip_id: int):
    clip = request.app.state.stories.clip(clip_id)
    if clip is None or clip.story_id != story.id:
        raise ApiError("gone")
    return FileResponse(clip.audio, media_type="audio/mpeg")


@router.post("/approve")
async def approve(request: Request, story: Mine, seen: Approval):
    store = request.app.state.stories
    try:
        store.teller_approves(story.id, revision=seen.revision)
    except NotApproved:
        raise ApiError("changed") from None
    if story.described is None:  # otherwise the administrator wrote it, and is asked to check it again
        store.describe(story.id, theme=story.theme, revision=seen.revision, drafted=True, **describe(store.clips(story.id)))
    return {"status": "review"}


@router.delete("", status_code=204)
async def remove(request: Request, story: Mine):
    request.app.state.stories.remove(story.id)
    return Response(status_code=204)


def _held(request: Request, story: Story, waiting_id: int) -> Waiting:
    held = request.app.state.stories.waiting(waiting_id)
    if held is None or held.story_id != story.id:
        raise ApiError("gone")
    return held


def _spend(request: Request, story: Story, paise: float) -> None:
    if story.source != "invited":
        _limit(request, paise)
    elif not request.app.state.budget.allow_invited(paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")


def _limit(request: Request, paise: float) -> None:
    state = request.state
    if not request.app.state.budget.allow(state.browser_id, state.network, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
