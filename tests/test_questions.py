"""Questions left for a storyteller, their replies, and reading someone's words in another voice."""

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.questions import KEEP_DAYS, PER_BROWSER, PER_NETWORK, PER_STORY, QuestionStore, TooMany
from naanum.sarvam import Word
from naanum.stories import NotApproved
from naanum.web.app import create_app
from tests.helpers import FINE, add, rough_if, wav

PASSWORD = "a long test password"
QUESTION = "Was he angry?"


@pytest.fixture(autouse=True)
def hindi(fake):
    fake.transcript, fake.language, fake.scores = "चाय ठंडी हो रही है", "hi-IN", FINE
    fake.words = tuple(Word(text, i * 0.3, i * 0.3 + 0.2) for i, text in enumerate(fake.transcript.split()))
    fake.json = {"word_indexes": [0], "kinder": "ठंडी हो रही है", "gist": "He was not angry."}


@pytest.fixture
def web(settings, fake, conn):
    with TestClient(create_app(Settings(data_dir=settings.data_dir, admin_password=PASSWORD), fake, conn), base_url="https://testserver") as client:
        yield client


@pytest.fixture
def story(store):
    return add(store, source="invited")


@pytest.fixture
def questions(web):
    return web.app.state.questions


def ask(web, story, text=QUESTION, **changes):
    return web.post(f"/api/stories/{story.id}/questions", json={"text": text, "language": "en-IN", "adult": True} | changes)


def other_browser(web):
    return TestClient(web.app, base_url="https://testserver")


def mine(story):
    return {"X-Naanum-Story": story.token}


def look(web, story):
    return web.get("/api/teller", headers=mine(story)).json()


def reply(web, story, number, **given):
    given = given or {"files": {"audio": ("a.wav", wav(), "audio/wav")}}
    return web.post(f"/api/teller/questions/{number}/answer", headers=mine(story), **given)


def share(web, story, number, revision=None):
    revision = look(web, story)["questions"][0]["reply"]["revision"] if revision is None else revision
    return web.post(f"/api/teller/questions/{number}/approve", headers=mine(story), json={"revision": revision})


def admin(web, method, path, **more):
    return web.request(method, f"/admin/api{path}", auth=("admin", PASSWORD), headers={"X-Naanum": "admin"}, **more)


def to_check(web):
    return admin(web, "GET", "/replies").json()["replies"]


@pytest.fixture
def asked(web, story):
    assert ask(web, story).json() == {"result": "sent"}
    return look(web, story)["questions"][0]["id"]


# ---------- asking

def test_a_question_reaches_the_storyteller_in_their_language(web, story, asked):
    [question] = look(web, story)["questions"]
    assert (question["text"], question["original"]) == ("[hi-IN] Was he angry?", {"text": QUESTION, "language": "en-IN"})
    assert question["reply"] is None and "browser" not in json.dumps(question)


def test_a_dangerous_question_is_never_kept(web, fake, story, questions):
    fake.yes = 0.9
    assert ask(web, story).json() == {"result": "help"} and questions.waiting(story.id) == []
    fake.yes = 0.0
    assert ask(web, story, "I want to end my life", safe_once=True).json() == {"result": "help"}
    assert questions.waiting(story.id) == []


@pytest.mark.parametrize("kind, result", [("hate", "refused"), ("insult", "reword"), ("swearing", "reword"), ("details", "reword")])
def test_a_hurtful_question_is_never_kept(web, fake, story, questions, kind, result):
    fake.scores = rough_if("angry", kind)
    assert ask(web, story).json() == {"result": result} and questions.waiting(story.id) == []


def test_a_question_the_filter_is_not_sure_of_is_not_kept(web, fake, story, questions):
    fake.scores = {kind: 0.2 for kind in FINE}
    assert ask(web, story).json() == {"result": "reword"} and questions.waiting(story.id) == []


@pytest.mark.parametrize("broken", ["yes_probability", "choose", "translate"])
def test_a_failed_check_keeps_nothing(web, fake, story, questions, broken):
    fake.fail_on = {broken}
    assert ask(web, story).json()["code"] == "unavailable" and questions.waiting(story.id) == []


def test_only_adults_can_send_a_question(web, fake, story, questions):
    assert ask(web, story, adult=False).status_code == 400
    assert questions.waiting(story.id) == [] and fake.calls == []


