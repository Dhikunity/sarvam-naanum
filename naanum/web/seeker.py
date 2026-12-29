"""What someone looking for a story can do: speak, share, listen and ask."""

import unicodedata
from dataclasses import replace
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from naanum import letters, signs, voices
from naanum.budget import judge_paise, letter_paise, speech_paise, text_paise, weigh_paise
from naanum.config import CAPTIONED, LANGUAGES, MAX_TYPED_CHARS, VOICES
from naanum.kindness import MASK, classify_twice
from naanum.matching import ROUNDS, match_clip, match_story
from naanum.questions import PER_NETWORK, QuestionStore, TooMany
from naanum.safety import SafetyUnavailable, has_danger_phrase, is_danger
from naanum.sarvam import SarvamError
from naanum.stories import Caption, Clip, Feeling, Mark, Story, Theme
from naanum.turns import written_in
from naanum.web import own_voice
from naanum.web.errors import ApiError
from naanum.web.uploads import read_recording

router = APIRouter(prefix="/api")

_PHOTOS = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n": "image/png"}  # a PDF could have twenty pages, and each one costs

MATCHING_PAISE = 2 * ROUNDS  # a generous estimate for one choice among every story, each time we ask


class Message(BaseModel):
    text: str
    language: str
    safe_once: bool = False  # "I'm safe, continue", for this message only


class NewQuestion(Message):
    adult: bool = False


class FeelingAnswer(BaseModel):
    answer: Feeling


async def _known(lang: str) -> str:
    if lang not in LANGUAGES:
        raise ApiError("language")
    return lang


Reads = Annotated[str, Depends(_known)]  # the language the listener reads


@router.post("/hear")
async def hear(request: Request, audio: UploadFile, language: Annotated[str, Form()] = ""):
    """`language` is the one chosen on the page. Saaras is told only when it couldn't work it out by itself.

    A question may be tidied, and the person sees it before anyone else does. A story or a live turn never is.
    """
    wav, length = await read_recording(audio)
    _spend(request, speech_paise(length))
    said, tidy, spoken = await _written_down(request, wav, language)
    if not said:
        raise ApiError("silent")
    if spoken not in LANGUAGES:
        raise ApiError("language")
    if tidy == said or spoken not in VOICES or not await _may_tidy(request, said, tidy, spoken):
        return {"text": said, "language": spoken}
    return {"text": tidy, "language": spoken} | ({"said": said} if _bare(said) != _bare(tidy) else {})


@router.get("/helper")
async def helper(request: Request):
    return {"on": request.app.state.settings.helper is not None}


