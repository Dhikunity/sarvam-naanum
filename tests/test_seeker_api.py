import io
import wave

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.db import connect
from naanum.stories import Caption, StoryStore
from naanum.web.app import create_app

SHARE = {"text": "I failed my exam", "language": "en-IN"}


def wav(length=2.0):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"\x01\x00" * int(16000 * length))
    return out.getvalue()


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def conn(settings):
    return connect(settings.data_dir)


@pytest.fixture
def store(conn, settings):
    return StoryStore(conn, settings.data_dir)


@pytest.fixture
def api(settings, fake, conn):
    with TestClient(create_app(settings, fake, conn), base_url="https://testserver") as client:
        yield client


def add(store, *, published=True, **changes):
    fields = dict(nickname="Kavin", language="hi-IN", theme="exam", title_en="Failed", summary_en="Hid it", consent_at="2026-12-26")
    s = store.add_story(**(fields | changes))
    captions = {"hi-IN": Caption("उस ▇▇▇ ने", False, True), "en-IN": Caption("That man", True, False), "ta-IN": Caption("அந்த ஆள்", True, True)}
    store.add_clip(s.id, 1, b"sound-1", "rude original words", "gist", captions)
    store.add_clip(s.id, 2, b"sound-2", "rude original words", "gist", captions)
    if published:
        store.teller_approves(s.id, revision=store.get(s.id).revision)
        store.publish(s.id, revision=store.get(s.id).revision)
    return s


@pytest.fixture
def story(store):
    return add(store)


def hear(api, audio=None):
    return api.post("/api/hear", files={"audio": ("a.wav", wav() if audio is None else audio, "audio/wav")})


def test_hear_returns_words_and_language(api, fake):
    fake.transcript, fake.language = "நானும்", "ta-IN"
    assert hear(api).json() == {"text": "நானும்", "language": "ta-IN"}


@pytest.mark.parametrize("audio", [wav(0.3), b"broken", b""])
def test_silent_or_unreadable_recording(api, fake, audio):
    assert hear(api, audio).json()["code"] == "silent" and fake.calls == []


def test_recording_without_words(api, fake):
    fake.transcript = ""
    assert hear(api).json()["code"] == "silent"


def test_31_seconds_is_refused(api, fake):
    assert hear(api, wav(31)).json()["code"] == "too_long" and fake.calls == []


def test_huge_upload_is_refused(api, fake):
    assert hear(api, b"x" * 6_000_000).json()["code"] == "too_long" and fake.calls == []


@pytest.mark.parametrize("language", ["mr-IN", None])
def test_other_language_is_refused(api, fake, language):
    fake.language = language
    assert hear(api).json()["code"] == "language"


def test_seeker_audio_is_not_kept(api, settings):
    before = sorted(settings.data_dir.rglob("*"))
    hear(api)
    assert sorted(settings.data_dir.rglob("*")) == before


def test_share_finds_a_story_in_the_seekers_language(api, fake, story):
    fake.scores = {f"s{story.id}": 0.9, "none": 0.1}
    body = api.post("/api/share", json=SHARE).json()
    assert body["result"] == "story" and body["story"]["nickname"] == "Kavin"
    clip = body["story"]["clip"]
    assert clip["caption"] == {"text": "That man", "softened": True, "automatic": True}
    assert clip["original"] == {"text": "उस ▇▇▇ ने", "language": "hi-IN"}


def test_private_fields_and_unsoftened_words_never_leave(api, fake, story):
    fake.scores = {f"s{story.id}": 0.9, "none": 0.1}
    reply = api.post("/api/share", json=SHARE).text + api.get(f"/api/stories/{story.id}?lang=ta-IN").text
    for private in (story.token, "rude original words", "consent", "flagged", str(story.summary_en)):
        assert private not in reply


def test_no_match_offers_the_closest_as_different(api, fake, story):
    fake.scores = {f"s{story.id}": 0.2, "none": 0.8}
    body = api.post("/api/share", json=SHARE).json()
    assert body["result"] == "none" and body["closest"]["id"] == story.id and "story" not in body


