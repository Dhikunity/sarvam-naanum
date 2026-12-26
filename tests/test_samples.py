import json
from pathlib import Path

import pytest

from naanum.config import CAPTIONED
from naanum.db import connect
from naanum.publishing import load_samples
from naanum.sarvam import SarvamError
from naanum.stories import StoryStore

SAMPLES = Path("samples/stories.json")


@pytest.fixture
def store(tmp_path):
    return StoryStore(connect(tmp_path), tmp_path)


async def test_samples_are_published_and_always_labelled(fake, store):
    count = await load_samples(fake, store, SAMPLES)
    stories = store.published()
    responses = [r for s in stories for r in store.responses(s.id)]
    assert (count, len(stories), [store.answered_voice(r).nickname for r in responses]) == (19, 17, ["Sagar", "Kaveri"])
    assert all(r.is_sample for r in responses)
    hackathon = [s for s in stories if s.answers == "hackathon"]
    assert sorted((s.theme, s.language) for s in stories if s not in hackathon) == [(t, l) for t in ("abroad", "confidence", "exam", "job", "legal", "money", "motivation") for l in ("hi-IN", "ta-IN")]
    assert all(s.is_sample and s.consent_at is None and all(c.computer_voice for c in store.clips(s.id)) for s in stories)
    for clip in (clip for s in stories for clip in store.clips(s.id)):
        assert set(clip.captions) == {*CAPTIONED, store.get(clip.story_id).language}
    assert all([clip.prompt for clip in store.clips(s.id)] == ([1] if s in hackathon else [1, 2, 3, 4, 5, 6]) for s in stories)
    assert set(fake.called()) == {"speak"}


async def test_loading_twice_adds_nothing_and_costs_nothing(fake, store):
    await load_samples(fake, store, SAMPLES)
    before = len(fake.calls)
    assert await load_samples(fake, store, SAMPLES) == 0 and len(fake.calls) == before


async def test_a_half_loaded_sample_is_never_left_behind(fake, store):
    fake.fail_on = {"speak"}
    with pytest.raises(SarvamError):
        await load_samples(fake, store, SAMPLES)
    fake.fail_on = set()
    assert await load_samples(fake, store, SAMPLES) == 19 and len(store.published()) == 17


def test_samples_do_not_borrow_the_storyboard_people_and_stay_short():
    for sample in json.loads(SAMPLES.read_text()):
        assert sample["nickname"] not in ("Raahi", "Kadal")
        for clip in sample["clips"]:
            assert all(len(text.split()) <= 60 for text in clip["words"].values())
