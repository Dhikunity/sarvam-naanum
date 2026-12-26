"""Turns whatever a phone records into plain 16 kHz mono sound, and beeps words out of it."""

import io
import math
import os
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

from naanum.config import MAX_SECONDS

# Only real recordings. Playlist formats are left out because they can point at other files.
_FORMATS = "matroska,webm,mov,mp4,ogg,wav,mp3,aac"
# And only the kinds of sound that phones and browsers record. Pictures inside a file are never opened. Anyone can send
# a file made to break the program that reads it, so it gets as little to do as possible, and none of our keys.
_SOUNDS = "opus,libopus,vorbis,aac,mp3,mp3float,flac,alac,pcm_s16le,pcm_s16be,pcm_s24le,pcm_s32le,pcm_f32le,pcm_u8"


class BadAudio(Exception):
    """The upload is not a recording we can read."""


def _run(command: list, **more) -> bytes:
    where = {"PATH": os.environ.get("PATH", os.defpath)}
    return subprocess.run(command, check=True, capture_output=True, timeout=15, env=where, **more).stdout


def to_wav(data: bytes) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder, "in"), Path(folder, "out.wav")
        source.write_bytes(data)
        try:
            _run(
                ["ffmpeg", "-v", "error", "-nostdin", "-format_whitelist", _FORMATS, "-protocol_whitelist", "file",
                 "-codec_whitelist", _SOUNDS, "-vn", "-sn", "-dn", "-i", source, "-map", "0:a:0", "-t", str(MAX_SECONDS + 2), "-ar", "16000", "-ac", "1",
                 "-c:a", "pcm_s16le", target],
            )
            return target.read_bytes()
        except (subprocess.SubprocessError, FileNotFoundError) as error:
            raise BadAudio from error


def to_mp3(wav: bytes) -> bytes:
    """The kept copy: small, and playable on every phone."""
    return _run(["ffmpeg", "-v", "error", "-f", "wav", "-i", "pipe:0", "-b:a", "48k", "-f", "mp3", "pipe:1"], input=wav)


def can_convert() -> bool:
    """Whether ffmpeg works on this computer."""
    silence = io.BytesIO()
    with wave.open(silence, "wb") as sound:
        sound.setnchannels(1), sound.setsampwidth(2), sound.setframerate(16000)
        sound.writeframes(bytes(3200))
    try:
        return bool(to_mp3(silence.getvalue())) and bool(to_wav(silence.getvalue()))
    except (BadAudio, OSError, subprocess.SubprocessError):
        return False


def beginning(mp3: bytes) -> bytes:
    """The first 14 seconds of a kept copy: enough to copy a voice from, and under Sarvam's limit of 15."""
    return _run(["ffmpeg", "-v", "error", "-f", "mp3", "-i", "pipe:0", "-t", "14", "-c", "copy", "-f", "mp3", "pipe:1"], input=mp3)


def beep(wav: bytes, spans: list[tuple[float, float]]) -> bytes:
    """A copy with a tone in place of the sound in each span. Everything else stays exactly the same."""
    with wave.open(io.BytesIO(wav)) as sound:
        shape, rate = sound.getparams(), sound.getframerate()
        samples = array("h", sound.readframes(sound.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    fade = rate // 200  # 5 ms, so the tone doesn't click
    for start, end in spans:
        first, last = max(0, round(start * rate)), min(len(samples), round(end * rate))
        for i in range(first, last):
            loudness = 6000 * min(1, (i - first) / fade, (last - 1 - i) / fade)
            samples[i] = round(loudness * math.sin(2 * math.pi * 1000 * (i - first) / rate))
    if sys.byteorder == "big":
        samples.byteswap()
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setparams(shape)
        sound.writeframes(samples.tobytes())
    return out.getvalue()


def seconds(wav: bytes) -> float:
    with wave.open(io.BytesIO(wav)) as sound:
        return sound.getnframes() / sound.getframerate()
