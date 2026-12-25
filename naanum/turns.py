"""One turn of a live talk: written down, checked, and only then translated for the other person."""

import asyncio
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from naanum.audio import seconds, to_mp3
from naanum.config import CAPTIONED, LANGUAGES, Settings
from naanum.kindness import Choice, check, choices, classify_twice, masked
from naanum.publishing import Prepared, beeped, instead, still_fine
from naanum.safety import SafetyUnavailable, is_danger, read_twice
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
                     other_voice: bool = False, pay_more: Callable[[int], None] = lambda letters: None) -> Prepared | Stopped:
    """The danger check comes first. If any check can't be made, the turn stops.

    With another voice, what was said goes on only as words, just as if it had been typed. `pay_more` is told how many
    letters need a translation that wasn't paid for: someone spoke another language than usual, or a rough word is replaced.
    """
    try:
        if typed:
            text, language, length = typed, written_in(typed, source), None
            words = tuple(Word(word, None, None) for word in typed.split())
        else:
            heard = await client.transcribe(wav, words=True, expected=source)
            if not heard.text:
                return Stopped("silent")
            text, words, language, length = heard.text, heard.words, heard.language or source, None if other_voice else seconds(wav)
            if language not in LANGUAGES:
                return Stopped("language")
        if source in CAPTIONED and language not in CAPTIONED:
            if await is_danger(client, text, language, settings):  # before any money is asked for
                return Stopped("danger")
            pay_more(len(text))
        danger, english = await read_twice(client, text, language, settings)
        if danger:
            return Stopped("danger")
        verdict = await check(client, text, words, language, english)
        # Nobody listens before a live turn goes out, so one the filter isn't sure of has to be said another way.
        offered = () if verdict.kind == "unsure" else choices(verdict, words, length)
        if verdict.kind not in ("fine", "unsure"):
            async def passes(said: str) -> bool:
                if language not in CAPTIONED:
                    pay_more(len(said))
                danger, english = await read_twice(client, said, language, settings)
                return not danger and await classify_twice(client, said, english) == "fine"

            offered = await still_fine(offered, words, verdict, passes, spoken=length is not None)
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
        text = say = instead(choice, prepared.words, prepared.verdict)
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


# Which languages are written in each script. The first is the usual guess. The same list is in static/languages.js.
_SCRIPTS = (
    ("\u0B80", "\u0BFF", ("ta-IN",)),
    ("\u0900", "\u097F", ("hi-IN", "mr-IN", "ne-IN", "kok-IN", "mai-IN", "doi-IN", "brx-IN", "sa-IN", "sd-IN", "ks-IN", "sat-IN")),
    ("\u0980", "\u09FF", ("bn-IN", "as-IN", "mni-IN", "sat-IN")),
    ("\u0A00", "\u0A7F", ("pa-IN",)),
    ("\u0A80", "\u0AFF", ("gu-IN",)),
    ("\u0B00", "\u0B7F", ("od-IN", "sat-IN")),
    ("\u0C00", "\u0C7F", ("te-IN",)),
    ("\u0C80", "\u0CFF", ("kn-IN",)),
    ("\u0D00", "\u0D7F", ("ml-IN",)),
    ("\u0600", "\u077F", ("ur-IN", "ks-IN", "sd-IN")),
    ("\u1C50", "\u1C7F", ("sat-IN",)),
    ("\uABC0", "\uABFF", ("mni-IN",)),
)


def written_in(text: str, usual: str) -> str:
    """People may type a language that isn't their usual one. The script tells, except for Latin letters.

    Many languages share a script, so someone who writes in their usual language's script is taken at their word.
    """
    # The full stop "।" belongs to Devanagari but is used in many scripts, so only letters and vowel signs count.
    seen = Counter(languages for c in text if c not in "।॥" for first, last, languages in _SCRIPTS if first <= c <= last)
    if not seen:
        return usual
    languages = seen.most_common(1)[0][0]
    return usual if usual in languages else languages[0]
