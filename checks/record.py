"""Records the samples of one topic, so that they come with the app and nobody pays for them again.

Run: uv run python -m checks.record hackathon
It uses a little Sarvam credit, and only for voices that aren't recorded yet or whose words have changed.
"""

import asyncio
import json
import sys

from naanum.config import Settings
from naanum.publishing import recording
from naanum.sarvam import Sarvam
from naanum.web.admin import SAMPLES


async def main(topic: str) -> None:
    samples = json.loads(SAMPLES.read_text("utf-8"))
    first = {sample["nickname"] for sample in samples if sample.get("answers") == topic}
    chosen = [(sample, clip) for sample in samples if sample["nickname"] in first or sample.get("responds_to") in first for clip in sample["clips"]]
    wanted = {recording(SAMPLES, sample, clip): (clip["words"][sample["language"]], sample["language"]) for sample, clip in chosen}
    missing = {path: said for path, said in wanted.items() if not path.exists()}
    client = Sarvam(Settings.from_env().sarvam_api_key)
    try:
        for path, voice in zip(missing, await asyncio.gather(*(client.speak(*said) for said in missing.values())), strict=True):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(voice)
    finally:
        await client.close()
    print(f"{len(missing)} recorded, {len(wanted) - len(missing)} were there, {sum(len(words) for words, _ in missing.values())} letters read")


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
