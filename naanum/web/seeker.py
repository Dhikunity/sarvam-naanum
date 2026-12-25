"""What someone looking for a story can do: speak, share, listen and ask."""

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from naanum.audio import BadAudio, seconds, to_wav
from naanum.budget import speech_paise, text_paise
from naanum.config import LANGUAGES, MAX_SECONDS, MAX_TYPED_CHARS
from naanum.matching import match_clip, match_story
from naanum.safety import SafetyUnavailable, is_danger
from naanum.sarvam import SarvamError
from naanum.stories import Clip, Feeling, Story
from naanum.web.errors import ApiError

router = APIRouter(prefix="/api")

MAX_UPLOAD_BYTES = 5_000_000


class Message(BaseModel):
    text: str
    language: str
    safe_once: bool = False  # "I'm safe, continue", for this message only


class FeelingAnswer(BaseModel):
    answer: Feeling


@router.post("/hear")
async def hear(request: Request, audio: UploadFile):
    data = await audio.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise ApiError("too_long")
    try:
        wav = await asyncio.to_thread(to_wav, data)
    except BadAudio:
        raise ApiError("silent") from None
    length = seconds(wav)
    if length < 0.5:
        raise ApiError("silent")
    if length > MAX_SECONDS:
        raise ApiError("too_long")
    _spend(request, speech_paise(length))
    try:
        heard = await request.app.state.client.transcribe(wav)
    except SarvamError:
        raise ApiError("unavailable") from None
    if not heard.text:
        raise ApiError("silent")
    if heard.language not in LANGUAGES:
        raise ApiError("language")
    return {"text": heard.text, "language": heard.language}


@router.post("/share")
async def share(request: Request, message: Message):
    text_en = await _checked_english(request, message)
    if text_en is None:
        return {"result": "help"}
    stories = {story.id: story for story in request.app.state.stories.published()}
    try:
        match = await match_story(request.app.state.client, text_en, list(stories.values()))
    except SarvamError:
        raise ApiError("unavailable") from None
    if match.best is not None:
        return {"result": "story", "story": _story_view(request, stories[match.best], message.language),
                "others": list(match.others)}
    if match.closest is not None:
        return {"result": "none", "closest": _story_view(request, stories[match.closest], message.language)}
    return {"result": "none"}


@router.get("/stories/{story_id}")
async def story(request: Request, story_id: int, lang: str):
    return _story_view(request, _published(request, story_id), lang)


@router.post("/stories/{story_id}/ask")
async def ask(request: Request, story_id: int, message: Message):
    _published(request, story_id)
    question_en = await _checked_english(request, message)
    if question_en is None:
        return {"result": "help"}
    clips = request.app.state.stories.clips(story_id)
    try:
        found = await match_clip(request.app.state.client, question_en, clips)
    except SarvamError:
        raise ApiError("unavailable") from None
    # The story may have been removed while we were looking.
    current = _published(request, story_id)
    clip = request.app.state.stories.clip(found) if found is not None else None
    if clip is None:
        return {"result": "unanswered"}
    return {"result": "clip", "clip": _clip_view(current, clip, message.language)}


@router.get("/clips/{clip_id}/audio")
async def clip_audio(request: Request, clip_id: int):
    clip = request.app.state.stories.clip(clip_id)
    if clip is None:
        raise ApiError("gone")
    _published(request, clip.story_id)
    return FileResponse(clip.audio, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/stories/{story_id}/reached", status_code=204)
async def reached(request: Request, story_id: int):
    _published(request, story_id)
    request.app.state.stories.record_reach(story_id, request.state.browser_id)
    return Response(status_code=204)


@router.post("/feeling", status_code=204)
async def feeling(request: Request, body: FeelingAnswer):
    request.app.state.stories.record_feeling(body.answer)
    return Response(status_code=204)


async def _checked_english(request: Request, message: Message) -> str | None:
    """The message in English, or None when the person needs real help instead.

    The danger check comes before the spending limit: reaching a limit must never hide the help screen.
    """
    state, text = request.app.state, message.text.strip()
    if not text:
        raise ApiError("silent")
    if len(text) > MAX_TYPED_CHARS:
        raise ApiError("too_long")
    if message.language not in LANGUAGES:
        raise ApiError("language")
    try:
        if not message.safe_once and await is_danger(state.client, text, message.language, state.settings):
            return None
        _spend(request, text_paise(len(text)))
        return await state.client.translate(text, message.language, "en-IN")
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None


def _spend(request: Request, paise: float) -> None:
    if not request.app.state.budget.allow(request.state.browser_id, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")


def _published(request: Request, story_id: int) -> Story:
    found = request.app.state.stories.get(story_id)
    if found is None or found.status != "published":
        raise ApiError("gone")
    return found


def _story_view(request: Request, story: Story, language: str) -> dict:
    first = next((clip for clip in request.app.state.stories.clips(story.id) if clip.prompt == 1), None)
    if first is None:
        raise ApiError("gone")
    return {
        "id": story.id, "nickname": story.nickname, "language": story.language, "is_sample": story.is_sample,
        "computer_voice": story.computer_voice, "show_help": story.show_help,
        "clip": _clip_view(story, first, language),
    }


def _clip_view(story: Story, clip: Clip, language: str) -> dict:
    # The transcript is never sent: it may hold a word the speaker chose to beep.
    original, caption = clip.captions.get(story.language), clip.captions.get(language)
    return {
        "id": clip.id, "audio": f"/api/clips/{clip.id}/audio",
        "original": original and {"text": original.text, "language": story.language},
        "caption": caption and {"text": caption.text, "softened": caption.softened, "automatic": not caption.checked},
    }
