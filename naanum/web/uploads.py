"""Reads an uploaded recording, or says plainly why it can't be used."""

import asyncio

from fastapi import UploadFile

from naanum.audio import BadAudio, seconds, to_wav
from naanum.config import MAX_SECONDS
from naanum.web.errors import ApiError


async def read_recording(audio: UploadFile) -> tuple[bytes, float]:
    """The sound as 16 kHz WAV, and its length in seconds."""
    try:
        wav = await asyncio.to_thread(to_wav, await audio.read())
    except BadAudio:
        raise ApiError("silent") from None
    length = seconds(wav)
    if length < 0.5:
        raise ApiError("silent")
    if length > MAX_SECONDS:
        raise ApiError("too_long")
    return wav, length