def test_only_people_who_can_answer_are_asked(web, store, fake):
    sample, by_hand, draft = add(store, is_sample=True), add(store), add(store, source="invited", published=False)
    for story in (sample, by_hand, draft):
        assert ask(web, story).json()["code"] == "gone"
    assert fake.calls == []
    assert web.get(f"/api/stories/{sample.id}?lang=en-IN").json()["takes_questions"] is False
    assert web.get(f"/api/stories/{add(store, source='visitor').id}?lang=en-IN").json()["takes_questions"] is True


def test_nobody_can_fill_the_inbox(web, fake, story, questions):
    for i in range(PER_BROWSER):
        assert ask(web, story, f"Question {i}?").json() == {"result": "sent"}
    fake.calls.clear()
    assert ask(web, story, "One more?").json() == {"result": "full"} and fake.called() == ["yes_probability"]
    for i in range(PER_STORY - PER_BROWSER):
        questions.ask(story.id, f"browser {i}", "Q", "en-IN", heard="Q", text_en="Q")
    with pytest.raises(TooMany):
        questions.ask(story.id, "someone new", "Q", "en-IN", heard="Q", text_en="Q")


def test_pressing_send_twice_sends_one_question(web, story, questions, asked):
    assert ask(web, story).json() == {"result": "sent"} and len(questions.waiting(story.id)) == 1


def test_a_question_costs_the_visitor_and_stops_at_the_limit(settings, fake, conn, store, story):
    tight = Settings(data_dir=settings.data_dir, browser_limit_paise=1)
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as web:
        assert ask(web, story).json()["code"] == "daily_limit" and web.app.state.questions.waiting(story.id) == []


# ---------- answering

def test_a_reply_joins_the_story_only_after_both_approvals(web, fake, store, story, asked):
    def public():
        return [clip.prompt for clip in store.clips(story.id)]

    assert reply(web, story, asked).json() == {"result": "added", "danger": False}
    assert public() == [1, 2] and to_check(web) == [] and web.get("/api/replies").json() == {"replies": []}
    assert admin(web, "POST", f"/replies/{asked}/publish", json={"revision": 1}).status_code == 409

    assert share(web, story, asked).json() == {"status": "review"}
    [checking] = to_check(web)
    assert (checking["nickname"], checking["question"]["text"]) == ("Kavin", QUESTION) and public() == [1, 2]
    assert web.get("/api/replies").json() == {"replies": []}

    assert admin(web, "POST", f"/replies/{asked}/publish", json={"revision": checking["revision"]}).status_code == 200
    assert public() == [1, 2, 7] and to_check(web) == []
    assert store.get(story.id).status == "published" and look(web, story)["questions"] == []
    clip = store.clips(story.id)[-1]
    assert clip.gist_en == "[en-IN] Was he angry? He was not angry." and clip.captions["hi-IN"].text == fake.transcript
    assert clip.audio.read_bytes()


def test_only_the_browser_that_asked_is_told(web, store, story, asked):
    publish(web, story, asked)
    assert other_browser(web).get("/api/replies").json() == {"replies": []}
    assert other_browser(web).post(f"/api/replies/{asked}/open?lang=en-IN").json()["code"] == "gone"
    assert web.get("/api/replies").json() == {"replies": [{"id": asked, "nickname": "Kavin"}]}
    opened = web.post(f"/api/replies/{asked}/open?lang=en-IN").json()
    assert opened["question"] == QUESTION and opened["story"]["id"] == story.id
    assert opened["clip"]["id"] == store.clips(story.id)[-1].id
    assert web.get("/api/replies").json() == {"replies": []}


def publish(web, story, number):
    reply(web, story, number)
    share(web, story, number)
    return admin(web, "POST", f"/replies/{number}/publish", json={"revision": to_check(web)[0]["revision"]})


def test_who_asked_is_forgotten_once_they_have_heard_the_reply(web, conn, story, asked):
    publish(web, story, asked)
    web.post(f"/api/replies/{asked}/open?lang=en-IN")
    assert conn.execute("SELECT browser_id FROM question").fetchone()[0] is None


def test_a_second_reply_becomes_the_next_clip(web, store, story, asked):
    publish(web, story, asked)
    ask(web, story, "And your mother?")
    publish(web, story, look(web, story)["questions"][0]["id"])
    assert [clip.prompt for clip in store.clips(story.id)] == [1, 2, 7, 8]
    assert look(web, story)["clips"][-1]["question"] == "[hi-IN] And your mother?"


def test_an_approval_counts_only_for_what_was_heard(web, story, asked):
    reply(web, story, asked)
    old = look(web, story)["questions"][0]["reply"]["revision"]
    reply(web, story, asked, data={"text": "गुस्सा नहीं हुए"})
    assert share(web, story, asked, old).json()["code"] == "changed" and to_check(web) == []
    share(web, story, asked)
    seen = to_check(web)[0]["revision"]
    reply(web, story, asked)  # changed again while the administrator was listening
    assert to_check(web) == []
    share(web, story, asked)
    assert admin(web, "POST", f"/replies/{asked}/publish", json={"revision": seen}).status_code == 409


