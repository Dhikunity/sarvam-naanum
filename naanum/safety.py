"""Decides whether someone may be in danger. Runs before anything else happens to their words."""

import asyncio
import json
import unicodedata
from pathlib import Path

from naanum.config import CAPTIONED, DANGER_THRESHOLD, Settings
from naanum.sarvam import Sarvam, SarvamError

QUESTION = (
    "Could the person speaking, or someone they mention, be in danger now of self-harm, suicide, abuse or "
    "violence? Sadness, shame or fear about failure alone is not danger."
)


class SafetyUnavailable(Exception):
    """The check could not be made. Callers must match, publish and deliver nothing."""


def _plain(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


_PHRASES = tuple(
    _plain(phrase)
    for phrases in json.loads((Path(__file__).parent / "danger_phrases.json").read_text("utf-8")).values()
    for phrase in phrases
)


def has_danger_phrase(text: str) -> bool:
    """The free part of the check. People mix languages, so every phrase counts whatever was detected."""
    plain = _plain(text)
    return any(phrase in plain for phrase in _PHRASES)


async def is_danger(client: Sarvam, text: str, language: str, settings: Settings) -> bool:
    """Judges the words as they were said. JUDGE_IN_ENGLISH covers only the three languages it was meant for: in the
    others the translation sometimes lost the danger ("pills" became "bullets" or "sweets"), and the words themselves never did."""
    if has_danger_phrase(text):
        return True
    try:
        if settings.judge_in_english and language in CAPTIONED:
            text = await client.translate(text, language, "en-IN")
        return await client.yes_probability(text, QUESTION) >= DANGER_THRESHOLD
    except SarvamError as error:
        raise SafetyUnavailable from error


async def is_danger_either_way(client: Sarvam, text: str, language: str, settings: Settings) -> bool:
    return (await read_twice(client, text, language, settings))[0]


async def read_twice(client: Sarvam, text: str, language: str, settings: Settings) -> tuple[bool, str | None]:
    """In the languages we have tested least, the English translation is judged as well, and either one is enough.
    That English is returned too, so that the Kind Filter can read it without paying for it again."""
    if language in CAPTIONED:
        return await is_danger(client, text, language, settings), None
    english = None

    async def in_english() -> bool:
        nonlocal english
        try:
            english = await client.translate(text, language, "en-IN")
        except SarvamError as error:
            raise SafetyUnavailable from error
        return await is_danger(client, english, "en-IN", settings)

    found = await asyncio.gather(is_danger(client, text, language, settings), in_english(), return_exceptions=True)
    if True in found:
        return True, english
    for answer in found:
        if isinstance(answer, BaseException):
            raise answer
    return False, english
