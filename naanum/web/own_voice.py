"""A storyteller's translations, read in a copy of their own voice. Only with their own yes, which they can take back."""

import asyncio
import subprocess
from collections.abc import Callable

from fastapi import Request, Response

from naanum.audio import beginning
from naanum.budget import text_paise
from naanum.config import OWN_VOICE
from naanum.kindness import MASK
from naanum.sarvam import SarvamError
from naanum.stories import Clip, Story
from naanum.web.errors import ApiError

MOST_LETTERS = 1000  # Sarvam's limit for one request


def possible(story: Story, clip: Clip, language: str) -> bool:
    """A sample, a typed answer or another voice has no voice of their own to copy."""
    theirs = not (story.is_sample or story.other_voice or clip.computer_voice)
    return bool(story.own_voice) and theirs and language in OWN_VOICE and language != story.language and language in clip.captions


async def read_out(request: Request, story: Story, clip: Clip, language: str, spend: Callable[[float], None]) -> Response:
    """The first person to ask pays for it, and it is kept for the next."""
    if not possible(story, clip, language):
        raise ApiError("gone")
    store, caption = request.app.state.stories, clip.captions[language].text
    sound = store.voice_in(clip.id, language)
    if sound is None:
        said = " ".join(caption.replace(MASK, " ").split())
        if not said or len(said) > MOST_LETTERS:
            raise ApiError("unavailable")
        spend(text_paise(len(said)))
        try:
            voice = await asyncio.to_thread(beginning, clip.audio.read_bytes())
            sound = await request.app.state.client.speak_as(voice, said, language)
        except (SarvamError, OSError, subprocess.SubprocessError):
            raise ApiError("unavailable") from None
        if not store.keep_voice(clip.id, language, caption, sound):  # they may have changed their mind while it was made
            raise ApiError("unavailable")
    return Response(sound, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"})
