"""The administrator's private page: add stories by hand, check captions, publish, decline and remove."""

import asyncio
import secrets
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, StringConstraints

from naanum.budget import IST
from naanum.kindness import Choice
from naanum.publishing import PROMPTS, Prepared, beeped, finish_clip, load_samples, prepare_clip, with_prompt
from naanum.safety import SafetyUnavailable
from naanum.sarvam import SarvamError
from naanum.stories import Caption, Clip, NotApproved, Story, StoryStore, Waiting
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT.parent / "samples" / "stories.json"

_basic = HTTPBasic(auto_error=False)


def admin_only(request: Request, given: Annotated[HTTPBasicCredentials | None, Depends(_basic)]) -> None:
    password = request.app.state.settings.admin_password
    if password is None or given is None or not secrets.compare_digest(given.password.encode(), password.encode()):
        raise HTTPException(401, "The administrator password is needed.", {"WWW-Authenticate": 'Basic realm="Naanum"'})
    # Browsers send the password by themselves, even when another website presses the button. This header
    # is something another website cannot add.
    if request.method != "GET" and request.headers.get("x-naanum") != "admin":
        raise HTTPException(403, "Please use the administrator page.")


router = APIRouter(prefix="/admin", dependencies=[Depends(admin_only)])

Language = Literal["ta-IN", "hi-IN", "en-IN"]
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class NewStory(BaseModel):
    nickname: Short
    language: Language
    theme: Literal["exam", "job", "money"]
    title_en: Short
    summary_en: Short
    consent: bool = False
    consent_date: date
    video_ok: bool = False


class Seen(BaseModel):
    revision: int  # the version that was on screen


class Publish(Seen):
    show_help: bool = False


class Chosen(BaseModel):
    choice: Choice


class CaptionEdit(BaseModel):
    text: Words
    checked: bool


@router.get("")
async def page():
    return FileResponse(ROOT / "static" / "admin.html")


@router.get("/api/stories")
async def stories(request: Request):
    store = _store(request)
    return {"stories": [_view(store, story) for story in store.all()], "prompts": PROMPTS, "feelings": store.feelings()}


@router.post("/api/stories")
async def add_story(request: Request, new: NewStory):
    if not new.consent:
        raise HTTPException(400, "The storyteller has to agree before their story is added.")
    if new.consent_date > datetime.now(IST).date():
        raise HTTPException(400, "The consent date is in the future.")
    story = _store(request).add_story(
        nickname=new.nickname, language=new.language, theme=new.theme, title_en=new.title_en,
        summary_en=new.summary_en, video_ok=new.video_ok, consent_at=new.consent_date.isoformat())
    return {"id": story.id}


@router.post("/api/stories/{story_id}/clips")
async def add_clip(request: Request, story_id: int, prompt: Annotated[int, Form(ge=1, le=6)], audio: UploadFile):
    state, store, story = request.app.state, _store(request), _changeable(request, story_id)
    wav, _ = await read_recording(audio)
    try:
        prepared = await prepare_clip(state.client, wav, story.language, state.settings)
    except (SarvamError, SafetyUnavailable):
        raise ApiError("unavailable") from None
    if prepared is None:
        raise ApiError("silent")
    _changeable(request, story_id)  # it may have been removed or published while we were listening
    if prepared.danger:
        store.flag(story_id)  # at once, because a choice may never be made
    if prepared.verdict.kind == "fine":
        await _finish(request, story_id, prompt, wav, prepared, "keep")
        return {"result": "added"}
    if prepared.verdict.kind == "hate":
        store.drop(story_id, prompt)
        return {"result": "refused"}
    store.hold(story_id, prompt, wav, prepared.to_json())
    return {"result": "choose"}


@router.get("/api/waiting/{waiting_id}/audio")
async def waiting_audio(request: Request, waiting_id: int, beeped_words: Annotated[bool, Query(alias="beeped")] = False):
    held = _waiting(request, waiting_id)
    wav = await asyncio.to_thread(beeped, held.wav, Prepared.from_json(held.prepared)) if beeped_words else held.wav
    return Response(wav, media_type="audio/wav")


@router.post("/api/waiting/{waiting_id}/choice")
async def choose(request: Request, waiting_id: int, chosen: Chosen):
    held = _waiting(request, waiting_id)
    prepared = Prepared.from_json(held.prepared)
    if chosen.choice not in prepared.choices:
        raise HTTPException(409, "That choice isn't possible for this recording.")
    await _finish(request, held.story_id, held.prompt, held.wav, prepared, chosen.choice, waiting_id)
    return {"result": "added"}


@router.get("/api/clips/{clip_id}/audio")
async def clip_audio(request: Request, clip_id: int):
    return FileResponse(_clip(request, clip_id).audio, media_type="audio/mpeg")


