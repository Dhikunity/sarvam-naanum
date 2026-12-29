"""Quick voices: one answer to a question everybody gets. They go through every check and approval a story does."""

import asyncio
import re
from datetime import datetime, timedelta, timezone

import pytest

from naanum.db import connect
from naanum.publishing import describe, load_samples, with_prompt
from naanum.stories import Caption
from naanum.voices import QUESTIONS, todays
from naanum.web.admin import SAMPLES
from naanum.sarvam import Word
from tests.helpers import FINE, rough_if, rough_word, wav

AGREED = {"nickname": "Selvi", "language": "ta-IN", "answers": "first_job", "adult": True, "consent": True}


@pytest.fixture(autouse=True)
def tamil(fake):
    fake.transcript, fake.language, fake.scores = "பொறுமை முக்கியம்", "ta-IN", FINE
    fake.json = {"gist": "Their first job taught them patience."}


def begin(api, **changes):
    return api.post("/api/teller", json=AGREED | changes)


def record(api, token, prompt=1):
    return api.post(f"/api/teller/clips/{prompt}", headers={"X-Naanum-Story": token}, files={"audio": ("a.wav", wav(), "audio/wav")})


def look(api, token):
    return api.get("/api/teller", headers={"X-Naanum-Story": token}).json()


def voice(store, nickname="Rekha", question="first_job", language="gu-IN", published=True, **more):
    story = store.add_story(nickname=nickname, language=language, theme=QUESTIONS[question].theme, title_en="t", summary_en="s",
                            consent_at="2026-12-26", answers=question, **more)
    store.add_clip(story.id, 1, b"sound", "words", "gist", {language: Caption("words", False, True)})
    if published:
        store.teller_approves(story.id, revision=1)
        store.publish(story.id, revision=1)
    return store.get(story.id)


# ---------- today's question

def test_everyone_gets_the_same_question_all_day_in_india_and_another_one_tomorrow():
    morning = datetime(2026, 12, 26, 18, 31, tzinfo=timezone.utc)  # just after midnight on the 27th in India
    assert todays(morning) == todays(morning + timedelta(hours=23)) == "unstuck"
    daily = [name for name in QUESTIONS if name not in ("hackathon", "open")]  # those are always open, so they never take a day
    assert [todays(morning + timedelta(days=i)) for i in range(len(daily))] == daily


def test_the_topics_start_with_the_hackathon_then_anything_at_all_and_then_todays_question(api):
    today = todays(datetime.now(timezone.utc))
    topics = api.get("/api/voices").json()["questions"]
    assert topics[:3] == ["hackathon", "open", today] and sorted(topics) == sorted(QUESTIONS)


def test_most_questions_are_about_good_days(api):
    """People come to share a smile as well as a hard time, so a happy question comes round at least every second day."""
    happy = {"smile", "small_win", "song", "food", "laugh", "city", "hot_take", "proud", "kindness"}
    daily = [name for name, question in QUESTIONS.items() if question.daily]
    assert happy <= set(daily) and all({a, b} & happy for a, b in zip(daily, daily[1:]))


def test_a_happy_topic_brings_in_voices_with_the_same_feeling(api, store):
    laughing, winning = voice(store, "Rain", "smile"), voice(store, "Licence", "proud")
    assert ids(api.get("/api/voices?question=song").json()["voices"]) == [laughing.id]
    assert ids(api.get("/api/voices?question=small_win").json()["voices"]) == [winning.id]


def test_a_topic_without_a_theme_shows_only_its_own_voices(api, store):
    mine = voice(store, question="hackathon")
    voice(store, "Elsewhere", "change")
    assert ids(api.get("/api/voices?question=hackathon").json()["voices"]) == [mine.id]


def test_the_page_opens_on_the_hackathon(api, store):
    mine = voice(store, question="hackathon")
    voice(store, "Today", todays(datetime.now(timezone.utc)))
    shown = api.get("/api/voices").json()
    assert shown["question"] == "hackathon" and ids(shown["voices"]) == [mine.id]


