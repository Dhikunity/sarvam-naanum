"""Turns written words into published clips. Samples only, for now."""

import json
from pathlib import Path

from naanum.config import LANGUAGES
from naanum.sarvam import Sarvam
from naanum.stories import Caption, StoryStore


async def load_samples(client: Sarvam, store: StoryStore, path: Path) -> int:
    """Publishes the written samples, read by a computer voice. Skips any that are already there."""
    present = {story.nickname for story in store.published() if story.is_sample}
    added = 0
    for sample in json.loads(path.read_text()):
        if sample["nickname"] in present:
            continue
        # Every voice comes first, so a failure leaves nothing half made.
        voices = [await client.speak(clip["words"][sample["language"]], sample["language"]) for clip in sample["clips"]]
        story = store.add_story(
            nickname=sample["nickname"], language=sample["language"], theme=sample["theme"],
            title_en=sample["title_en"], summary_en=sample["summary_en"], is_sample=True, computer_voice=True)
        for clip, voice in zip(sample["clips"], voices, strict=True):
            words = clip["words"]
            # The words in the sample's own language are what is read out. The rest wait for a speaker to check them.
            captions = {lang: Caption(words[lang], False, lang == sample["language"]) for lang in LANGUAGES}
            store.add_clip(story.id, clip["prompt"], voice, words[sample["language"]], words["en-IN"], captions)
        revision = store.get(story.id).revision
        store.teller_approves(story.id, revision=revision)
        store.publish(story.id, revision=revision)
        added += 1
    return added
