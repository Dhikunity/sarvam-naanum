"""The administrator's private page: add stories by hand, check captions, publish, decline and remove."""

import asyncio
import secrets
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, StringConstraints

from naanum.audio import to_mp3
from naanum.budget import IST
from naanum.publishing import PROMPTS, load_samples, make_captions, make_gist, with_prompt
from naanum.safety import SafetyUnavailable, is_danger
from naanum.sarvam import SarvamError
from naanum.stories import Caption, Clip, NotApproved, Story, StoryStore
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
    state, store, story = request.app.state, _store(request), _story(request, story_id)
    if story.status in ("published", "declined"):
        raise HTTPException(409, "This story can no longer be changed.")
    wav, _ = await read_recording(audio)
    try:
        heard = await state.client.transcribe(wav)
        if not heard.text:
            raise ApiError("silent")
        danger = await is_danger(state.client, heard.text, story.language, state.settings)
        captions = await make_captions(state.client, heard.text, story.language)
        gist = with_prompt(prompt, await make_gist(state.client, captions["en-IN"].text))
    except (SarvamError, SafetyUnavailable):
        raise ApiError("unavailable") from None
    mp3 = await asyncio.to_thread(to_mp3, wav)
    try:
        clip = store.add_clip(story_id, prompt, mp3, heard.text, gist, captions)
    except NotApproved as error:
        raise HTTPException(409, str(error)) from None
    if danger:
        store.flag(story_id)
    return {"id": clip.id}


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
    }
