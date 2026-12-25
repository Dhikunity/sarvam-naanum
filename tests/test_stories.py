import pytest

from naanum.db import connect
from naanum.stories import Caption, NotApproved, StoryStore

REAL = dict(nickname="Kavin", language="ta-IN", theme="exam", title_en="Failed a final exam", summary_en="Hid it from family")
CAPTIONS = {"ta-IN": Caption("நானும்", False, True), "hi-IN": Caption("मैं भी", False, False)}


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def store(data_dir):
    return StoryStore(connect(data_dir), data_dir)


def add(store, *, clips=1, **changes):
    story = store.add_story(**(REAL | {"consent_at": "2026-12-26"} | changes))
    for prompt in range(1, clips + 1):
        store.add_clip(story.id, prompt, b"sound", "நானும்", "They hid it", CAPTIONS)
    return story


def approve(store, story):
    store.teller_approves(story.id, revision=store.get(story.id).revision)


def publish(store, story, **options):
    approve(store, story)
    store.publish(story.id, revision=store.get(story.id).revision, **options)


def test_approved_story_with_consent_is_published(store):
    s = add(store)
    publish(store, s)
    assert [x.id for x in store.published()] == [s.id] and store.get(s.id).status == "published"


def test_story_needs_teller_approval(store):
    s = add(store)
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=store.get(s.id).revision)
    assert store.published() == []


def test_real_story_needs_consent(store):
    s = add(store, consent_at=None)
    approve(store, s)
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=store.get(s.id).revision)
    assert store.published() == []


def test_sample_needs_no_consent(store):
    s = add(store, consent_at=None, is_sample=True)
    publish(store, s)
    assert store.get(s.id).is_sample is True


def test_story_without_the_first_answer_cannot_be_approved(store):
    s = add(store, clips=0)
    with pytest.raises(NotApproved):
        approve(store, s)


def test_declined_story_cannot_be_published(store):
    s = add(store)
    approve(store, s)
    store.decline(s.id)
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=store.get(s.id).revision)


def test_new_clip_on_a_story_in_review_needs_approval_again(store):
    s = add(store)
    approve(store, s)
    store.add_clip(s.id, 2, b"new", "x", "x", CAPTIONS)
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=store.get(s.id).revision)


def test_published_story_refuses_unapproved_clips(store):
    s = add(store)
    publish(store, s)
    with pytest.raises(NotApproved):
        store.add_clip(s.id, 2, b"new", "x", "x", CAPTIONS)


def test_flagged_story_always_shows_help(store):
    s = add(store)
    store.flag(s.id)
    publish(store, s, show_help=False)
    assert store.get(s.id).show_help is True


def test_recording_an_answer_again_replaces_it(store, data_dir):
    s = add(store)
    store.add_clip(s.id, 1, b"better", "again", "again", CAPTIONS)
    clips = store.clips(s.id)
    assert len(clips) == 1 and clips[0].audio.read_bytes() == b"better"
    assert len(list(data_dir.rglob("*.mp3"))) == 1


def test_clips_come_back_in_order_with_captions(store):
    s = add(store, clips=0)
    for prompt in (3, 1):
        store.add_clip(s.id, prompt, b"sound", "நானும்", "They hid it", CAPTIONS)
    assert [c.prompt for c in store.clips(s.id)] == [1, 3]
    assert store.clips(s.id)[0].captions == CAPTIONS


def test_caption_can_be_corrected(store):
    s = add(store)
    clip = store.clips(s.id)[0]
    store.set_caption(clip.id, "hi-IN", Caption("मैं भी।", False, True))
    assert store.clip(clip.id).captions["hi-IN"] == Caption("मैं भी।", False, True)


def test_remove_deletes_every_file_and_row(store, data_dir):
    s, other = add(store, clips=2), add(store)
    publish(store, s)
    store.record_reach(s.id, "browser")
    clip = store.clips(s.id)[0]
    store.remove(s.id)
    assert len(list(data_dir.rglob("*.mp3"))) == 1
    assert store.get(s.id) is None and store.clip(clip.id) is None and store.by_token(s.token) is None
    assert store.clips(s.id) == [] and store.reach(s.id) == 0
    assert store.get(other.id) is not None


def test_removed_words_are_not_left_in_the_database_file(store, data_dir):
    s = add(store, clips=0)
    store.add_clip(s.id, 1, b"sound", "a very private sentence", "gist", CAPTIONS)
    store.remove(s.id)
    assert not any(b"a very private sentence" in f.read_bytes() for f in data_dir.rglob("*") if f.is_file())


def test_a_removed_storys_id_is_never_reused(store):
    s = add(store)
    store.remove(s.id)
    assert add(store).id != s.id


def test_reach_counts_a_browser_once(store):
    s = add(store)
    for browser in ("a", "a", "b"):
        store.record_reach(s.id, browser)
    assert store.reach(s.id) == 2


def test_reach_of_a_removed_story_is_ignored(store):
    store.record_reach(999, "a")
    assert store.reach(999) == 0


def test_token_is_long_private_and_finds_its_story(store):
    a, b = add(store), add(store)
    assert len(a.token) >= 32 and a.token != b.token and store.by_token(a.token).id == a.id
    assert a.token not in repr(a)


def test_feelings_are_totals(store):
    for answer in ("yes", "yes", "little"):
        store.record_feeling(answer)
    assert store.feelings() == {"yes": 2, "little": 1, "no": 0}


def test_stories_survive_a_restart(store, data_dir):
    s = add(store)
    again = StoryStore(connect(data_dir), data_dir)
    assert again.get(s.id) == store.get(s.id) and again.clips(s.id) == store.clips(s.id)


def test_admin_cannot_publish_a_version_they_did_not_review(store):
    s = add(store)
    approve(store, s)
    reviewed = store.get(s.id).revision
    store.add_clip(s.id, 1, b"changed", "x", "x", CAPTIONS)
    approve(store, s)
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=reviewed)
    assert store.published() == []


def test_corrected_caption_must_be_reviewed_again(store):
    s = add(store)
    approve(store, s)
    reviewed = store.get(s.id).revision
    store.set_caption(store.clips(s.id)[0].id, "hi-IN", Caption("changed", False, True))
    with pytest.raises(NotApproved):
        store.publish(s.id, revision=reviewed)


def test_teller_cannot_approve_a_version_they_did_not_hear(store):
    s = add(store)
    heard = store.get(s.id).revision
    store.add_clip(s.id, 1, b"changed", "x", "x", CAPTIONS)
    with pytest.raises(NotApproved):
        store.teller_approves(s.id, revision=heard)
