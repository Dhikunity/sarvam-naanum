"""One turn of a live talk: written down, checked, and only then translated for the other person."""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Literal

from naanum.audio import seconds, to_mp3
from naanum.config import LANGUAGES, Settings
from naanum.kindness import Choice, check, choices, masked, without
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
    typed: bool
    beeped: bool
    softened: bool


async def check_turn(client: Sarvam, *, wav: bytes, typed: str, source: str, settings: Settings) -> Prepared | Stopped:
    """The danger check comes first. If any check can't be made, the turn stops."""
    try:
        if typed:
            text, language, length = typed, _written_in(typed, source), None
            words = tuple(Word(word, None, None) for word in typed.split())
        else:
            heard = await client.transcribe(wav, words=True)
            if not heard.text:
                return Stopped("silent")
            text, words, language, length = heard.text, heard.words, heard.language or source, seconds(wav)
            if language not in LANGUAGES:
                return Stopped("language")
        if await is_danger(client, text, language, settings):
            return Stopped("danger")
        verdict = await check(client, text, words)
    except (SarvamError, SafetyUnavailable):
        return Stopped("unavailable")
    if verdict.kind == "hate":
        return Stopped("hate")
    # Nobody listens before a live turn goes out, so one the filter isn't sure of has to be said another way.
    offered = () if verdict.kind == "unsure" else choices(verdict, words, length)
    return Prepared(text, language, words, verdict, False, offered, typed=bool(typed))


async def deliver_turn(client: Sarvam, prepared: Prepared, wav: bytes, choice: Choice, target: str) -> Delivered | Stopped:
    """Makes what the other person gets. A beeped word is in none of it."""
    if choice not in prepared.choices:
        raise ValueError("that choice was not offered")
    text = say = prepared.transcript
    indexes = prepared.verdict.word_indexes
    if choice == "beep":
        text, say = masked(prepared.words, indexes), without(prepared.words, indexes)
    elif choice == "kinder":
        text = say = prepared.verdict.kinder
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


def _written_in(text: str, usual: str) -> str:
    """People may type a language that isn't their usual one. The script tells, except for Latin letters."""
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta-IN"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi-IN"
    return usual