def test_the_feed_goes_on_with_everyone_else_after_the_topic(api, store):
    older, newer = voice(store, "Older", "money"), voice(store, "Newer", "proud")
    sample = voice(store, "Sample", "change", is_sample=True)
    mine = voice(store, question="hackathon")
    voice(store, "Waiting", "money", published=False)
    voice(store, "Response", "change", replies_to=mine.id)
    shown = api.get("/api/voices?question=hackathon&lang=gu-IN").json()
    assert ids(shown["voices"]) == [mine.id]
    assert ids(shown["more"]) == [newer.id, older.id, sample.id] and shown["more"][0]["clip"]["audio"]


# ---------- the language someone speaks

@pytest.mark.parametrize("chosen, heard, kept", [
    ("en-IN", "ta-IN", "ta-IN"), ("hi-IN", "te-IN", "te-IN"),
    ("ta-IN", "en-IN", "ta-IN"),  # Tamil mixed with English is often heard as English
    ("kok-IN", "mr-IN", "kok-IN"),  # and Konkani as Marathi, so whoever chose it is right
    ("en-IN", "ur-IN", "en-IN"),
])
def test_nobody_has_to_say_which_language_they_speak(api, store, fake, chosen, heard, kept):
    fake.language = heard
    token = begin(api, language=chosen).json()["token"]
    assert record(api, token).json()["result"] == "added"
    story = store.by_token(token)
    [clip] = store.clips(story.id)
    assert story.language == kept and clip.captions[kept].text == fake.transcript and clip.captions[kept].checked


def approve(api, token):
    return api.post("/api/teller/approve", headers={"X-Naanum-Story": token}, json={"revision": look(api, token)["revision"]})


def test_a_recording_that_is_refused_changes_nothing_that_was_approved(api, store, fake):
    token = begin(api).json()["token"]
    record(api, token)
    assert approve(api, token).status_code == 200
    before = look(api, token)
    fake.language, fake.scores = "te-IN", FINE | {"fine": 0.01, "hate": 0.95}
    assert record(api, token).json()["result"] == "refused"
    assert look(api, token) == before and (before["status"], before["language"]) == ("review", "ta-IN")


def test_the_language_changes_only_together_with_the_recording(api, store, fake):
    token = begin(api).json()["token"]
    record(api, token)
    approve(api, token)
    fake.language, fake.transcript, fake.scores = "te-IN", "ఆ మూర్ఖుడు వెళ్ళాడు", rough_if("మూర్ఖుడు")
    fake.words = tuple(Word(text, i * 0.3, i * 0.3 + 0.2) for i, text in enumerate(fake.transcript.split()))
    fake.json = rough_word("మూర్ఖుడు", gist="He left.")
    assert record(api, token).json()["result"] == "choose"
    held = look(api, token)
    assert (held["status"], held["language"]) == ("review", "ta-IN") and held["waiting"][0]["language"] == "te-IN"
    choice = api.post(f"/api/teller/waiting/{held['waiting'][0]['id']}/choice", headers={"X-Naanum-Story": token}, json={"choice": "beep"})
    after = look(api, token)
    assert choice.status_code == 200 and (after["status"], after["language"]) == ("draft", "te-IN")
    assert after["revision"] > held["revision"] and "te-IN" in after["clips"][0]["captions"]


def test_a_language_that_costs_more_is_paid_for_before_the_work_is_done(api, fake, monkeypatch):
    paid, budget = [], api.app.state.budget
    allow = budget.allow
    monkeypatch.setattr(budget, "allow", lambda browser, network, paise, now: paid.append(paise) or allow(browser, network, paise, now))
    fake.language = "te-IN"
    record(api, begin(api, language="en-IN").json()["token"])
    changed = sum(paid)
    paid.clear()
    record(api, begin(api, language="te-IN").json()["token"])
    assert changed == pytest.approx(sum(paid)) and changed > 0
    fake.calls.clear()
    monkeypatch.setattr(budget, "allow", lambda browser, network, paise, now: paid.append(paise) or len(paid) == 1)
    paid.clear()
    stopped = record(api, begin(api, language="en-IN").json()["token"])
    assert (stopped.status_code, stopped.json()["code"]) == (429, "daily_limit") and fake.called() == ["transcribe"]


def test_a_longer_story_stays_in_the_language_it_began_in(api, store, fake):
    token = begin(api, answers=None, theme="job").json()["token"]
    record(api, token)
    fake.language = "hi-IN"
    record(api, token, prompt=2)
    assert store.by_token(token).language == "ta-IN"


