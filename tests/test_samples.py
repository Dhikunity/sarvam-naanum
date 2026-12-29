import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from naanum.config import CAPTIONED, Settings
from naanum.db import connect
from naanum.publishing import load_samples, preload
from naanum.sarvam import SarvamError
from naanum.stories import StoryStore

SAMPLES = Path("samples/stories.json")


@pytest.fixture
def store(tmp_path):
    return StoryStore(connect(tmp_path), tmp_path)


@pytest.fixture
def unrecorded(tmp_path):
    """The samples as they are before anybody has recorded them."""
    return Path(shutil.copy(SAMPLES, tmp_path / "stories.json"))


async def test_samples_are_published_and_always_labelled(fake, store, unrecorded):
    count = await load_samples(fake, store, unrecorded)
    stories = store.published()
    responses = [r for s in stories for r in store.responses(s.id)]
    assert (count, len(stories), [store.answered_voice(r).nickname for r in responses]) == (35, 32, ["Mizhi", "Sagar", "Kaveri"])
    assert all(r.is_sample for r in responses)
    quick = [s for s in stories if s.answers]
    assert sorted((s.theme, s.language) for s in stories if s not in quick) == [(t, l) for t in ("abroad", "confidence", "exam", "job", "legal", "money", "motivation") for l in ("hi-IN", "ta-IN")]
    assert all(s.is_sample and s.consent_at is None and all(c.computer_voice for c in store.clips(s.id)) for s in stories)
    for clip in (clip for s in stories for clip in store.clips(s.id)):
        assert set(clip.captions) == {*CAPTIONED, store.get(clip.story_id).language}
    assert all([clip.prompt for clip in store.clips(s.id)] == ([1] if s in quick else [1, 2, 3, 4, 5, 6]) for s in stories)
    assert set(fake.called()) == {"speak"}


async def test_loading_twice_adds_nothing_and_costs_nothing(fake, store):
    await load_samples(fake, store, SAMPLES)
    before = len(fake.calls)
    assert await load_samples(fake, store, SAMPLES) == 0 and len(fake.calls) == before


async def test_a_half_loaded_sample_is_never_left_behind(fake, store, unrecorded):
    fake.fail_on = {"speak"}
    with pytest.raises(SarvamError):
        await load_samples(fake, store, unrecorded)
    fake.fail_on = set()
    assert await load_samples(fake, store, unrecorded) == 35 and len(store.published()) == 32


def test_samples_do_not_borrow_the_storyboard_people_and_stay_short():
    for sample in json.loads(SAMPLES.read_text()):
        assert sample["nickname"] not in ("Raahi", "Kadal")
        for clip in sample["clips"]:
            assert all(len(text.split()) <= 60 for text in clip["words"].values())


HACKATHON = ["Mizhi", "Tuli", "Chiguru", "Asha", "Sagar", "Kaveri", "Jugnu", "Tara"]
FEELINGS = ["Thendral", "Dhoop", "Minchu", "Lahari", "Chingari", "Mazha", "Shiuli", "Mogra", "Vennela", "Pepper"]  # thankful, healing, nervous, calm, angry, joyful, missing someone, proud, in love, joking


def length(sound):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", sound], capture_output=True, check=True, text=True).stdout)


def names(store):
    return [s.nickname for s in store.all() if s.is_sample]


def test_everything_is_full_from_the_start_and_costs_nothing(store):
    """There is no Sarvam here to call: the recordings come with the app."""
    assert preload(store, SAMPLES) == 35
    stories = store.published()
    others = [s for s in stories if not s.answers]
    assert len(others) == 14 and {s.theme for s in others} == {"exam", "job", "money", "confidence", "legal", "motivation", "abroad"}
    for story in others:
        assert len(store.clips(story.id)) == 6
        for clip in store.clips(story.id):
            assert clip.computer_voice and 1 < length(clip.audio) <= 28
    stories = [s for s in stories if s not in others]
    assert [s.nickname for s in stories if s.answers == "hackathon"] == HACKATHON and all(s.is_sample for s in stories)
    assert [s.nickname for s in stories if s.answers != "hackathon"] == FEELINGS
    assert {s.nickname: [r.nickname for r in store.responses(s.id)] for s in stories if store.responses(s.id)} == {"Mizhi": ["Disha"], "Sagar": ["Nila"], "Kaveri": ["Meher"]}
    for story in stories:
        [clip] = store.clips(story.id)
        assert clip.computer_voice and 3 < length(clip.audio) <= 28
    assert len({s.language for s in store.all()}) == 11  # every language Sarvam can speak


