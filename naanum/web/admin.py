"""The administrator's private page: add stories by hand, check captions, publish, decline and remove."""

import asyncio
import hashlib
import hmac
import json
import secrets
import time
from datetime import date, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, StringConstraints

from naanum.audio import can_convert
from naanum.budget import IST
from naanum.config import VOICES, Language
from naanum.kindness import Choice
from naanum.publishing import PROMPTS, Prepared, beeped, load_samples
from naanum.questions import Question
from naanum.sarvam import SarvamError
from naanum.stories import Caption, Clip, NotApproved, Story, StoryStore, Theme, Waiting
from naanum.voices import QUESTIONS
from naanum.web import answers
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT.parent / "samples" / "stories.json"

_basic = HTTPBasic(auto_error=False)


async def admin_only(request: Request, given: Annotated[HTTPBasicCredentials | None, Depends(_basic)]) -> None:
    if not _known(request, given.password if given else ""):
        raise HTTPException(401, "The administrator password is needed.")
    # Browsers send the pass by themselves, even when another website presses the button. This header
    # is something another website cannot add.
    if request.method != "GET" and request.headers.get("x-naanum") != "admin":
        raise HTTPException(403, "Please use the administrator page.")


def _known(request: Request, password: str = "") -> bool:
    """By the password itself, or by the pass this browser was given for it."""
    right = request.app.state.settings.admin_password
    if right is None:
        return False
    if password:
        guesses, network = request.app.state.guesses, request.state.network
        if not guesses.allowed(network):
            raise HTTPException(429, "Too many wrong passwords. Please try again in 15 minutes.")
        if secrets.compare_digest(password.encode(), right.encode()):
            return True
        guesses.wrong(network)
        return False
    ends, _, mark = request.cookies.get(PASS, "").partition(".")
    return ends.isdecimal() and int(ends) > time.time() and _made_here(request, ends, mark, right)


def _made_here(request: Request, ends: str, mark: str, password: str) -> bool:
    ours = request.app.state.stories.pass_key(make=False)
    return ours is not None and hmac.compare_digest(mark.encode(), _mark(ends, password, ours).encode())


def _mark(ends: str, password: str, key: str) -> str:
    """Stops working when the password changes. The key is ours alone, so making up passes is no way to guess the password."""
    return hmac.new(key.encode(), f"naanum administrator until {ends} {password}".encode(), hashlib.sha256).hexdigest()


PASS, PASS_SECONDS = "naanum_admin", 12 * 60 * 60
door = APIRouter(prefix="/admin")
router = APIRouter(prefix="/admin", dependencies=[Depends(admin_only)])


@door.get("")
async def page(request: Request, given: Annotated[HTTPBasicCredentials | None, Depends(_basic)]):
    if _known(request, given.password if given else ""):
        return FileResponse(ROOT / "static" / "admin.html")
    return FileResponse(ROOT / "static" / "enter.html", 401)


@door.post("/enter")
async def enter(request: Request, password: Annotated[str, Form()] = ""):
    """Some hosts, such as Zoho Catalyst, use the usual sign-in header themselves, so the page asks for the password."""
    try:
        if not password or not _known(request, password):
            return _asked_again("That isn’t the right password. Please try again.", 401)
    except HTTPException as error:
        return _asked_again(error.detail, error.status_code)
    ends = str(int(time.time()) + PASS_SECONDS)
    reply = RedirectResponse("/admin", 303)
    reply.set_cookie(PASS, f"{ends}.{_mark(ends, password, request.app.state.stories.pass_key())}", max_age=PASS_SECONDS, path="/admin", httponly=True, secure=True, samesite="strict")
    return reply


def _asked_again(why: str, status: int) -> HTMLResponse:
    page = (ROOT / "static" / "enter.html").read_text("utf-8")
    return HTMLResponse(page.replace("</h1>", f'</h1>\n  <p role="alert">{why}</p>', 1), status)


@router.get("/api/host")
async def host(request: Request):
    """What a new host does and doesn't do. The page adds whether live talk can connect."""
    settings = request.app.state.settings
    forwarded = [entry for header in request.headers.getlist("x-forwarded-for") for entry in header.split(",") if entry.strip()]
    return {"sound": await asyncio.to_thread(can_convert), "bucket": bool(settings.bucket), "proxies": len(forwarded), "believed": settings.proxy_hops or 0}

Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]


class Seen(BaseModel):
    revision: int  # the version that was on screen


class Description(Seen):
    theme: Theme
    title_en: Short
    summary_en: Summary


class NewStory(BaseModel):
    nickname: Short
    language: Language
    theme: Theme
    title_en: Short
    summary_en: Summary
    consent: bool = False
    consent_date: date
    video_ok: bool = False
    other_voice: bool = False


class Publish(Seen):
    show_help: bool = False


class Chosen(BaseModel):
    choice: Choice


class CaptionEdit(BaseModel):
    text: Words
    checked: bool


