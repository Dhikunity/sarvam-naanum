"""Records the samples, so that they come with the app and nobody pays for them again.

Run: uv run --env-file .env python -m checks.record
It uses a little Sarvam credit, and only for voices that aren't recorded yet or whose words have changed.
"""

import asyncio
import json
import subprocess
from pathlib import Path

from naanum.config import Settings
from naanum.publishing import recording
from naanum.sarvam import Sarvam
from naanum.web.admin import SAMPLES


def smaller(voice: bytes) -> bytes:
    """Half the size, and it sounds the same: a server fetches all of these each time it starts."""
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "mp3", "-i", "pipe:0", "-b:a", "64k", "-f", "mp3", "pipe:1"], input=voice, capture_output=True, check=True).stdout


async def main() -> None:
    samples = json.loads(SAMPLES.read_text("utf-8"))
    wanted = {recording(SAMPLES, sample, clip): (clip["words"][sample["language"]], sample["language"]) for sample in samples for clip in sample["clips"]}
    missing = {path: said for path, said in wanted.items() if not path.exists()}
    client = Sarvam(Settings.from_env().sarvam_api_key)
    free = asyncio.Semaphore(6)

    async def record(path: Path, words: str, language: str) -> None:
        async with free:
            voice = await client.speak(words, language)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(smaller(voice))  # each as soon as it is there, so that nothing is paid for twice

    try:
        await asyncio.gather(*(record(path, *said) for path, said in missing.items()))
    finally:
        await client.close()
    print(f"{len(missing)} recorded, {len(wanted) - len(missing)} were there, {sum(len(words) for words, _ in missing.values())} letters read")


if __name__ == "__main__":
    asyncio.run(main())
