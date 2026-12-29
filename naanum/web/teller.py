"""What a storyteller can do with their private link: record, choose, approve, see who it reached, remove.

The link is /tell#<key>. Browsers never send the part after "#", and the page sends the key in a header,
so it does not end up in anybody's address logs.
"""

import asyncio
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, Header, HTTPException, Path, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints, model_validator

from naanum import voices
from naanum.budget import IST, answer_paise, judge_paise, speech_paise, weigh_paise
from naanum.config import MAX_TYPED_CHARS, VOICES, Language
from naanum.kindness import MASK, Choice, decent_name, surely_kind
from naanum.publishing import Prepared, beeped, describe
from naanum.questions import Question
from naanum.sarvam import SarvamError
from naanum.stories import NotApproved, Story, Theme, Waiting
from naanum.web import answers, own_voice
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api/teller")

Key = Annotated[str, Header(alias="X-Naanum-Story")]


async def _mine(request: Request, key: Key = "") -> Story:
    # async on purpose: a plain def runs in another thread, where two people's links can be mixed up (see db.connect)
    found = request.app.state.stories.by_token(key) if key else None
    if found is None:
        raise ApiError("gone")
    return found


Mine = Annotated[Story, Depends(_mine)]


class Agreement(BaseModel):
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    language: Language
    theme: Theme | None = None  # a shared question already has one
    answers: Literal[*voices.QUESTIONS] | None = None
    replies_to: int | None = None  # the voice it responds to
    adult: bool = False
    consent: bool = False
    video_ok: bool = False
    other_voice: bool = False  # a computer voice reads their words
    own_voice: bool = False  # a copy of their voice may read their translations

    @model_validator(mode="after")
    def _about_something(self):
        if self.answers and self.replies_to:
            raise ValueError("a voice either answers a question or responds to someone")
        if self.answers:
            self.theme = voices.QUESTIONS[self.answers].theme
        elif self.theme is None and self.replies_to is None:
            raise ValueError("a story needs a topic")
        return self


class OwnVoice(BaseModel):
    allowed: bool


class Chosen(BaseModel):
    choice: Choice


class Approval(BaseModel):
    revision: int  # the version that was on screen