@router.get("/api/stories")
async def stories(request: Request):
    store = _store(request)
    return {"stories": [_view(store, story, request.app.state.questions.answered(story.id)) for story in store.all()], "prompts": PROMPTS, "feelings": store.feelings()}


@router.post("/api/stories")
async def add_story(request: Request, new: NewStory):
    if not new.consent:
        raise HTTPException(400, "The storyteller has to agree before their story is added.")
    if new.consent_date > datetime.now(IST).date():
        raise HTTPException(400, "The consent date is in the future.")
    if new.other_voice and new.language not in VOICES:
        raise ApiError("no_voice")
    story = _store(request).add_story(
        nickname=new.nickname, language=new.language, theme=new.theme, title_en=new.title_en,
        summary_en=new.summary_en, video_ok=new.video_ok, other_voice=new.other_voice, consent_at=new.consent_date.isoformat())
    return {"id": story.id}


@router.put("/api/stories/{story_id}")
async def describe(request: Request, story_id: int, about: Description):
    if _still_private(_story(request, story_id)):
        raise HTTPException(409, "They’re still working on this. You can change it once they share it.")
    return _step(request, story_id, lambda store: store.describe(story_id, **about.model_dump()))


@router.get("/api/talks")
async def talks(request: Request):
    """When live talks ended and why. What was said is never kept, so there is nothing else to show."""
    codes = sorted(request.app.state.settings.room_codes) if request.app.state.lobby.is_on else []
    return {"talks": _store(request).talks(), "links": [f"/#room={quote(code)}" for code in codes]}


@router.post("/api/invites")
async def invite(request: Request):
    """A private link to send to one storyteller. It is shown once and then belongs to them."""
    return {"path": f"/tell#{_store(request).invite()}"}


@router.post("/api/stories/{story_id}/clips")
async def add_clip(request: Request, story_id: int, prompt: Annotated[int, Form(ge=1, le=6)], audio: UploadFile):
    _ours(request, story_id)
    answers.changeable(request, story_id)
    wav, _ = await read_recording(audio)
    return {"result": (await answers.take(request, story_id, prompt, wav=wav))["result"]}


@router.get("/api/waiting/{waiting_id}/audio")
async def waiting_audio(request: Request, waiting_id: int, beeped_words: Annotated[bool, Query(alias="beeped")] = False):
    held = _waiting(request, waiting_id)
    if not held.wav:
        raise ApiError("gone")  # only the words were kept
    wav = await asyncio.to_thread(beeped, held.wav, Prepared.from_json(held.prepared)) if beeped_words else held.wav
    return Response(wav, media_type="audio/wav")


@router.post("/api/waiting/{waiting_id}/choice")
async def choose(request: Request, waiting_id: int, chosen: Chosen):
    return await answers.choose(request, _waiting(request, waiting_id), chosen.choice)


@router.get("/api/clips/{clip_id}/audio")
async def clip_audio(request: Request, clip_id: int):
    return FileResponse(_clip(request, clip_id).audio, media_type="audio/mpeg")


@router.put("/api/clips/{clip_id}/captions/{language}")
async def edit_caption(request: Request, clip_id: int, language: Language, edit: CaptionEdit):
    store, clip = _store(request), _clip(request, clip_id)
    old, story = clip.captions.get(language), _story(request, clip.story_id)
    if language == story.language and not _may_correct_words(story) and edit.text != (old.text if old else ""):
        raise HTTPException(409, "These are the speaker’s own words, and they have approved them. Only translations can be corrected.")
    store.set_caption(clip_id, language, Caption(edit.text, bool(old and old.softened), edit.checked))
    return {"revision": store.get(clip.story_id).revision}


@router.post("/api/stories/{story_id}/approve")
async def approve(request: Request, story_id: int, seen: Seen):
    """Records that the storyteller heard this version and agreed to it."""
    _ours(request, story_id)
    return _step(request, story_id, lambda store: store.teller_approves(story_id, revision=seen.revision))


@router.post("/api/stories/{story_id}/publish")
async def publish(request: Request, story_id: int, seen: Publish):
    done = _step(request, story_id, lambda store: store.publish(story_id, revision=seen.revision, show_help=seen.show_help))
    request.app.state.notices.published(story_id)
    return done


@router.post("/api/stories/{story_id}/decline")
async def decline(request: Request, story_id: int):
    return _step(request, story_id, lambda store: store.decline(story_id))


@router.delete("/api/stories/{story_id}", status_code=204)
async def remove(request: Request, story_id: int):
    _story(request, story_id)
    _store(request).remove(story_id)
    return Response(status_code=204)