def test_danger_returns_help_and_never_matches(api, fake, story):
    fake.yes = 0.9
    assert api.post("/api/share", json=SHARE).json() == {"result": "help"}
    assert "choose" not in fake.called() and "translate" not in fake.called()


def test_danger_in_a_question_returns_help(api, fake, story):
    fake.yes = 0.9
    assert api.post(f"/api/stories/{story.id}/ask", json=SHARE).json() == {"result": "help"}
    assert "choose" not in fake.called()


@pytest.mark.parametrize("path", ["/api/share", "/api/stories/1/ask"])
def test_safety_failure_matches_nothing(api, fake, story, path):
    fake.fail_on = {"yes_probability"}
    reply = api.post(path, json=SHARE)
    assert reply.status_code == 503 and reply.json()["code"] == "unavailable" and "choose" not in fake.called()


def test_safe_once_covers_one_message_only(api, fake, story):
    fake.yes, fake.scores = 0.9, {f"s{story.id}": 0.9, "none": 0.1}
    assert api.post("/api/share", json=SHARE | {"safe_once": True}).json()["result"] == "story"
    assert api.post("/api/share", json=SHARE).json()["result"] == "help"


def test_question_plays_that_persons_own_clip(api, fake, store, story):
    second = store.clips(story.id)[1]
    fake.scores = {f"c{store.clips(story.id)[0].id}": 0.1, f"c{second.id}": 0.8, "none": 0.1}
    body = api.post(f"/api/stories/{story.id}/ask", json=SHARE).json()
    assert body["result"] == "clip" and body["clip"]["id"] == second.id


def test_unanswered_question_invents_nothing(api, fake, store, story):
    fake.scores = {f"c{c.id}": 0.1 for c in store.clips(story.id)} | {"none": 0.8}
    assert api.post(f"/api/stories/{story.id}/ask", json=SHARE).json() == {"result": "unanswered"}
    assert "complete_json" not in fake.called()


def test_unpublished_story_is_hidden_everywhere(api, fake, store):
    draft = add(store, published=False)
    clip = store.clips(draft.id)[0]
    assert api.get(f"/api/stories/{draft.id}?lang=en-IN").status_code == 404
    assert api.get(f"/api/clips/{clip.id}/audio").status_code == 404
    assert api.post(f"/api/stories/{draft.id}/ask", json=SHARE).status_code == 404
    api.post(f"/api/stories/{draft.id}/reached")
    assert store.reach(draft.id) == 0
    assert api.post("/api/share", json=SHARE).json() == {"result": "none"}


def test_removed_story_says_gone(api, store, story):
    clip = store.clips(story.id)[0]
    assert api.get(f"/api/clips/{clip.id}/audio").content == b"sound-1"
    store.remove(story.id)
    for reply in (api.post(f"/api/stories/{story.id}/ask", json=SHARE), api.get(f"/api/clips/{clip.id}/audio")):
        assert reply.status_code == 404 and reply.json()["code"] == "gone"


def test_story_audio_is_not_cached_so_removal_works(api, store, story):
    reply = api.get(f"/api/clips/{store.clips(story.id)[0].id}/audio")
    assert reply.headers["content-type"] == "audio/mpeg" and "no-store" in reply.headers["cache-control"]


def test_browser_limit_leaves_stories_playable(settings, fake, conn, store, story):
    tight = Settings(data_dir=settings.data_dir, browser_limit_paise=6)
    fake.language, fake.scores = "ta-IN", {f"s{story.id}": 0.9, "none": 0.1}
    share = SHARE | {"language": "ta-IN"}  # 3.2 paise to translate, 2 to match
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as api:
        assert api.post("/api/share", json=share).status_code == 200
        reply = api.post("/api/share", json=share)
        assert reply.status_code == 429 and reply.json()["code"] == "daily_limit"
        assert api.get(f"/api/clips/{store.clips(story.id)[0].id}/audio").status_code == 200
        fake.yes = 0.9
        assert api.post("/api/share", json=share).json() == {"result": "help"}