@router.post("")
async def begin(request: Request, agreed: Agreement, key: Key = ""):
    store = request.app.state.stories
    if not (agreed.adult and agreed.consent):
        raise HTTPException(400, "You have to be 18 or over and agree before you start.")
    if agreed.other_voice and agreed.language not in VOICES:
        raise ApiError("no_voice")
    if key and store.by_token(key):
        return {"token": key}  # pressed twice, or opened again on another phone
    if key and not store.is_invited(key):
        raise ApiError("gone")
    first = store.get(agreed.replies_to) if agreed.replies_to else None
    if agreed.replies_to and (first is None or first.status != "published" or first.replies_to):
        raise ApiError("gone")
    if not key and not request.app.state.budget.allow_start(request.state.network, "story", datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    today = datetime.now(IST).date().isoformat()
    story = store.add_story(
        nickname=agreed.nickname, language=agreed.language, theme=first.theme if first else agreed.theme, title_en="", summary_en="",
        video_ok=agreed.video_ok, consent_at=today,
        source="invited" if key else "visitor", token=key or None, other_voice=agreed.other_voice, answers=agreed.answers, replies_to=agreed.replies_to,
        own_voice=today if agreed.own_voice and not agreed.other_voice else None)
    return {"token": story.token}


@router.get("")
async def look(request: Request, key: Key = ""):
    store, questions = request.app.state.stories, request.app.state.questions
    if key and store.is_invited(key):
        return {"status": "invited"}
    story = await _mine(request, key)
    answered = questions.answered(story.id)
    return {
        "id": story.id, "nickname": story.nickname, "language": story.language, "status": story.status, "revision": story.revision,
        "other_voice": story.other_voice, "own_voice": bool(story.own_voice),
        "answers": story.answers, "reach": store.reach(story.id), "heard_in": store.heard_in(story.id), "naanum": store.marks(story.id, "naanum"),
        "reposted": store.marks(story.id, "reposted"), "responded": len(store.responses(story.id)), "to": voices.to(store, story),
        # Only once they have shared their own, so that nobody else's words get into theirs.
        "alike": [] if story.status == "draft" else
                 [voices.row(store, other, story.language) for other in voices.about(store, story.answers, story.theme, but=story.id)],
        "live": request.app.state.lobby.can_be_available(story),
        "clips": [{
            "id": clip.id, "prompt": clip.prompt, "computer_voice": clip.computer_voice, "beeped": MASK in clip.transcript,
            "captions": answers.captions_view(clip.captions),
            "question": answered[clip.id].heard if clip.id in answered else None,
        } for clip in store.clips(story.id)],
        "questions": [{
            "id": question.id, "text": question.heard, "original": {"text": question.text, "language": question.language},
            "returned": question.returned, "reply": question.reply and {
                "revision": question.revision, "shared": question.status == "review",
                "computer_voice": question.reply.computer_voice, "beeped": MASK in question.reply.transcript,
                "captions": answers.captions_view(question.reply.captions),
            },
        } for question in questions.waiting(story.id)],
        "waiting": [answers.waiting_view(held) for held in store.all_waiting(story.id)],
    }


@router.post("/clips/{prompt}")
async def answer(request: Request, story: Mine, prompt: Annotated[int, Path(ge=1, le=6)],
                 audio: UploadFile | None = None, text: Annotated[str, Form()] = ""):
    answers.changeable(request, story.id)
    if (story.answers or story.replies_to) and prompt != 1:
        raise ApiError("closed")  # a quick voice and a response have one answer
    return await _answer(request, story, audio, text, prompt=prompt)


@router.post("/questions/{question_id}/answer")
async def reply(request: Request, story: Mine, question_id: int, audio: UploadFile | None = None, text: Annotated[str, Form()] = ""):
    _question(request, story, question_id)
    return await _answer(request, story, audio, text, question_id=question_id)


async def _answer(request: Request, story: Story, audio: UploadFile | None, text: str, **where) -> dict:
    text = text.strip()
    if len(text) > MAX_TYPED_CHARS:
        raise ApiError("too_long")
    if text:
        if story.language not in VOICES:
            raise ApiError("no_voice")
        _spend(request, story, answer_paise(len(text), story.language, typed=True))
        return await answers.take(request, story.id, typed=text, **where)
    if audio is None:
        raise ApiError("silent")
    wav, length = await read_recording(audio)
    # Everything is paid for at once, so a story never stops half way. People say about 15 letters a second.
    def price(language: str) -> float:
        return answer_paise(round(length * 15), language, typed=story.other_voice)

    def heard_in(language: str) -> None:  # some languages need more translations, which are paid for before they are made
        if (more := price(language) - price(story.language)) > 0:
            _spend(request, story, more)

    _spend(request, story, speech_paise(length) + price(story.language))
    # Nobody has to say what they speak when one recording is all there is. A longer story stays in the language it was begun in.
    single = story.answers or story.replies_to
    return await answers.take(request, story.id, wav=wav, heard_in=heard_in if single and "prompt" in where else None, **where)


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


@router.put("/own-voice")
async def allow_own_voice(request: Request, story: Mine, answer: OwnVoice):
    """They can say yes or no at any time, also after the story is out. Nobody else can say it for them."""
    allowed = answer.allowed and not story.other_voice
    request.app.state.stories.allow_own_voice(story.id, datetime.now(IST).date().isoformat() if allowed else None)
    return {"own_voice": allowed}


@router.post("/clips/{clip_id}/voice")
async def hear_own_voice(request: Request, story: Mine, clip_id: int, lang: Language):
    clip = request.app.state.stories.clip(clip_id)
    if clip is None or clip.story_id != story.id:
        raise ApiError("gone")
    return await own_voice.read_out(request, story, clip, lang, lambda paise: _spend(request, story, paise))


@router.post("/approve")
async def approve(request: Request, story: Mine, seen: Approval):
    store = request.app.state.stories
    try:
        store.teller_approves(story.id, revision=seen.revision)
    except NotApproved:
        raise ApiError("changed") from None
    if story.described is None:  # otherwise the administrator wrote it, and is asked to check it again
        store.describe(story.id, theme=story.theme, revision=seen.revision, drafted=True, **describe(store.clips(story.id), story.answers))
    if not await _nothing_wrong(request, story):
        return {"status": "review"}
    try:
        store.publish(story.id, revision=seen.revision)
    except NotApproved:  # they changed or removed it while its name was being checked
        raise ApiError("changed") from None
    request.app.state.notices.published(story.id)
    return {"status": "published"}


async def _surely_kind(request: Request, story: Story, words: str) -> bool:
    try:
        _spend(request, story, weigh_paise(len(words)))
    except ApiError:
        return False
    return await surely_kind(request.app.state.client, words)


async def _nothing_wrong(request: Request, story: Story) -> bool:
    """Whether this voice can go out by itself. Any doubt leaves it to the administrator."""
    state = request.app.state
    now = state.stories.get(story.id)
    if not state.settings.publish_at_once or now is None or now.flagged or any(clip.unsure for clip in state.stories.clips(story.id)):
        return False
    try:
        said = [clip.transcript for clip in state.stories.clips(story.id)]
        _spend(request, story, judge_paise(len(story.nickname)) + sum(weigh_paise(len(words)) for words in said))
        return all(await asyncio.gather(decent_name(state.client, story.nickname), *(surely_kind(state.client, words) for words in said)))
    except (ApiError, SarvamError):
        return False


@router.get("/questions/{question_id}/audio")
async def reply_audio(request: Request, story: Mine, question_id: int):
    question = _question(request, story, question_id)
    if question.reply is None:
        raise ApiError("gone")
    return FileResponse(question.reply.audio, media_type="audio/mpeg")


@router.post("/questions/{question_id}/approve")
async def approve_reply(request: Request, story: Mine, question_id: int, seen: Approval):
    _question(request, story, question_id)
    try:
        request.app.state.questions.approve(question_id, revision=seen.revision)
    except NotApproved:
        raise ApiError("changed") from None
    reply = request.app.state.questions.get(question_id).reply
    if not request.app.state.settings.publish_at_once or reply.unsure or reply.flagged or not await _surely_kind(request, story, reply.transcript):
        return {"status": "review"}
    try:
        request.app.state.questions.publish(question_id, revision=seen.revision)
    except NotApproved:
        raise ApiError("changed") from None
    request.app.state.notices.reply(request.app.state.questions.get(question_id))
    return {"status": "published"}


@router.delete("/questions/{question_id}", status_code=204)
async def leave_question(request: Request, story: Mine, question_id: int):
    _question(request, story, question_id)
    request.app.state.questions.leave(question_id)
    return Response(status_code=204)


@router.delete("", status_code=204)
async def remove(request: Request, story: Mine):
    request.app.state.stories.remove(story.id)
    return Response(status_code=204)


def _question(request: Request, story: Story, question_id: int) -> Question:
    found = request.app.state.questions.get(question_id)
    if found is None or found.story_id != story.id or found.status == "published":
        raise ApiError("gone")
    return found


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
