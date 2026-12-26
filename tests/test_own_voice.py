"""A storyteller's own voice in the listener's language. Only with their own yes, and never without a label."""

import pytest

from naanum.audio import beginning, seconds, to_mp3, to_wav
from naanum.db import connect
from naanum.stories import Caption, StoryStore
from tests.helpers import add, wav


@pytest.fixture(autouse=True)
def short_clips(monkeypatch):
    """The stored sound in these tests isn't real, so there is nothing to cut."""
    monkeypatch.setattr("naanum.web.own_voice.beginning", lambda mp3: b"start of " + mp3)


@pytest.fixture
def agreed(store):
    story = add(store, transcript="plain")
    store.allow_own_voice(story.id, "2026-12-26")
    return story


def hear(api, clip, lang="ta-IN"):
    return api.post(f"/api/clips/{clip.id}/voice?lang={lang}")


def key(story):
    return {"X-Naanum-Story": story.token}


def offered(api, story, lang="ta-IN"):
    return api.get(f"/api/stories/{story.id}?lang={lang}").json()["clip"]["own_voice"]


# ---------- listeners

def test_with_their_yes_the_translation_is_heard_in_their_own_voice(api, fake, store, agreed):
    clip = store.clips(agreed.id)[0]
    assert offered(api, agreed)
    heard = hear(api, clip)
    assert (heard.status_code, heard.content, heard.headers["content-type"]) == (200, "as them: அந்த ஆள்".encode(), "audio/mpeg")
    assert "no-store" in heard.headers["cache-control"]
    assert fake.calls[-1] == ("speak_as", (b"start of sound-1", "அந்த ஆள்", "ta-IN"))


def test_without_their_yes_their_voice_is_never_copied(api, fake, store, story):
    assert not offered(api, story)
    assert hear(api, store.clips(story.id)[0]).json()["code"] == "gone" and "speak_as" not in fake.called()


@pytest.mark.parametrize("changes", [{"is_sample": True}, {"other_voice": True}])
def test_there_is_no_voice_of_their_own_to_copy(api, fake, store, changes):
    story = add(store, **changes)
    store.allow_own_voice(story.id, "2026-12-26")
    assert not offered(api, story) and hear(api, store.clips(story.id)[0]).status_code == 404 and "speak_as" not in fake.called()


def test_an_answer_read_by_a_computer_voice_is_not_copied(api, fake, store):
    story = add(store, published=False)
    store.add_clip(story.id, 1, b"computer", "typed", "gist", {"hi-IN": Caption("क", False, True), "ta-IN": Caption("அ", False, False)}, computer_voice=True)
    store.allow_own_voice(story.id, "2026-12-26")
    store.teller_approves(story.id, revision=store.get(story.id).revision)
    store.publish(story.id, revision=store.get(story.id).revision)
    assert not offered(api, story) and hear(api, store.clips(story.id)[0]).status_code == 404


@pytest.mark.parametrize("lang", ["hi-IN", "ur-IN", "brx-IN"])
def test_only_languages_the_copy_can_speak_and_never_the_one_they_spoke(api, fake, store, agreed, lang):
    assert not offered(api, agreed, lang) and hear(api, store.clips(agreed.id)[0], lang).status_code == 404


def test_a_language_nobody_asked_for_before_is_translated_first(api, fake, store, agreed):
    assert offered(api, agreed, "te-IN")
    assert hear(api, store.clips(agreed.id)[0], "te-IN").content.decode().startswith("as them: [te-IN]")


def test_it_is_made_once_and_kept_for_the_next_listener(api, fake, store, agreed):
    clip = store.clips(agreed.id)[0]
    assert hear(api, clip).content == hear(api, clip).content and fake.called().count("speak_as") == 1


def test_a_corrected_translation_is_read_again(api, fake, store, agreed):
    clip = store.clips(agreed.id)[0]
    hear(api, clip)
    store.set_caption(clip.id, "ta-IN", Caption("அந்த மனுஷன்", False, True))
    assert hear(api, clip).content == "as them: அந்த மனுஷன்".encode()


def test_a_failure_says_so_and_keeps_nothing(api, fake, store, agreed):
    fake.fail_on = {"speak_as"}
    clip = store.clips(agreed.id)[0]
    assert hear(api, clip).json()["code"] == "unavailable" and store.voice_in(clip.id, "ta-IN") is None


def test_the_hidden_word_is_never_said(api, fake, store, agreed):
    clip = store.clips(agreed.id)[0]
    store.set_caption(clip.id, "ta-IN", Caption("அந்த ▇▇▇ ஆள்", False, True))
    hear(api, clip)
    assert fake.calls[-1][1][1] == "அந்த ஆள்"


def test_too_long_to_read_is_refused_before_paying(api, fake, store, agreed):
    clip = store.clips(agreed.id)[0]
    store.set_caption(clip.id, "ta-IN", Caption("அ" * 1001, False, True))
    assert hear(api, clip).json()["code"] == "unavailable" and "speak_as" not in fake.called()


