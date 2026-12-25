"""Turns whatever a phone records into plain 16 kHz mono sound."""

import io
import subprocess
import tempfile
import wave
from pathlib import Path

from naanum.config import MAX_SECONDS

# Only real recordings. Playlist formats are left out because they can point at other files.
_FORMATS = "matroska,webm,mov,mp4,ogg,wav,mp3,aac"


class BadAudio(Exception):
    """The upload is not a recording we can read."""


def to_wav(data: bytes) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        source, target = Path(folder, "in"), Path(folder, "out.wav")
        source.write_bytes(data)
        try:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-format_whitelist", _FORMATS, "-protocol_whitelist", "file",
                 "-i", source, "-map", "0:a:0", "-t", str(MAX_SECONDS + 2), "-ar", "16000", "-ac", "1",
                 "-c:a", "pcm_s16le", target],
                check=True, capture_output=True, timeout=15,
            )
            return target.read_bytes()
        except (subprocess.SubprocessError, FileNotFoundError) as error:
            raise BadAudio from error


def to_mp3(wav: bytes) -> bytes:
    """The kept copy: small, and playable on every phone."""
    done = subprocess.run(["ffmpeg", "-v", "error", "-f", "wav", "-i", "pipe:0", "-b:a", "48k", "-f", "mp3", "pipe:1"],
                          input=wav, check=True, capture_output=True, timeout=15)
    return done.stdout


def seconds(wav: bytes) -> float:
    with wave.open(io.BytesIO(wav)) as sound:
        return sound.getnframes() / sound.getframerate()