@router.put("/api/clips/{clip_id}/captions/{language}")
async def edit_caption(request: Request, clip_id: int, language: Language, edit: CaptionEdit):
    store, clip = _store(request), _clip(request, clip_id)
    old = clip.captions.get(language)
    store.set_caption(clip_id, language, Caption(edit.text, bool(old and old.softened), edit.checked))
    return {"revision": store.get(clip.story_id).revision}


@router.post("/api/stories/{story_id}/approve")
async def approve(request: Request, story_id: int, seen: Seen):
    """Records that the storyteller heard this version and agreed to it."""
    return _step(request, story_id, lambda store: store.teller_approves(story_id, revision=seen.revision))


@router.post("/api/stories/{story_id}/publish")
async def publish(request: Request, story_id: int, seen: Publish):
    return _step(request, story_id, lambda store: store.publish(story_id, revision=seen.revision, show_help=seen.show_help))


@router.post("/api/stories/{story_id}/decline")
async def decline(request: Request, story_id: int):
    return _step(request, story_id, lambda store: store.decline(story_id))


@router.delete("/api/stories/{story_id}", status_code=204)
async def remove(request: Request, story_id: int):
    _story(request, story_id)
    _store(request).remove(story_id)
    return Response(status_code=204)


@router.post("/api/samples")
async def samples(request: Request):
    state = request.app.state
    async with state.samples_lock:  # pressing twice must not make two of each
        try:
            return {"added": await load_samples(state.client, state.stories, SAMPLES)}
        except SarvamError:
            raise ApiError("unavailable") from None


async def _finish(request: Request, story_id: int, prompt: int, wav: bytes, prepared: Prepared, choice: Choice,
                  waiting_id: int | None = None) -> None:
    store = _store(request)
    try:
        ready = await finish_clip(request.app.state.client, wav, prepared, choice)
    except SarvamError:
        raise ApiError("unavailable") from None
    if waiting_id is not None:
        _waiting(request, waiting_id)  # a newer recording may have replaced it
    try:
        store.add_clip(story_id, prompt, ready.audio, ready.transcript, with_prompt(prompt, ready.gist_en), ready.captions)
    except NotApproved as error:
        raise HTTPException(409, str(error)) from None


def _changeable(request: Request, story_id: int) -> Story:
    story = _story(request, story_id)
    if story.status in ("published", "declined"):
        raise HTTPException(409, "This story can no longer be changed.")
    return story


def _waiting(request: Request, waiting_id: int) -> Waiting:
    found = _store(request).waiting(waiting_id)
    if found is None:
        raise HTTPException(404, "This recording has already been dealt with.")
    return found


def _store(request: Request) -> StoryStore:
    return request.app.state.stories


def _story(request: Request, story_id: int) -> Story:
    found = _store(request).get(story_id)
    if found is None:
        raise ApiError("gone")
    return found


def _clip(request: Request, clip_id: int) -> Clip:
    found = _store(request).clip(clip_id)
    if found is None:
        raise ApiError("gone")
    return found


def _step(request: Request, story_id: int, move) -> dict:
    _story(request, story_id)
    try:
        move(_store(request))
    except NotApproved as error:
        raise HTTPException(409, f"Not done: {error}. It may have changed, so please look at it again.") from None
    return {"status": _story(request, story_id).status}


def _view(store: StoryStore, story: Story) -> dict:
    # The storyteller's private link is left out on purpose.
    shown = ("id", "nickname", "language", "theme", "title_en", "summary_en", "status", "is_sample", "computer_voice",
             "show_help", "flagged", "video_ok", "consent_at", "revision")
    return {name: getattr(story, name) for name in shown} | {
        "reach": store.reach(story.id),
        "clips": [{
            "id": clip.id, "prompt": clip.prompt, "gist": clip.gist_en, "audio": f"/admin/api/clips/{clip.id}/audio",
            "captions": {language: {"text": c.text, "softened": c.softened, "checked": c.checked} for language, c in clip.captions.items()},
        } for clip in store.clips(story.id)],
        "waiting": [_waiting_view(held) for held in store.all_waiting(story.id)],
    }


def _waiting_view(held: Waiting) -> dict:
    prepared = Prepared.from_json(held.prepared)
    verdict = prepared.verdict
    return {
        "id": held.id, "prompt": held.prompt, "kind": verdict.kind, "choices": prepared.choices, "kinder": verdict.kinder,
        "audio": f"/admin/api/waiting/{held.id}/audio", "text": prepared.transcript,
        "words": [{"text": word.text, "flagged": i in verdict.word_indexes} for i, word in enumerate(prepared.words)],
    }
