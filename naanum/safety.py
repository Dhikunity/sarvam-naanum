"""Decides whether someone may be in danger. Runs before anything else happens to their words."""

import json
import unicodedata
from pathlib import Path

from naanum.config import DANGER_THRESHOLD, Settings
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
    if has_danger_phrase(text):
        return True
    try:
        if settings.judge_in_english:
            text = await client.translate(text, language, "en-IN")
        return await client.yes_probability(text, QUESTION) >= DANGER_THRESHOLD
    except SarvamError as error:
        raise SafetyUnavailable from error