def test_a_yes_taken_back_meanwhile_counts(api, fake, store, agreed, monkeypatch):
    clip = store.clips(agreed.id)[0]

    async def speak_as(voice, text, language):
        store.allow_own_voice(agreed.id, None)
        return b"too late"

    monkeypatch.setattr(fake, "speak_as", speak_as)
    assert hear(api, clip).status_code != 200 and store.voice_in(clip.id, "ta-IN") is None


def test_an_unpublished_story_has_no_voice(api, store):
    story = add(store, published=False)
    store.allow_own_voice(story.id, "2026-12-26")
    assert hear(api, store.clips(story.id)[0]).json()["code"] == "gone"


# ---------- storytellers

def begin(api, **more):
    body = {"nickname": "Kadal", "language": "hi-IN", "theme": "exam", "adult": True, "consent": True}
    return api.post("/api/teller", json=body | more).json()["token"]


def test_it_is_off_until_they_say_yes(api, store):
    assert store.by_token(begin(api)).own_voice is None
    assert store.by_token(begin(api, own_voice=True)).own_voice.startswith("20")
    assert store.by_token(begin(api, own_voice=True, other_voice=True)).own_voice is None  # their voice isn't kept at all


def test_they_can_change_their_mind_at_any_time_and_every_copy_goes(api, store, agreed):
    clip = store.clips(agreed.id)[0]
    hear(api, clip)
    assert api.put("/api/teller/own-voice", headers=key(agreed), json={"allowed": False}).json() == {"own_voice": False}
    assert store.voice_in(clip.id, "ta-IN") is None and hear(api, clip).status_code == 404
    assert api.put("/api/teller/own-voice", headers=key(agreed), json={"allowed": True}).json() == {"own_voice": True}
    assert store.get(agreed.id).status == "published" and offered(api, agreed)


def test_nobody_else_can_say_yes_for_them(api, store, story):
    assert api.put("/api/teller/own-voice", json={"allowed": True}).status_code == 404
    assert api.put("/api/teller/own-voice", headers={"X-Naanum-Story": "guess"}, json={"allowed": True}).status_code == 404
    assert store.get(story.id).own_voice is None


def test_they_can_hear_themselves_before_sharing(api, fake, store):
    story = add(store, published=False, transcript="plain")
    clip, ask = store.clips(story.id)[0], lambda: api.post(f"/api/teller/clips/{store.clips(story.id)[0].id}/voice?lang=ta-IN", headers=key(story))
    assert ask().status_code == 404
    store.allow_own_voice(story.id, "2026-12-26")
    assert ask().content == "as them: அந்த ஆள்".encode()
    assert api.get("/api/teller", headers=key(story)).json()["own_voice"] is True


def test_they_cannot_hear_anyone_elses(api, store, agreed):
    other = add(store, nickname="Other")
    assert api.post(f"/api/teller/clips/{store.clips(agreed.id)[0].id}/voice?lang=ta-IN", headers=key(other)).status_code == 404


# ---------- what is kept

def test_removing_the_story_removes_every_copy_from_the_file(api, store, settings, conn, agreed):
    hear(api, store.clips(agreed.id)[0])
    store.remove(agreed.id)
    assert conn.execute("SELECT COUNT(*) FROM voiced").fetchone()[0] == 0
    assert b"as them" not in (settings.data_dir / "naanum.db").read_bytes()


def test_a_new_recording_removes_the_old_copy(api, fake, store):
    story = add(store, published=False, transcript="plain")
    store.allow_own_voice(story.id, "2026-12-26")
    clip = store.clips(story.id)[0]
    api.post(f"/api/teller/clips/{clip.id}/voice?lang=ta-IN", headers=key(story))
    store.add_clip(story.id, 1, b"again", "new", "gist", {"hi-IN": Caption("क", False, True)})
    assert store.voice_in(clip.id, "ta-IN") is None


def test_a_corrected_original_removes_every_copy(store, agreed):
    clip = store.clips(agreed.id)[0]
    assert store.keep_voice(clip.id, "ta-IN", "அந்த ஆள்", b"copy") and store.voice_in(clip.id, "ta-IN") == b"copy"
    store.set_caption(clip.id, "hi-IN", Caption("नया", False, True))
    assert store.voice_in(clip.id, "ta-IN") is None


def test_an_older_database_still_opens_and_nobody_has_said_yes(tmp_path):
    conn = connect(tmp_path)
    old = add(StoryStore(conn, tmp_path))
    conn.execute("ALTER TABLE story DROP COLUMN own_voice")
    conn.commit(), conn.close()
    assert StoryStore(connect(tmp_path), tmp_path).get(old.id).own_voice is None


def test_only_the_beginning_of_a_recording_is_sent():
    assert 13 < seconds(to_wav(beginning(to_mp3(wav(28))))) < 15
    assert 2 < seconds(to_wav(beginning(to_mp3(wav(3))))) < 4