def test_a_rough_reply_waits_for_the_speakers_choice(web, fake, store, story, asked):
    fake.scores = rough_if("चाय", "insult")
    assert reply(web, story, asked).json()["result"] == "choose"
    [held] = look(web, story)["waiting"]
    assert look(web, story)["questions"][0]["reply"] is None
    assert not admin(web, "GET", "/stories").json()["stories"][0]["choosing"]
    web.post(f"/api/teller/waiting/{held['id']}/choice", headers=mine(story), json={"choice": "beep"})
    after = look(web, story)
    assert after["waiting"] == [] and after["questions"][0]["reply"]["beeped"]


def test_a_reply_that_worries_us_brings_the_help_link(web, fake, store, story, asked):
    fake.yes = 0.9
    assert reply(web, story, asked).json()["danger"]
    share(web, story, asked)
    assert to_check(web)[0]["flagged"]
    admin(web, "POST", f"/replies/{asked}/publish", json={"revision": to_check(web)[0]["revision"]})
    assert store.get(story.id).show_help


def test_the_administrator_can_send_a_reply_back(web, settings, story, asked):
    before = set((settings.data_dir / "audio").iterdir())
    reply(web, story, asked)
    share(web, story, asked)
    assert admin(web, "POST", f"/replies/{asked}/return", json={"revision": to_check(web)[0]["revision"]}).status_code == 200
    [question] = look(web, story)["questions"]
    assert question["returned"] and question["reply"] is None and to_check(web) == []
    assert set((settings.data_dir / "audio").iterdir()) == before


def test_a_storyteller_can_leave_a_question(web, settings, fake, story, asked, questions):
    before = set((settings.data_dir / "audio").iterdir())
    reply(web, story, asked)
    fake.scores = rough_if("चाय", "insult")
    reply(web, story, asked)
    assert web.delete(f"/api/teller/questions/{asked}", headers=mine(story)).status_code == 204
    after = look(web, story)
    assert after["questions"] == after["waiting"] == [] and set((settings.data_dir / "audio").iterdir()) == before


def test_nobody_else_can_touch_a_question(web, store, story, asked):
    reply(web, story, asked)
    stranger = add(store, source="invited", nickname="Stranger")
    for method, path in [("POST", "/answer"), ("POST", "/approve"), ("GET", "/audio"), ("DELETE", "")]:
        more = {"data": {"text": "x"}} if path == "/answer" else {"json": {"revision": 1}} if path == "/approve" else {}
        assert web.request(method, f"/api/teller/questions/{asked}{path}", headers=mine(stranger), **more).json()["code"] == "gone"
    assert web.get("/admin/api/replies").status_code == 401
    assert admin(web, "GET", f"/replies/{asked}/audio").status_code == 404  # not shared yet
    assert web.get(f"/api/teller/questions/{asked}/audio", headers=mine(story)).content


def test_removing_a_story_removes_its_questions_and_replies(web, conn, settings, story, asked):
    reply(web, story, asked)
    web.delete("/api/teller", headers=mine(story))
    assert [conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("question", "reply", "waiting")] == [0, 0, 0]
    assert list((settings.data_dir / "audio").iterdir()) == []


def test_a_question_removed_while_they_were_answering_keeps_nothing(web, settings, fake, story, asked, questions, monkeypatch):
    before, speak = set((settings.data_dir / "audio").iterdir()), fake.speak

    async def slow(text, language):
        questions.leave(asked)
        return await speak(text, language)

    monkeypatch.setattr(fake, "speak", slow)
    assert reply(web, story, asked, data={"text": "नहीं"}).json()["code"] == "gone"
    assert set((settings.data_dir / "audio").iterdir()) == before


def test_old_questions_are_forgotten(web, story, asked, questions):
    now = datetime.now(timezone.utc)
    questions.clear_old(now + timedelta(days=KEEP_DAYS - 1))
    assert questions.waiting(story.id)
    questions.clear_old(now + timedelta(days=KEEP_DAYS + 1))
    assert questions.waiting(story.id) == []


def test_answered_questions_are_not_cleared_with_the_old_ones(web, store, story, asked, questions):
    publish(web, story, asked)
    questions.clear_old(datetime.now(timezone.utc) + timedelta(days=KEEP_DAYS + 1))
    assert look(web, story)["clips"][-1]["question"] == "[hi-IN] Was he angry?"
    with pytest.raises(NotApproved):
        questions.publish(asked, revision=1)


