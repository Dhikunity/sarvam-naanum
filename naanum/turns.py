"""One turn of a live talk: written down, checked, and only then translated for the other person."""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Literal

from naanum.audio import seconds, to_mp3
from naanum.config import LANGUAGES, Settings
from naanum.kindness import Choice, Verdict, check, choices, classify, masked, without
from naanum.publishing import Prepared, beeped
from naanum.safety import SafetyUnavailable, is_danger
from naanum.sarvam import Sarvam, SarvamError, Word


@dataclass(frozen=True)
class Stopped:
    """Nothing is delivered."""
    reason: Literal["danger", "hate", "unavailable", "silent", "language"]


@dataclass(frozen=True)
class Delivered:
    text: str  # in the language it was said in
    language: str
    caption: str  # in the listener's language
    audio: bytes | None = field(repr=False)  # None when it was typed
    typed: bool  # or the speaker chose another voice, so there is no sound
    beeped: bool
    softened: bool


async def check_turn(client: Sarvam, *, wav: bytes, typed: str, source: str, settings: Settings,
                     other_voice: bool = False) -> Prepared | Stopped:
    """The danger check comes first. If any check can't be made, the turn stops.

    With another voice, what was said goes on only as words, just as if it had been typed.
    """
    try:
        if typed:
            text, language, length = typed, _written_in(typed, source), None
            words = tuple(Word(word, None, None) for word in typed.split())
        else:
            heard = await client.transcribe(wav, words=True)
            if not heard.text:
                return Stopped("silent")
            text, words, language, length = heard.text, heard.words, heard.language or source, None if other_voice else seconds(wav)
            if language not in LANGUAGES:
                return Stopped("language")
        if await is_danger(client, text, language, settings):
            return Stopped("danger")
        verdict = await check(client, text, words)
        # Nobody listens before a live turn goes out, so one the filter isn't sure of has to be said another way.
        offered = () if verdict.kind == "unsure" else choices(verdict, words, length)
        if verdict.kind not in ("fine", "unsure"):
            # What would be sent instead is new, and partly written by a model that read a stranger's words.
            offered = await _still_fine(client, offered, words, verdict, language, settings, spoken=length is not None)
    except (SarvamError, SafetyUnavailable):
        return Stopped("unavailable")
    if verdict.kind == "hate":
        return Stopped("hate")
    return Prepared(text, language, words, verdict, False, offered, typed=length is None)


async def deliver_turn(client: Sarvam, prepared: Prepared, wav: bytes, choice: Choice, target: str) -> Delivered | Stopped:
    """Makes what the other person gets. A beeped word is in none of it."""
    if choice not in prepared.choices:
        raise ValueError("that choice was not offered")
    text = say = prepared.transcript
    if choice != "keep":
        text = say = _instead(choice, prepared.words, prepared.verdict)
    if choice == "beep":
        text = masked(prepared.words, prepared.verdict.word_indexes)
    try:
        caption = await client.translate(say, prepared.language, target)
    except SarvamError:
        return Stopped("unavailable")
    if prepared.language == target:
        caption = text
    sound = None
    if not prepared.typed:
        sound = await asyncio.to_thread(to_mp3, wav if choice == "keep" else beeped(wav, prepared))
    return Delivered(text, prepared.language, caption, sound, prepared.typed, choice != "keep", choice == "kinder")


def _instead(choice: Choice, words: tuple[Word, ...], verdict: Verdict) -> str:
    return verdict.kinder if choice == "kinder" else without(words, verdict.word_indexes)


async def _still_fine(client: Sarvam, offered: tuple[Choice, ...], words: tuple[Word, ...], verdict: Verdict,
                      language: str, settings: Settings, *, spoken: bool) -> tuple[Choice, ...]:
    """Only the choices whose own words pass both checks."""
    async def passes(choice: Choice) -> bool:
        said = _instead(choice, words, verdict)
        return not await is_danger(client, said, language, settings) and await classify(client, said) == "fine"

    passed = await asyncio.gather(*(passes(choice) for choice in offered))
    fine = tuple(choice for choice, ok in zip(offered, passed, strict=True) if ok)
    if spoken and "beep" in offered and "beep" not in fine:
        return ()  # kinder words are sent with the beeped recording, and that is still rough
    return fine


def _written_in(text: str, usual: str) -> str:
    """People may type a language that isn't their usual one. The script tells, except for Latin letters."""
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta-IN"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi-IN"
    return usual
