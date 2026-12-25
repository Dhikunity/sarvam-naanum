"""What someone looking for a story can do: speak, share, listen and ask."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from naanum.budget import judge_paise, speech_paise, text_paise, weigh_paise
from naanum.config import LANGUAGES, MAX_TYPED_CHARS
from naanum.kindness import MASK, classify
from naanum.matching import match_clip, match_story
from naanum.questions import PER_NETWORK, QuestionStore, TooMany
from naanum.safety import SafetyUnavailable, has_danger_phrase, is_danger
from naanum.sarvam import SarvamError
from naanum.stories import Clip, Feeling, Story, Theme
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api")

MATCHING_PAISE = 2  # a generous estimate for one choice among every story


class Message(BaseModel):
    text: str
    language: str
    safe_once: bool = False  # "I'm safe, continue", for this message only


class NewQuestion(Message):
    adult: bool = False


class FeelingAnswer(BaseModel):
    answer: Feeling


@router.post("/hear")
async def hear(request: Request, audio: UploadFile):
    wav, length = await read_recording(audio)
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


@router.post("/stories/{story_id}/questions")
async def send_question(request: Request, story_id: int, asked: NewQuestion):
    """Leaves a question for the storyteller. Nothing is stored unless it passes both checks."""
    state, questions = request.app.state, request.app.state.questions
    if not asked.adult:
        raise HTTPException(400, "You have to be 18 or over to send a question.")
    if not questions.can_ask(_published(request, story_id)):
        raise ApiError("gone")
    text = _text(asked)
    try:
        # Before anything else, so a full inbox never hides the help screen. Someone real will read this, so
        # "I'm safe, continue" doesn't count here.
        if await _worrying(request, text, asked.language):
            return {"result": "help"}
        if questions.check_room(story_id, request.state.browser_id, text) is not None:
            return {"result": "sent"}  # pressed twice
        _network_room(request, story_id)
        _spend(request, judge_paise(len(text)) + weigh_paise(len(text)) + text_paise(len(text)) * 2)
        kind = await classify(state.client, text)
        if kind != "fine":
            return {"result": "refused" if kind == "hate" else "reword"}
        teller = _published(request, story_id)
        heard = await state.client.translate(text, asked.language, teller.language)
        text_en = await state.client.translate(text, asked.language, "en-IN")
        _published(request, story_id)  # it may have been removed meanwhile
        _network_room(request, story_id)  # or others may have asked. Nothing waits from here on, so the count holds.
        questions.ask(story_id, request.state.browser_id, text, asked.language, heard=heard, text_en=text_en)
        state.budget.count_question(request.state.network, story_id, datetime.now(timezone.utc))
    except TooMany:
        return {"result": "full"}
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None
    return {"result": "sent"}


@router.get("/replies")
async def replies(request: Request):
    """Replies to this browser's own questions that it hasn't opened yet."""
    stories = request.app.state.stories
    return {"replies": [{"id": question.id, "nickname": stories.get(question.story_id).nickname}
                        for question in request.app.state.questions.replies(request.state.browser_id)]}


@router.post("/replies/{question_id}/open")
async def open_reply(request: Request, question_id: int, lang: str):
    questions = request.app.state.questions
    question = next((q for q in questions.replies(request.state.browser_id) if q.id == question_id), None)
    if question is None:
        raise ApiError("gone")
    story, clip = _published_clip(request, question.clip_id)
    opened = {"question": question.text, "story": _story_view(request, story, lang), "clip": _clip_view(story, clip, lang)}
    questions.opened(question_id)
    return opened


@router.get("/themes/{theme}")
async def theme(request: Request, theme: Theme, lang: str):
    """The example prompts on the first screen. They cost nothing. Real people come before samples, and then someone who speaks another language."""
    found = sorted((s for s in request.app.state.stories.published() if s.theme == theme), key=lambda s: (s.is_sample, s.language == lang))
    if not found:
        return {"result": "none"}
    return {"result": "story", "story": _story_view(request, found[0], lang), "others": [s.id for s in found[1:]]}


@router.get("/clips/{clip_id}")
async def clip(request: Request, clip_id: int, lang: str):
    story, found = _published_clip(request, clip_id)
    return _clip_view(story, found, lang)


@router.get("/clips/{clip_id}/audio")
async def clip_audio(request: Request, clip_id: int):
    _, found = _published_clip(request, clip_id)
    return FileResponse(found.audio, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})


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

    The danger check comes before the ordinary spending limit and has its own allowance, so reaching a
    limit does not hide the help screen. If even that allowance is gone, clear danger phrases still work
    and everything else is refused unmatched.
    """
    text = _text(message)
    try:
        if not message.safe_once and await _worrying(request, text, message.language):
            return None
        _spend(request, text_paise(len(text)) + MATCHING_PAISE)
        return await request.app.state.client.translate(text, message.language, "en-IN")
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None


def _text(message: Message) -> str:
    text = message.text.strip()
    if not text:
        raise ApiError("silent")
    if len(text) > MAX_TYPED_CHARS:
        raise ApiError("too_long")
    if message.language not in LANGUAGES:
        raise ApiError("language")
    return text


async def _worrying(request: Request, text: str, language: str) -> bool:
    """The danger check, paid for from its own allowance."""
    state = request.app.state
    if has_danger_phrase(text):
        return True
    translated = state.settings.judge_in_english and language != "en-IN"
    cost = judge_paise(len(text)) + (text_paise(len(text)) if translated else 0)
    if not state.budget.allow_safety(request.state.network, cost, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    return await is_danger(state.client, text, language, state.settings)


def _spend(request: Request, paise: float) -> None:
    state = request.state
    if not request.app.state.budget.allow(state.browser_id, state.network, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")


def _network_room(request: Request, story_id: int) -> None:
    if request.app.state.budget.questions_today(request.state.network, story_id, datetime.now(timezone.utc)) >= PER_NETWORK:
        raise TooMany


def _published(request: Request, story_id: int) -> Story:
    found = request.app.state.stories.get(story_id)
    if found is None or found.status != "published":
        raise ApiError("gone")
    return found


def _published_clip(request: Request, clip_id: int) -> tuple[Story, Clip]:
    found = request.app.state.stories.clip(clip_id)
    if found is None:
        raise ApiError("gone")
    return _published(request, found.story_id), found


def _story_view(request: Request, story: Story, language: str) -> dict:
    first = next((clip for clip in request.app.state.stories.clips(story.id) if clip.prompt == 1), None)
    if first is None:
        raise ApiError("gone")
    return {
        "id": story.id, "nickname": story.nickname, "language": story.language, "theme": story.theme, "is_sample": story.is_sample,
        "show_help": story.show_help, "takes_questions": QuestionStore.can_ask(story),
        "clip": _clip_view(story, first, language),
    }


def _clip_view(story: Story, clip: Clip, language: str) -> dict:
    # The transcript is never sent: it may hold a word the speaker chose to beep.
    original, caption = clip.captions.get(story.language), clip.captions.get(language)
    return {
        "id": clip.id, "audio": f"/api/clips/{clip.id}/audio",
        "beeped": MASK in clip.transcript, "computer_voice": clip.computer_voice,
        "original": original and {"text": original.text, "language": story.language},
        "caption": caption and {"text": caption.text, "softened": caption.softened, "automatic": not caption.checked},
    }