def test_reach_counts_a_browser_once(api, store, story):
    for _ in range(3):
        assert api.post(f"/api/stories/{story.id}/reached").status_code == 204
    assert store.reach(story.id) == 1


def test_browser_cookie_is_private(api, story):
    cookie = api.post(f"/api/stories/{story.id}/reached").headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie


def test_feeling_is_counted(api, store):
    assert api.post("/api/feeling", json={"answer": "yes"}).status_code == 204
    assert store.feelings()["yes"] == 1


@pytest.mark.parametrize("change,code", [({"text": "x" * 501}, "too_long"), ({"text": "  "}, "silent"), ({"language": "mr-IN"}, "language"), ({"text": None}, "invalid")])
def test_bad_messages_get_a_plain_reason(api, fake, change, code):
    reply = api.post("/api/share", json=SHARE | change)
    assert reply.json()["code"] == code and reply.status_code in (400, 413, 422) and fake.calls == []


def test_nothing_a_person_says_is_logged(api, fake, story, caplog):
    fake.fail_on = {"choose"}
    with caplog.at_level("DEBUG"):
        api.post("/api/share", json=SHARE)
    assert "I failed my exam" not in caplog.text


def test_new_cookies_do_not_give_more_money(settings, fake, conn, story):
    tight = Settings(data_dir=settings.data_dir, browser_limit_paise=1000, network_limit_paise=6)
    fake.language, fake.scores = "ta-IN", {f"s{story.id}": 0.9, "none": 0.1}
    share = SHARE | {"language": "ta-IN"}
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as api:
        assert api.post("/api/share", json=share).status_code == 200
        api.cookies.clear()
        assert api.post("/api/share", json=share).json()["code"] == "daily_limit"


def test_when_safety_checks_run_out_nothing_is_matched_but_clear_danger_still_gets_help(settings, fake, conn, story):
    broke = Settings(data_dir=settings.data_dir, safety_limit_paise=0)
    with TestClient(create_app(broke, fake, conn), base_url="https://testserver") as api:
        assert api.post("/api/share", json=SHARE).json()["code"] == "daily_limit" and fake.calls == []
        assert api.post("/api/share", json=SHARE | {"text": "I want to die"}).json() == {"result": "help"}


def test_upload_without_a_declared_size_is_cut_off(api, fake):
    def endless():
        yield b'--x\r\nContent-Disposition: form-data; name="audio"; filename="a"\r\n\r\n'
        for _ in range(100):
            yield b"x" * 100_000
    reply = api.post("/api/hear", content=endless(), headers={"content-type": "multipart/form-data; boundary=x"})
    assert reply.status_code == 413 and reply.json()["code"] == "too_long" and fake.calls == []


def test_refusals_after_sharing_carry_the_help_link(settings, fake, conn, api):
    fake.fail_on = {"yes_probability"}
    assert api.post("/api/share", json=SHARE).json()["show_help"] is True
    broke = Settings(data_dir=settings.data_dir, safety_limit_paise=0)
    with TestClient(create_app(broke, fake, conn), base_url="https://testserver") as other:
        assert other.post("/api/share", json=SHARE).json()["show_help"] is True


def test_made_up_addresses_do_not_give_more_money(settings, fake, conn, story):
    tight = Settings(data_dir=settings.data_dir, network_limit_paise=6, proxy_hops=1)
    fake.scores = {f"s{story.id}": 0.9, "none": 0.1}
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as api:
        codes = []
        for fake_ip in ("1.1.1.1", "2.2.2.2"):
            api.cookies.clear()
            codes.append(api.post("/api/share", json=SHARE, headers={"x-forwarded-for": f"{fake_ip}, 203.0.113.7"}).status_code)
    assert codes == [200, 429]