def test_the_feed_opens_with_a_mix_of_feelings(store):
    """The newest is shown first, so these come before the longer stories about hard times."""
    from naanum import voices
    preload(store, SAMPLES)
    topic = voices.about(store, "hackathon", "other")
    assert [s.nickname for s in topic] == HACKATHON[::-1]
    assert [s.nickname for s in voices.others(store, topic)][:len(FEELINGS)] == FEELINGS[::-1]


def test_every_happy_topic_in_find_has_someone_to_hear(store):
    preload(store, SAMPLES)
    of = lambda theme: [s.nickname for s in store.published() if s.theme == theme]
    assert (of("smile"), of("wins"), of("food")) == (["Mazha", "Vennela"], ["Mogra"], ["Lahari", "Shiuli", "Pepper"])


def test_a_sample_that_is_already_there_moves_to_its_new_topic(store):
    """The app that is online has these already. A restart must not leave the new topics empty."""
    preload(store, SAMPLES)
    [mazha] = [s for s in store.all() if s.nickname == "Mazha"]
    store.retag(mazha.id, "other", "open")
    assert preload(store, SAMPLES) == 0
    moved = store.get(mazha.id)
    assert (moved.theme, moved.answers, moved.status, moved.revision) == ("smile", "smile", "published", mazha.revision)


def test_a_real_voice_with_the_name_of_a_sample_is_left_alone(store):
    real = store.add_story(nickname="Mazha", language="ml-IN", theme="job", title_en="t", summary_en="s", consent_at="2026-12-29")
    preload(store, SAMPLES)
    assert store.get(real.id).theme == "job"


def test_a_restart_adds_nothing_and_a_removed_sample_stays_removed(store):
    preload(store, SAMPLES)
    store.remove(next(s.id for s in store.all() if s.nickname == "Tuli"))
    assert preload(store, SAMPLES) == 0 and "Tuli" not in names(store)


async def test_samples_the_administrator_loaded_are_not_added_again(fake, store):
    await load_samples(fake, store, SAMPLES)
    assert preload(store, SAMPLES) == 0 and len(names(store)) == 35


async def test_loading_the_rest_never_pays_for_a_voice_that_comes_with_the_app(fake, store):
    preload(store, SAMPLES)
    assert await load_samples(fake, store, SAMPLES) == 0
    for story in store.all():
        store.remove(story.id)
    assert await load_samples(fake, store, SAMPLES) == 35 and fake.calls == []  # the administrator can bring them back for nothing


def test_changed_words_are_never_said_by_the_old_recording(store, tmp_path):
    changed = tmp_path / "samples"
    shutil.copytree(SAMPLES.parent, changed)
    text = (changed / "stories.json").read_text("utf-8")
    [kaveri] = [clip["words"]["ta-IN"] for s in json.loads(text) if s["nickname"] == "Kaveri" for clip in s["clips"]]
    (changed / "stories.json").write_text(text.replace(kaveri, "வேற வார்த்தைகள்."), "utf-8")
    preload(store, changed / "stories.json")
    assert "Kaveri" not in names(store) and "Meher" not in names(store)  # nobody responds to a voice that isn't there


@pytest.mark.parametrize("bucket", ["", "voices"])
def test_the_real_app_starts_with_them(monkeypatch, tmp_path, bucket):
    from test_keep import SIGNED, Shelf
    from naanum.web import app as web_app
    shelf = Shelf()
    monkeypatch.setattr(web_app.Settings, "from_env", lambda: Settings(data_dir=tmp_path, proxy_hops=0, bucket=bucket or None))
    monkeypatch.setattr(web_app, "opener", lambda _: shelf)
    with TestClient(web_app.production(), base_url="https://testserver", headers=SIGNED) as web:
        voices = web.get("/api/voices?question=hackathon&lang=en-IN").json()["voices"]
        assert [v["nickname"] for v in voices] == HACKATHON[::-1]
        assert web.get(voices[0]["clip"]["audio"]).status_code == 200
    if bucket:  # they are kept like everything else, and a new server finds them there
        assert len([name for name in shelf.files if name.startswith("audio/")]) == 21 + 14 * 6