def test_the_page_is_told_who_has_answered_todays_question(api, store):
    first, last = voice(store, question=todays(datetime.now(timezone.utc))), voice(store, "Selvi", todays(datetime.now(timezone.utc)), "ta-IN")
    voice(store, "Hidden", todays(datetime.now(timezone.utc)), published=False)
    shown = api.get(f"/api/voices?question={todays(datetime.now(timezone.utc))}").json()
    assert [v["id"] for v in shown["voices"]] == [last.id, first.id]
    assert shown["voices"][0].items() >= {"id": last.id, "nickname": "Selvi", "language": "ta-IN", "is_sample": False, "heard": 0, "naanum": 0, "reposted": 0, "words": None}.items()


def test_a_list_of_voices_costs_nothing(api, store, fake):
    for i in range(5):
        voice(store, f"V{i}")
    assert len(api.get("/api/voices?question=first_job").json()["voices"]) == 5 and fake.calls == []


def test_a_list_shows_words_only_when_they_are_already_there(api, store, fake):
    story = voice(store, language="ta-IN")
    def words(path):
        return [row["words"] for row in api.get(path).json()["voices"]]
    assert words("/api/voices?question=first_job&lang=ta-IN") == ["words"] and words("/api/voices?question=first_job&lang=te-IN") == [None]
    tap(api, story, "saved")
    assert api.get("/api/timeline?lang=ta-IN").json()["saved"][0]["words"] == "words" and fake.calls == []


def test_a_post_can_be_heard_read_and_labelled_in_the_list(api, store, fake):
    story = voice(store, language="ta-IN")
    [post] = api.get("/api/voices?question=first_job&lang=te-IN").json()["voices"]
    clip = store.clips(story.id)[0]
    assert (post["theme"], post["answers"], post["show_help"], post["mine"]) == ("job", "first_job", False, [])
    assert post["clip"] == {"id": clip.id, "audio": f"/api/clips/{clip.id}/audio", "beeped": False, "computer_voice": False,
                            "original": {"text": "words", "language": "ta-IN"}, "caption": None}
    api.get(f"/api/clips/{clip.id}?lang=te-IN")  # someone listened in Telugu, so it is there for the next reader
    assert "translate" in fake.called()
    [post] = api.get("/api/voices?question=first_job&lang=te-IN").json()["voices"]
    assert post["clip"]["caption"] == {"text": "[te-IN] words", "softened": False, "automatic": True}


def test_a_list_never_shows_the_word_someone_beeped(api, store):
    story = store.add_story(nickname="B", language="hi-IN", theme="job", title_en="t", summary_en="s", consent_at="2026-12-26", answers="first_job")
    store.add_clip(story.id, 1, b"s", "▇▇▇ secret", "g", {"hi-IN": Caption("▇▇▇ shown", False, True)})
    store.teller_approves(story.id, revision=1), store.publish(story.id, revision=1)
    reply = api.get("/api/voices?question=first_job&lang=hi-IN")
    assert reply.json()["voices"][0]["clip"]["beeped"] and "secret" not in reply.text


def test_an_unknown_question_is_refused(api):
    assert api.get("/api/voices?question=nope").status_code == 422
    assert begin(api, answers="nope").status_code == 422


def test_a_story_still_needs_a_topic(api):
    assert begin(api, answers=None).status_code == 422
    assert begin(api, answers=None, theme="exam").status_code == 200


# ---------- giving one

def test_a_quick_voice_goes_through_the_same_checks_and_both_approvals(api, store, fake):
    token = begin(api).json()["token"]
    assert record(api, token).json() == {"result": "added", "danger": False}
    assert "yes_probability" in fake.called() and "choose" in fake.called()
    mine = look(api, token)
    assert mine["answers"] == "first_job" and api.get("/api/voices?question=first_job").json()["voices"] == []
    api.post("/api/teller/approve", headers={"X-Naanum-Story": token}, json={"revision": mine["revision"]})
    [story] = store.all()
    assert (story.status, story.theme, story.title_en) == ("review", QUESTIONS["first_job"].theme, "Their first job taught them patience.")
    assert api.get("/api/voices?question=first_job").json()["voices"] == []
    assert store.clips(story.id)[0].gist_en == "What did your first job teach you? Their first job taught them patience."