@router.get("/api/replies")
async def replies(request: Request):
    """Replies the storyteller has shared, waiting for the second approval."""
    store = _store(request)
    return {"replies": [{
        "id": question.id, "nickname": store.get(question.story_id).nickname, "revision": question.revision,
        "question": {"text": question.text, "language": question.language, "english": question.text_en},
        "audio": f"/admin/api/replies/{question.id}/audio?v={question.revision}", "captions": answers.captions_view(question.reply.captions),
        "computer_voice": question.reply.computer_voice, "unsure": question.reply.unsure, "flagged": question.reply.flagged,
    } for question in request.app.state.questions.to_check()]}


@router.get("/api/replies/{question_id}/audio")
async def reply_audio(request: Request, question_id: int):
    question = request.app.state.questions.get(question_id)
    if question is None or question.status != "review":  # until they share it, it is theirs alone
        raise ApiError("gone")
    return FileResponse(question.reply.audio, media_type="audio/mpeg")


@router.post("/api/replies/{question_id}/publish")
async def publish_reply(request: Request, question_id: int, seen: Seen):
    done = _reply_step(lambda: request.app.state.questions.publish(question_id, revision=seen.revision))
    request.app.state.notices.reply(request.app.state.questions.get(question_id))
    return done


@router.post("/api/replies/{question_id}/return")
async def return_reply(request: Request, question_id: int, seen: Seen):
    return _reply_step(lambda: request.app.state.questions.send_back(question_id, revision=seen.revision))


@router.post("/api/samples")
async def samples(request: Request):
    state = request.app.state
    async with state.samples_lock:  # pressing twice must not make two of each
        try:
            await load_samples(state.client, state.stories, SAMPLES, most=4)
        except SarvamError:
            raise ApiError("unavailable") from None
    here = sum(story.is_sample and story.status == "published" for story in state.stories.all())
    return {"left": max(0, len(json.loads(SAMPLES.read_text("utf-8"))) - here)}


def _ours(request: Request, story_id: int) -> None:
    """Storytellers who have a private link record and approve for themselves."""
    if _story(request, story_id).source != "admin":
        raise HTTPException(409, "The storyteller does this with their private link.")


def _waiting(request: Request, waiting_id: int) -> Waiting:
    found = _store(request).waiting(waiting_id)
    if found is None or _story(request, found.story_id).source != "admin":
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
    if found is None or _still_private(_story(request, found.story_id)):
        raise ApiError("gone")
    return found


def _still_private(story: Story) -> bool:
    """A storyteller's own recordings stay theirs until they approve them."""
    return story.source != "admin" and story.status == "draft"


def _may_correct_words(story: Story) -> bool:
    """Until they have approved it, the administrator may correct what the computer misheard. Samples are nobody's words."""
    return story.is_sample or (story.source == "admin" and story.status == "draft")


def _reply_step(move) -> dict:
    try:
        move()
    except NotApproved as error:
        raise HTTPException(409, f"Not done: {error}. Please look at it again.") from None
    return {"done": True}


def _step(request: Request, story_id: int, move) -> dict:
    _story(request, story_id)
    try:
        move(_store(request))
    except NotApproved as error:
        raise HTTPException(409, f"Not done: {error}. It may have changed, so please look at it again.") from None
    return {"status": _story(request, story_id).status}


def _asked(store: StoryStore, story: Story) -> str | None:
    """The one thing this voice answers: a shared question, or what someone else said."""
    if story.replies_to is None:
        return QUESTIONS[story.answers].text_en if story.answers else None
    first = store.answered_voice(story)
    if first is None:
        return "A response to a voice that is no longer there"
    said = next((clip.captions["en-IN"].text for clip in store.clips(first.id) if "en-IN" in clip.captions), "")
    return f"A response to {first.nickname}, who said: {said}"


def _view(store: StoryStore, story: Story, answered: dict[int, Question]) -> dict:
    # The storyteller's private link is left out on purpose.
    shown = ("id", "nickname", "language", "theme", "title_en", "summary_en", "status", "is_sample",
             "show_help", "flagged", "video_ok", "other_voice", "own_voice", "consent_at", "revision", "source")
    clips = [] if _still_private(story) else store.clips(story.id)
    waiting = [held for held in store.all_waiting(story.id) if held.question_id is None]  # replies have their own list
    return {name: getattr(story, name) for name in shown} | {
        "words_fixed": not _may_correct_words(story),
        "asked": _asked(store, story), "reach": store.reach(story.id),
        "clips": [{
            "id": clip.id, "prompt": clip.prompt, "gist": clip.gist_en, "unsure": clip.unsure,
            "question": answered[clip.id].text if clip.id in answered else None, "computer_voice": clip.computer_voice, "audio": f"/admin/api/clips/{clip.id}/audio",
            "captions": {language: {"text": c.text, "softened": c.softened, "checked": c.checked} for language, c in clip.captions.items()},
        } for clip in clips],
        "choosing": bool(waiting),
        "description_old": story.described is not None and story.described != story.revision,
        "waiting": [answers.waiting_view(held) | {"audio": f"/admin/api/waiting/{held.id}/audio"} for held in waiting]
                   if story.source == "admin" else [],
    }