# ---------- another voice

VOICELESS = {"nickname": "Megh", "language": "hi-IN", "theme": "exam", "adult": True, "consent": True, "other_voice": True}


@pytest.fixture
def voiceless(web, store):
    token = web.post("/api/teller", json=VOICELESS, headers={"X-Naanum-Story": store.invite()}).json()["token"]
    return store.by_token(token)


def test_the_recording_is_never_kept_or_served(web, fake, store, conn, voiceless):
    web.post("/api/teller/clips/1", headers=mine(voiceless), files={"audio": ("a.wav", wav(), "audio/wav")})
    [clip] = store.clips(voiceless.id)
    assert clip.computer_voice and clip.audio.read_bytes() == b"mp3:" + fake.transcript.encode()
    fake.scores = rough_if("चाय", "insult")
    web.post("/api/teller/clips/2", headers=mine(voiceless), files={"audio": ("a.wav", wav(), "audio/wav")})
    [held] = store.all_waiting(voiceless.id)
    assert held.wav == b"" and "beep" in look(web, voiceless)["waiting"][0]["choices"]
    assert web.get(f"/api/teller/waiting/{held.id}/audio", headers=mine(voiceless)).json()["code"] == "gone"


def test_replies_are_read_in_the_other_voice_too(web, fake, store, voiceless):
    web.post("/api/teller/clips/1", headers=mine(voiceless), files={"audio": ("a.wav", wav(), "audio/wav")})
    store.teller_approves(voiceless.id, revision=store.get(voiceless.id).revision)
    store.publish(voiceless.id, revision=store.get(voiceless.id).revision)
    ask(web, voiceless)
    number = look(web, voiceless)["questions"][0]["id"]
    reply(web, voiceless, number)
    assert look(web, voiceless)["questions"][0]["reply"]["computer_voice"]
    sound = web.get(f"/api/teller/questions/{number}/audio", headers=mine(voiceless)).content
    assert sound == b"mp3:" + fake.transcript.encode()


def test_everyone_else_keeps_their_own_voice(web, store, story, asked):
    reply(web, story, asked)
    assert not look(web, story)["questions"][0]["reply"]["computer_voice"] and not store.get(story.id).other_voice


# ---------- things that go wrong quietly

def test_two_rough_replies_wait_side_by_side(web, fake, story, asked):
    ask(web, story, "And your mother?")
    first, second = [q["id"] for q in look(web, story)["questions"]]
    fake.scores = rough_if("चाय", "insult")
    reply(web, story, first)
    reply(web, story, second)
    held = {one["question"]: one["id"] for one in look(web, story)["waiting"]}
    assert set(held) == {first, second}
    web.post(f"/api/teller/waiting/{held[second]}/choice", headers=mine(story), json={"choice": "beep"})
    after = look(web, story)
    assert [one["question"] for one in after["waiting"]] == [first]
    assert [bool(q["reply"]) for q in after["questions"]] == [False, True]


def test_a_new_rough_recording_takes_the_old_reply_back(web, fake, story, asked):
    reply(web, story, asked)
    share(web, story, asked)
    fake.scores = rough_if("चाय", "insult")
    reply(web, story, asked)
    assert to_check(web) == [] and share(web, story, asked).json()["code"] == "changed"


def test_an_old_screen_cannot_publish_a_newer_reply(web, store, story, asked):
    reply(web, story, asked)
    share(web, story, asked)
    seen = to_check(web)[0]["revision"]
    admin(web, "POST", f"/replies/{asked}/return", json={"revision": seen})
    reply(web, story, asked)
    share(web, story, asked)
    assert admin(web, "POST", f"/replies/{asked}/publish", json={"revision": seen}).status_code == 409
    assert [clip.prompt for clip in store.clips(story.id)] == [1, 2]


def test_the_administrator_removing_a_story_removes_reply_sounds(web, settings, story, asked):
    reply(web, story, asked)
    admin(web, "DELETE", f"/stories/{story.id}")
    assert list((settings.data_dir / "audio").iterdir()) == []


def test_clearing_an_old_question_removes_its_sound(web, settings, story, asked, questions):
    before = set((settings.data_dir / "audio").iterdir())
    reply(web, story, asked)
    questions.clear_old(datetime.now(timezone.utc) + timedelta(days=KEEP_DAYS + 1))
    assert set((settings.data_dir / "audio").iterdir()) == before