@pytest.mark.parametrize("missing", ["adult", "consent"])
def test_it_needs_the_same_yes(api, missing):
    assert begin(api, **{missing: False}).status_code == 400


def test_it_has_one_answer_only(api, fake):
    token = begin(api).json()["token"]
    fake.calls.clear()
    assert record(api, token, prompt=2).status_code == 409 and fake.calls == []


def test_the_question_comes_before_the_answer_when_matching_and_never_in_the_title():
    assert with_prompt(1, "x", "first_job") == "What did your first job teach you? x"
    assert with_prompt(1, "x") == "How are you today, and what did you come through? x"


def test_after_sharing_they_find_the_others_who_answered_it(api, store):
    other, _ = voice(store), voice(store, "Elsewhere", "new_place")
    token = begin(api).json()["token"]
    record(api, token)
    assert look(api, token)["alike"] == []  # first theirs, then the others
    api.post("/api/teller/approve", headers={"X-Naanum-Story": token}, json={"revision": look(api, token)["revision"]})
    assert [v["id"] for v in look(api, token)["alike"]] == [other.id]


# ---------- listeners, "Naanum", saving and reposting

def tap(api, story, kind):
    return api.post(f"/api/stories/{story.id}/{kind}")


def test_a_person_counts_once_as_a_listener_and_once_as_naanum(api, store):
    story = voice(store)
    for _ in range(2):
        api.post(f"/api/stories/{story.id}/reached?lang=ta-IN")
        assert tap(api, story, "naanum").json() == {"heard": 1, "naanum": 1, "reposted": 0, "mine": ["naanum"]}
    api.cookies.clear()
    api.post(f"/api/stories/{story.id}/reached?lang=hi-IN")
    shown = api.get(f"/api/stories/{story.id}?lang=gu-IN").json()
    assert (shown["heard"], shown["naanum"], shown["mine"], shown["answers"]) == (2, 1, [], "first_job")
    mine = look(api, story.token)
    assert (mine["reach"], mine["naanum"], mine["reposted"], mine["heard_in"]) == (2, 1, 0, 2)


@pytest.mark.parametrize("kind", ["naanum", "saved", "reposted"])
def test_each_tap_can_be_taken_back(api, store, kind):
    story = voice(store)
    assert tap(api, story, kind).json()["mine"] == [kind]
    assert api.delete(f"/api/stories/{story.id}/{kind}").json() == {"heard": 0, "naanum": 0, "reposted": 0, "mine": []}


@pytest.mark.parametrize("kind", ["naanum", "saved", "reposted"])
def test_only_a_public_voice_can_be_tapped(api, store, kind):
    hidden = voice(store, published=False)
    assert tap(api, hidden, kind).status_code == api.delete(f"/api/stories/{hidden.id}/{kind}").status_code == 404
    assert api.post(f"/api/stories/{hidden.id}/reached?lang=ta-IN").status_code == 404


def test_the_counts_go_when_the_voice_goes(api, store, conn):
    story = voice(store)
    tap(api, story, "naanum")
    api.post(f"/api/stories/{story.id}/reached?lang=ta-IN")
    store.remove(story.id)
    assert conn.execute("SELECT (SELECT COUNT(*) FROM reach) + (SELECT COUNT(*) FROM mark)").fetchone()[0] == 0


# ---------- my timeline

def ids(rows):
    return [row["id"] for row in rows]


def test_a_timeline_holds_what_someone_saved_and_reposted_newest_first(api, store):
    first, second, third = voice(store), voice(store, "B"), voice(store, "C")
    assert api.get("/api/timeline").json() == {"saved": [], "reposted": [], "link": None}
    tap(api, second, "saved"), tap(api, first, "saved"), tap(api, third, "reposted")
    mine = api.get("/api/timeline").json()
    assert ids(mine["saved"]) == [first.id, second.id] and ids(mine["reposted"]) == [third.id]
    api.cookies.clear()
    assert api.get("/api/timeline").json() == {"saved": [], "reposted": [], "link": None}