@router.post("/helper")
async def talk_with_helper(request: Request):
    """One short talk with the helper, a Sarvam Voice Agent. The browser goes straight there, with an address that works once."""
    state, agent = request.app.state, request.app.state.settings.helper
    if agent is None:
        raise ApiError("unavailable")
    if not state.budget.allow_helper(request.state.network, agent.minutes, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    try:
        address = await state.client.call_agent(agent)
    except SarvamError:
        raise ApiError("unavailable") from None
    return JSONResponse({"url": address, "seconds": min(agent.minutes, 2) * 60}, headers={"Cache-Control": "no-store"})


@router.post("/helper/heard")
async def said_to_helper(request: Request, message: Message):
    """Checks what someone said to the helper for danger. If this can't be done, the page ends the talk."""
    parts = letters.pieces(message.text[:letters.MOST_LETTERS])
    if not parts:
        raise ApiError("silent")
    try:
        for part in parts:
            language = written_in(part, message.language)
            if language not in LANGUAGES:
                raise ApiError("language")
            if await _worrying(request, part, language) or (language not in CAPTIONED and await _second_look(request, part, language) is None):
                return {"result": "help"}
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None
    return {"result": "ok"}


@router.post("/signs")
async def sign(request: Request, message: Message):
    """What someone typed or said, in the order of Indian Sign Language. Naanum doesn't keep it."""
    text = _text(message)
    try:
        text_en = await _checked_english(request, message)
        if text_en is None:
            return {"result": "help"}
        made = await signs.to_signs(request.app.state.client, text, text_en, signs.book(), lambda paise: _spend(request, paise))
        return {"result": "signs", "sentences": made}
    except SarvamError:
        raise ApiError("unavailable") from None


@router.post("/signs/voice")
async def read_out(request: Request, message: Message):
    """What someone typed, in a computer voice, to hear while it is signed. Naanum doesn't keep it."""
    text = _text(message)
    language = written_in(text, message.language)
    if language not in VOICES:
        raise ApiError("language")
    try:  # checked again, because anyone could ask for this without asking for the signs first
        if await _worrying(request, text, language) or (language not in CAPTIONED and await _second_look(request, text, language) is None):
            return {"result": "help"}
        _spend(request, text_paise(len(text)))
        sound = await request.app.state.client.speak(text, language)
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None
    return Response(sound, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/letter")
async def letter(request: Request, photo: UploadFile, lang: Annotated[str, Form()],
                 safe_once: Annotated[bool, Form()] = False):
    """What a photographed letter is about, in the reader's language. Naanum keeps neither the photo nor the words."""
    if lang not in LANGUAGES:
        raise ApiError("language")
    data, client = await photo.read(), request.app.state.client
    kind = next((kind for start, kind in _PHOTOS.items() if data.startswith(start)), None)
    if kind is None:
        raise ApiError("unreadable")
    _spend(request, letter_paise())
    try:
        words = (await client.read_page(data, kind))[:letters.MOST_LETTERS].strip()
        if not words:
            raise ApiError("unreadable")
        language = _letters_language(words, await client.language_of(words), lang)
        if not safe_once:
            if await _worrying(request, words, language):
                return {"result": "help"}
            for piece in letters.pieces(words) if language not in CAPTIONED else ():
                if await _second_look(request, piece, language) is None:
                    return {"result": "help"}
        read = await letters.understand(client, words)
        if read is None:
            raise ApiError("unreadable")
        return {"result": "letter", "about": await client.translate(read.about, "en-IN", lang), "facts": read.facts,
                "words": words, "written": language}
    except (SafetyUnavailable, SarvamError):
        raise ApiError("unavailable") from None


def _letters_language(words: str, named: str | None, reader: str) -> str:
    """Sarvam names eleven languages. A letter in the script of a reader it can't name, such as Nepali, is taken to be in theirs."""
    if named != "en-IN" and reader not in VOICES and written_in(words, "en-IN") != "en-IN" and written_in(words, reader) == reader:
        return reader
    return written_in(words, named if named in VOICES else "en-IN")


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
        return {"result": "found", "voices": [_post(request, stories[one], message.language) for one in (match.best, *match.others)]}
    if match.closest is not None:
        return {"result": "none", "closest": await _story_view(request, stories[match.closest], message.language)}
    return {"result": "none"}


@router.get("/stories/{story_id}")
async def story(request: Request, story_id: int, lang: Reads):
    return await _story_view(request, _published(request, story_id), lang)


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
    return {"result": "clip", "clip": await _clip_view(request, current, clip, message.language)}


@router.post("/stories/{story_id}/questions")
async def send_question(request: Request, story_id: int, asked: NewQuestion):
    """Leaves a question for the storyteller. Nothing is stored unless it passes both checks."""
    state, questions = request.app.state, request.app.state.questions
    if not asked.adult:
        raise HTTPException(400, "You have to be 18 or over to send a question.")
    if not questions.can_ask(_published(request, story_id)):
        raise ApiError("gone")
    text = _text(asked)
    language = written_in(text, asked.language)  # the page could name another one, and miss a check
    try:
        # Before anything else, so a full inbox never hides the help screen. Someone real will read this, so
        # "I'm safe, continue" doesn't count here.
        if await _worrying(request, text, language):
            return {"result": "help"}
        text_en = None
        if language not in CAPTIONED and (text_en := await _second_look(request, text, language)) is None:
            return {"result": "help"}
        if questions.check_room(story_id, request.state.browser_id, text) is not None:
            return {"result": "sent"}  # pressed twice
        _network_room(request, story_id)
        times = 2 if text_en else 1  # both wordings are checked, but the English is already paid for
        _spend(request, (judge_paise(len(text)) + weigh_paise(len(text))) * times + text_paise(len(text)) * (3 - times))
        kind = await classify_twice(state.client, text, text_en)
        if kind != "fine":
            return {"result": "refused" if kind == "hate" else "reword"}
        teller = _published(request, story_id)
        heard = await state.client.translate(text, language, teller.language)
        text_en = text_en or await state.client.translate(text, language, "en-IN")
        _published(request, story_id)  # it may have been removed meanwhile
        _network_room(request, story_id)  # or others may have asked. Nothing waits from here on, so the count holds.
        questions.ask(story_id, request.state.browser_id, text, language, heard=heard, text_en=text_en)
        state.notices.question(story_id)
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
async def open_reply(request: Request, question_id: int, lang: Reads):
    questions = request.app.state.questions
    question = next((q for q in questions.replies(request.state.browser_id) if q.id == question_id), None)
    if question is None:
        raise ApiError("gone")
    story, clip = _published_clip(request, question.clip_id)
    opened = {"question": question.text, "story": await _story_view(request, story, lang),
              "clip": await _clip_view(request, story, clip, lang)}
    questions.opened(question_id)
    return opened


@router.get("/themes/{theme}")
async def theme(request: Request, theme: Theme, lang: Reads):
    """The example prompts on the first screen. They cost nothing. Real people come before samples, and then someone who speaks another language."""
    found = sorted((s for s in request.app.state.stories.published() if s.theme == theme), key=lambda s: (s.is_sample, s.language == lang))
    if not found:
        return {"result": "none"}
    return {"result": "found", "voices": [_post(request, story, lang) for story in found[:voices.SHOWN]]}


@router.get("/clips/{clip_id}")
async def clip(request: Request, clip_id: int, lang: Reads):
    story, found = _published_clip(request, clip_id)
    return await _clip_view(request, story, found, lang)


@router.get("/clips/{clip_id}/audio")
async def clip_audio(request: Request, clip_id: int):
    _, found = _published_clip(request, clip_id)
    return FileResponse(found.audio, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/clips/{clip_id}/voice")
async def clip_in_their_voice(request: Request, clip_id: int, lang: Reads):
    """The translation in the storyteller's own voice. It costs money the first time, so it is only made when asked for."""
    story, found = _published_clip(request, clip_id)
    if own_voice.possible(story, replace(found, captions=found.captions | {lang: None}), lang):
        found = await _translated(request, story, found, lang)
        story, _ = _published_clip(request, clip_id)
    return await own_voice.read_out(request, story, found, lang, lambda paise: _spend(request, paise))


@router.post("/clips/{clip_id}/signs")
async def clip_in_signs(request: Request, clip_id: int, lang: Reads):
    """A published voice in signs. The first person who asks pays for it, and it is kept for everyone after."""
    story, found = _published_clip(request, clip_id)
    found = await _translated(request, story, found, lang)
    language = lang if lang in found.captions else story.language
    caption, store, known = found.captions.get(language), request.app.state.stories, signs.book()
    text = " ".join(caption.text.replace(MASK, " ").split()) if caption else ""
    if not text:
        raise ApiError("gone")
    if len(text) > signs.MOST_LETTERS:
        raise ApiError("unavailable")
    made = store.signs_in(clip_id, language, text, known.version)
    if made is None:
        _spend(request, text_paise(len(text)))
        try:
            text_en = await request.app.state.client.translate(text, language, "en-IN")
            made = await signs.to_signs(request.app.state.client, text, text_en, known, lambda paise: _spend(request, paise))
        except SarvamError:
            raise ApiError("unavailable") from None
        _, now = _published_clip(request, clip_id)  # it may have been removed or corrected while we were waiting
        if now.captions.get(language) != caption:
            raise ApiError("unavailable")
        store.keep_signs(clip_id, language, text, known.version, made)
    return {"sentences": made}


@router.post("/stories/{story_id}/reached")
async def reached(request: Request, story_id: int, lang: str | None = None):
    _published(request, story_id)
    request.app.state.stories.record_reach(story_id, request.state.browser_id, lang if lang in LANGUAGES else None)
    return _marks(request, story_id)


@router.post("/stories/{story_id}/{kind}")
async def mark(request: Request, story_id: int, kind: Mark):
    _published(request, story_id)
    request.app.state.stories.mark(story_id, request.state.browser_id, kind)
    if kind == "naanum":
        request.app.state.notices.naanum(story_id, request.state.browser_id)
    return _marks(request, story_id)


@router.delete("/stories/{story_id}/{kind}")
async def unmark(request: Request, story_id: int, kind: Mark):
    _published(request, story_id)
    request.app.state.stories.unmark(story_id, request.state.browser_id, kind)
    return _marks(request, story_id)


def _marks(request: Request, story_id: int) -> dict:
    store = request.app.state.stories
    return {"heard": store.reach(story_id), "naanum": store.marks(story_id, "naanum"), "reposted": store.marks(story_id, "reposted"),
            "mine": store.marks_by(story_id, request.state.browser_id)}


@router.get("/timeline")
async def my_timeline(request: Request, lang: str | None = None):
    """What this browser saved, which only it can see, and what it passed on."""
    store, browser = request.app.state.stories, request.state.browser_id
    saved, reposted = ([_post(request, story, lang) for story in store.marked(browser, kind)] for kind in ("saved", "reposted"))
    return {"saved": saved, "reposted": reposted, "link": store.timeline_link(browser) if reposted else None}


@router.get("/posts")
async def posts(request: Request, ids: Annotated[list[int], Query(max_length=60)] = [], lang: str | None = None):
    """These voices as the feed shows them, for someone's own timeline. One that isn't out, or is gone, is left out."""
    found = []
    for story_id in ids:
        try:
            found.append(_post(request, _published(request, story_id), lang))
        except ApiError:
            continue
    return found


@router.get("/timelines/{link}")
async def timeline(request: Request, link: str, lang: str | None = None):
    """Someone's reposts, for anyone they sent the link to."""
    store = request.app.state.stories
    browser = store.whose_timeline(link)
    if browser is None:
        raise ApiError("gone")
    return {"reposted": [_post(request, story, lang) for story in store.marked(browser, "reposted")]}


@router.get("/voices")
async def voices_for(request: Request, question: Literal[*voices.QUESTIONS] | None = None, lang: str | None = None):
    """A topic and the people to hear about it, then everyone else."""
    now = datetime.now(timezone.utc)
    question = question or voices.topics(now)[0]
    found = voices.about(request.app.state.stories, question, voices.QUESTIONS[question].theme)
    return {"question": question, "questions": voices.topics(now), "voices": [_post(request, story, lang) for story in found],
            "more": [_post(request, story, lang) for story in voices.others(request.app.state.stories, found)]}


@router.post("/feeling", status_code=204)
async def feeling(request: Request, body: FeelingAnswer):
    request.app.state.stories.record_feeling(body.answer)
    return Response(status_code=204)


async def _written_down(request: Request, wav: bytes, language: str) -> tuple[str, str, str | None]:
    """The exact words, the tidy ones, and their language. Dictate isn't tried in the languages it has no practice in here."""
    client = request.app.state.client
    try:
        if language in VOICES or language not in LANGUAGES:
            try:
                heard = await client.dictate(wav)
                return heard.said, heard.text or heard.said, heard.language
            except SarvamError:
                pass  # Saaras can still write it down
        heard = await client.transcribe(wav, expected=language)
        return heard.text, heard.text, heard.language
    except SarvamError:
        raise ApiError("unavailable") from None


async def _may_tidy(request: Request, said: str, tidy: str, language: str) -> bool:
    """Tidying can drop a sentence, and with it the only sign of danger: "I want to end my life. No sorry, I want to change my
    life" came back as "I want to change my life". So the exact words are checked first. If they worry us, or can't be
    checked, they stay as they were, and sharing them does what it always does."""
    if _bare(said) == _bare(tidy):
        return True
    language = written_in(said, language)
    try:
        if await _worrying(request, said, language):
            return False
        return language in CAPTIONED or await _second_look(request, said, language) is not None
    except (ApiError, SafetyUnavailable, SarvamError):
        return False


def _bare(text: str) -> str:
    """Only letters, vowel signs and digits, so that full stops, spaces and capitals don't count as a change."""
    return "".join(c for c in text.casefold() if unicodedata.category(c)[0] in "LMN")


async def _checked_english(request: Request, message: Message) -> str | None:
    """The message in English, or None when the person needs real help instead.

    The danger check comes before the ordinary spending limit and has its own allowance, so reaching a
    limit does not hide the help screen. If even that allowance is gone, clear danger phrases still work
    and everything else is refused unmatched.
    """
    text = _text(message)
    language = written_in(text, message.language)  # the page could name another one, and miss a check
    try:
        if not message.safe_once and await _worrying(request, text, language):
            return None
        if language not in CAPTIONED and not message.safe_once:
            text_en = await _second_look(request, text, language)
            if text_en is not None:
                _spend(request, MATCHING_PAISE)
            return text_en
        _spend(request, text_paise(len(text)) + MATCHING_PAISE)
        return await request.app.state.client.translate(text, language, "en-IN")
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
    translated = state.settings.judge_in_english and language in CAPTIONED and language != "en-IN"
    cost = judge_paise(len(text)) + (text_paise(len(text)) if translated else 0)
    if not state.budget.allow_safety(request.state.network, cost, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    return await is_danger(state.client, text, language, state.settings)


async def _second_look(request: Request, text: str, language: str) -> str | None:
    """For the languages we have tested least: the message in English, or None when that shows danger.

    The person's ordinary allowance pays for the translation. When that is used up, a small separate allowance does,
    so that reaching a limit never hides the help screen. Only then is the message refused.
    """
    state, refused = request.app.state, None
    try:
        _spend(request, text_paise(len(text)))
    except ApiError as error:
        refused = error
        if not state.budget.allow_second_look(request.state.network, text_paise(len(text)), datetime.now(timezone.utc)):
            raise
    text_en = await state.client.translate(text, language, "en-IN")
    if await _worrying(request, text_en, "en-IN"):
        return None
    if refused:
        raise refused
    return text_en


def _spend(request: Request, paise: float) -> None:
    state = request.state
    if not request.app.state.budget.allow(state.browser_id, state.network, paise, datetime.now(timezone.utc)):
        raise ApiError("daily_limit")


def _network_room(request: Request, story_id: int) -> None:
    if request.app.state.budget.questions_today(request.state.network, story_id, datetime.now(timezone.utc)) >= PER_NETWORK:
        raise TooMany


def _published(request: Request, story_id: int) -> Story:
    found = request.app.state.stories.get(story_id)
    if found is None or found.status != "published" or (found.replies_to and not request.app.state.stories.answered_voice(found)):
        raise ApiError("gone")
    return found


def _published_clip(request: Request, clip_id: int) -> tuple[Story, Clip]:
    found = request.app.state.stories.clip(clip_id)
    if found is None:
        raise ApiError("gone")
    return _published(request, found.story_id), found


def _about(request: Request, story: Story, language: str | None) -> dict:
    store = request.app.state.stories
    return voices.row(store, story, language) | {
        "theme": story.theme, "answers": story.answers, "show_help": story.show_help,
        "mine": store.marks_by(story.id, request.state.browser_id)}


def _post(request: Request, story: Story, language: str | None) -> dict:
    """A voice in a list, ready to play and read. It has a translation only if someone already needed it, so a list costs nothing."""
    first = next(clip for clip in request.app.state.stories.clips(story.id) if clip.prompt == 1)  # nothing is public without it
    return _about(request, story, language) | {"clip": _shown(story, first, language)}


async def _story_view(request: Request, story: Story, language: str) -> dict:
    first = next((clip for clip in request.app.state.stories.clips(story.id) if clip.prompt == 1), None)
    if first is None:
        raise ApiError("gone")
    clip = await _clip_view(request, story, first, language)
    return _about(request, story, language) | {"takes_questions": QuestionStore.can_ask(story), "clip": clip,
                                               "responses": [_post(request, one, language) for one in request.app.state.stories.responses(story.id)]}


async def _translated(request: Request, story: Story, clip: Clip, language: str) -> Clip:
    """The clip with a caption in this language. The first listener who needs one pays for it, and it is kept for the next.

    Without money or an answer from Sarvam the story still opens, with the storyteller's own words.
    """
    own, store = clip.captions.get(story.language), request.app.state.stories
    said = " ".join(own.text.replace(MASK, " ").split()) if own else ""
    if language in clip.captions or not said:
        return clip
    try:
        _spend(request, text_paise(len(said)))
        caption = Caption(await request.app.state.client.translate(said, story.language, language), own.softened, False)
    except (ApiError, SarvamError):
        return clip
    _, now = _published_clip(request, clip.id)  # it may have been removed or corrected while we were waiting
    if now.captions.get(story.language) == own:
        store.keep_translation(clip.id, language, caption)
    return replace(clip, captions=clip.captions | {language: caption})


async def _clip_view(request: Request, story: Story, clip: Clip, language: str) -> dict:
    clip = await _translated(request, story, clip, language)
    return _shown(story, clip, language) | {"own_voice": own_voice.possible(story, clip, language)}


def _shown(story: Story, clip: Clip, language: str | None) -> dict:
    # The transcript is never sent: it may hold a word the speaker chose to beep.
    original, caption = clip.captions.get(story.language), clip.captions.get(language)
    return {
        "id": clip.id, "audio": f"/api/clips/{clip.id}/audio", "beeped": MASK in clip.transcript, "computer_voice": clip.computer_voice,
        "original": original and {"text": original.text, "language": story.language},
        "caption": caption and {"text": caption.text, "softened": caption.softened, "automatic": not caption.checked},
    }