def test_someone_who_never_returns_is_forgotten(web, conn, story, asked, questions):
    publish(web, story, asked)
    questions.clear_old(datetime.now(timezone.utc) + timedelta(days=KEEP_DAYS + 1))
    assert conn.execute("SELECT browser_id FROM question").fetchone()[0] is None


async def test_the_hourly_cleaning_covers_questions(store, story, questions):
    from naanum.web.app import clear_old_recordings
    questions.ask(story.id, "someone", "Q", "en-IN", heard="Q", text_en="Q")
    questions._conn.execute("UPDATE question SET changed = '2020-01-01'")
    cleaning = asyncio.create_task(clear_old_recordings(store, questions))
    await asyncio.sleep(0)
    cleaning.cancel()
    assert questions.waiting(story.id) == []


def test_a_story_removed_while_a_question_was_checked(web, fake, store, story, monkeypatch):
    translate = fake.translate

    async def slow(*given):
        store.remove(story.id)
        return await translate(*given)

    monkeypatch.setattr(fake, "translate", slow)
    assert ask(web, story).json()["code"] == "gone"


def test_help_comes_first_even_when_the_inbox_is_full(web, fake, story):
    for i in range(PER_BROWSER):
        ask(web, story, f"Question {i}?")
    fake.yes = 0.9
    assert ask(web, story, "There is no point in tomorrow").json() == {"result": "help"}
    fake.yes = 0.0
    assert ask(web, story, "I want to end my life").json() == {"result": "help"}


def test_an_added_story_can_use_another_voice(web, store, fake):
    new = {"nickname": "Kavin", "language": "hi-IN", "theme": "exam", "title_en": "T", "summary_en": "S",
           "consent": True, "consent_date": "2026-12-01", "other_voice": True}
    number = admin(web, "POST", "/stories", json=new).json()["id"]
    admin(web, "POST", f"/stories/{number}/clips", data={"prompt": 1}, files={"audio": ("a.wav", wav(), "audio/wav")})
    assert store.clips(number)[0].audio.read_bytes() == b"mp3:" + fake.transcript.encode()


@pytest.mark.parametrize("query", ["", "?beeped=true"])
def test_there_is_nothing_to_hear_while_an_added_story_waits(web, store, fake, query):
    story = add(store, published=False, other_voice=True)
    fake.scores = rough_if("चाय", "insult")
    admin(web, "POST", f"/stories/{story.id}/clips", data={"prompt": 3}, files={"audio": ("a.wav", wav(), "audio/wav")})
    [held] = store.all_waiting(story.id)
    assert admin(web, "GET", f"/waiting/{held.id}/audio{query}").status_code == 404


def test_dropping_the_cookie_does_not_open_more_room(web, fake, store, story, questions):
    for i in range(PER_NETWORK):
        assert ask(other_browser(web), story, f"Question {i}?").json() == {"result": "sent"}
    fake.calls.clear()
    assert ask(other_browser(web), story, "One more?").json() == {"result": "full"} and fake.called() == ["yes_probability"]
    assert len(questions.waiting(story.id)) == PER_NETWORK < PER_STORY
    assert ask(other_browser(web), add(store, source="invited"), "One more?").json() == {"result": "sent"}  # each storyteller has their own room


def test_leaving_questions_does_not_let_the_same_network_send_more_today(web, story, questions):
    for i in range(PER_NETWORK):
        ask(other_browser(web), story, f"Question {i}?")
    for question in questions.waiting(story.id):
        questions.leave(question.id)
    assert ask(other_browser(web), story, "One more?").json() == {"result": "full"}


def test_room_for_a_network_comes_back_the_next_day(web, story):
    budget, now = web.app.state.budget, datetime.now(timezone.utc)
    for _ in range(PER_NETWORK):
        budget.count_question("a network", story.id, now)
    assert budget.questions_today("a network", story.id, now) == PER_NETWORK
    assert budget.questions_today("another", story.id, now) == 0
    assert budget.questions_today("a network", story.id, now + timedelta(days=1)) == 0


async def test_one_failure_does_not_stop_the_hourly_cleaning(monkeypatch):
    from naanum.web import app
    cleaned = []

    class Broken:
        def clear_unfinished(self, now):
            raise OSError("disk")

    class Questions:
        def clear_old(self, now):
            cleaned.append(now)

    real = asyncio.sleep
    monkeypatch.setattr(app.asyncio, "sleep", lambda seconds: real(0))
    cleaning = asyncio.create_task(app.clear_old_recordings(Broken(), Questions()))
    for _ in range(5):
        await real(0)
    assert len(cleaned) >= 2 and not cleaning.done()
    cleaning.cancel()