def test_a_shared_timeline_shows_reposts_and_nothing_private(api, store):
    saved, reposted = voice(store), voice(store, "B")
    tap(api, saved, "saved"), tap(api, reposted, "reposted")
    link, browser = api.get("/api/timeline").json()["link"], api.cookies["naanum_browser"]
    assert api.get("/api/timeline").json()["link"] == link and browser not in link
    api.cookies.clear()
    shown = api.get(f"/api/timelines/{link}")
    assert ids(shown.json()["reposted"]) == [reposted.id] and set(shown.json()) == {"reposted"}
    assert api.get(f"/api/timelines/{browser}").status_code == 404


def test_a_removed_voice_leaves_every_timeline(api, store):
    story = voice(store)
    tap(api, story, "saved"), tap(api, story, "reposted")
    link = api.get("/api/timeline").json()["link"]
    store.remove(story.id)
    assert api.get("/api/timeline").json()["saved"] == [] == api.get(f"/api/timelines/{link}").json()["reposted"]


def test_opening_the_app_keeps_the_timeline_for_another_ninety_days(api):
    api.get("/")
    assert "naanum_browser" in api.get("/").headers.get("set-cookie", "") and "set-cookie" not in api.get("/api/voices").headers


def test_a_database_from_before_opens_and_keeps_its_listeners(tmp_path, conn, settings, store):
    story = voice(store)
    conn.execute("DROP TABLE mark")
    conn.execute("ALTER TABLE story DROP COLUMN answers")
    conn.execute("ALTER TABLE reach DROP COLUMN language")
    conn.execute("INSERT INTO reach VALUES (?, 'someone')", (story.id,))
    conn.commit()
    conn.close()
    again = type(store)(connect(settings.data_dir), settings.data_dir)
    assert again.get(story.id).answers is None and again.reach(story.id) == 1 and again.heard_in(story.id) == 0


def test_a_description_leaves_the_question_out(store):
    story = store.add_story(nickname="a", language="en-IN", theme="job", title_en="", summary_en="", answers="first_job", source="visitor")
    store.add_clip(story.id, 1, b"s", "w", with_prompt(1, "They learned patience.", "first_job"), {"en-IN": Caption("w", False, True)})
    assert describe(store.clips(story.id), "first_job") == {"title_en": "They learned patience.", "summary_en": "They learned patience."}


def test_the_administrator_sees_which_question_it_answers(settings, fake, conn, store):
    from dataclasses import replace
    from fastapi.testclient import TestClient
    from naanum.web.app import create_app
    voice(store)
    with TestClient(create_app(replace(settings, admin_password="long enough here"), fake, conn)) as web:
        [shown] = web.get("/admin/api/stories", auth=("admin", "long enough here")).json()["stories"]
    assert shown["asked"] == "What did your first job teach you?"


def test_the_hackathon_topic_starts_with_samples_that_sound_like_people_and_say_they_are_samples(api, store, fake):
    asyncio.run(load_samples(fake, store, SAMPLES))
    voices = api.get("/api/voices?question=hackathon&lang=en-IN").json()["voices"]
    assert len(voices) == 8 and all(voice["is_sample"] and voice["answers"] == "hackathon" for voice in voices)
    for voice in voices:
        words = voice["clip"]["caption"]["text"]
        assert len(re.findall(r"[.!?]", words)) >= 4 and len(words) < 420  # a real recording is at most 25 seconds


def test_a_real_voice_comes_before_the_samples(api, store, fake):
    asyncio.run(load_samples(fake, store, SAMPLES))
    mine = voice(store, question="hackathon")
    assert ids(api.get("/api/voices?question=hackathon").json()["voices"])[0] == mine.id


def test_someones_own_voices_come_as_posts_when_they_are_out(api, store, fake):
    first, second, held = voice(store), voice(store, language="ta-IN"), voice(store, published=False)
    found = api.get(f"/api/posts?ids={second.id}&ids={first.id}&ids={held.id}&ids=9999&lang=en-IN")
    assert [post["id"] for post in found.json()] == [second.id, first.id]
    assert {"clip", "heard", "naanum", "responded", "mine"} <= found.json()[0].keys() and fake.calls == []
    assert api.get("/api/posts?lang=en-IN").json() == []
