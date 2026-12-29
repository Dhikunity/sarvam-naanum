"""Who is told what on their phone, and what a message may say."""

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from naanum.budget import STARTS_PER_NETWORK
from naanum.notices import KINDS, words
from naanum.web.app import create_app
from tests.helpers import FINE, add
from tests.test_webpush import PHONE

NOON = datetime(2026, 12, 28, 6, 30, tzinfo=timezone.utc)  # in India


class Phones:
    """Stands in for the push services. `sent` holds (which phone, message)."""

    def __init__(self):
        self.sent, self.answer = [], "sent"

    async def __call__(self, address, message, key, site):
        self.sent.append((address.endpoint.rsplit("/", 1)[1], json.loads(message)))
        self.site = site
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    async def close(self):
        pass

    def told(self):
        found, self.sent = [(who, message["tag"].split("-")[0]) for who, message in self.sent], []
        return sorted(found)


@pytest.fixture
def phones():
    return Phones()


@pytest.fixture
def app(settings, fake, conn, phones):
    made = create_app(settings.__class__(data_dir=settings.data_dir, admin_password="a long password"), fake, conn, post=phones)
    made.state.notices.clock = lambda: NOON
    return made


@pytest.fixture
def person(app):
    """Another browser each time it is called."""
    made = []

    def new():
        client = TestClient(app, base_url="https://testserver")
        client.__enter__()
        made.append(client)
        client.get("/")
        return client
    yield new
    for client in made:
        client.__exit__(None, None, None)


def subscribe(client, name, *stories, language="en-IN"):
    return client.post("/api/notices", json={"endpoint": f"https://fcm.googleapis.com/fcm/send/{name}", "p256dh": PHONE.p256dh, "auth": PHONE.auth,
                                             "language": language, "voices": [story.token for story in stories]})


def told(client, app, phones):
    client.portal.call(app.state.notices.settled)
    return phones.told()


@pytest.fixture
def admin(person):
    client = person()
    client.headers["X-Naanum"] = "admin"
    assert client.post("/admin/enter", data={"password": "a long password"}).status_code in (200, 303)
    return client


# ---------- turning it on and off

def test_nothing_is_on_until_someone_asks(person, conn, store):
    one = person()
    first = one.get("/api/notices").json()
    assert first["on"] is False and len(first["key"]) == 87
    assert person().get("/api/notices").json()["key"] == first["key"]  # one key, kept, or every phone would stop listening
    assert conn.execute("SELECT COUNT(*) FROM phone").fetchone()[0] == 0


def test_turning_it_on_and_off_again(person, conn, store):
    mine, one = add(store), person()
    assert subscribe(one, "a", mine).json() == {"on": True, "voices": 1}
    assert one.get("/api/notices").json()["on"] is True and person().get("/api/notices").json()["on"] is False
    subscribe(one, "b")  # the phone got a new address. Its voices stay.
    assert [tuple(row) for row in conn.execute("SELECT endpoint, (SELECT COUNT(*) FROM follow) FROM phone")] == [("https://fcm.googleapis.com/fcm/send/b", 1)]
    assert one.delete("/api/notices").status_code == 204
    assert [conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("phone", "follow")] == [0, 0]


def test_a_browser_that_forgot_its_cookie_is_not_told_twice(person, conn, store):
    mine = add(store)
    subscribe(person(), "a", mine), subscribe(person(), "a", mine)
    assert conn.execute("SELECT COUNT(*) FROM phone").fetchone()[0] == conn.execute("SELECT COUNT(*) FROM follow").fetchone()[0] == 1


def test_only_a_private_link_makes_a_voice_yours(person, conn, store):
    add(store)
    one = person()
    body = {"endpoint": PHONE.endpoint, "p256dh": PHONE.p256dh, "auth": PHONE.auth, "language": "en-IN", "voices": ["1", "", "x" * 43]}
    assert one.post("/api/notices", json=body).json() == {"on": True, "voices": 0}
    assert conn.execute("SELECT COUNT(*) FROM follow").fetchone()[0] == 0


@pytest.mark.parametrize("change", [{"endpoint": "https://169.254.169.254/a"}, {"p256dh": "AAAA"}, {"language": "fr-FR"}, {"voices": ["x"] * 51}])
def test_bad_addresses_are_refused(person, conn, change):
    body = {"endpoint": PHONE.endpoint, "p256dh": PHONE.p256dh, "auth": PHONE.auth, "language": "en-IN", "voices": []} | change
    assert person().post("/api/notices", json=body).status_code == 422
    assert conn.execute("SELECT COUNT(*) FROM phone").fetchone()[0] == 0


def test_one_network_cannot_add_phones_all_day(person):
    codes = [subscribe(person(), f"p{i}").status_code for i in range(STARTS_PER_NETWORK + 1)]
    assert codes[:-1] == [200] * STARTS_PER_NETWORK and codes[-1] == 429


def test_changing_your_own_phone_does_not_count_as_a_new_one(person):
    one = person()
    assert {subscribe(one, f"p{i}").status_code for i in range(STARTS_PER_NETWORK + 3)} == {200}


def test_a_phone_learns_whether_it_already_follows_this_voice(person, store):
    mine, other, one = add(store), add(store), person()
    subscribe(one, "a", mine)
    follows = lambda story: one.get("/api/notices", headers={"X-Naanum-Story": story.token}).json()["follows"]
    assert follows(mine) is True and follows(other) is False and one.get("/api/notices").json()["follows"] is False


def test_the_address_people_see_is_the_one_push_services_are_told(person, conn):
    """Behind a host's own proxy, the Host header can be an inside address, which Apple turns away."""
    one = person()
    body = {"endpoint": PHONE.endpoint, "p256dh": PHONE.p256dh, "auth": PHONE.auth, "language": "en-IN"}
    for origin, host, site in [("https://naanum.example", "10.0.0.7:9000", "https://naanum.example"), ("null", "naanum.example", "https://naanum.example"),
                               ("https://a.example/\"x", "10.0.0.7:9000", "https://localhost")]:
        assert one.post("/api/notices", json=body, headers={"Origin": origin, "Host": host}).status_code == 200
        assert conn.execute("SELECT site FROM phone").fetchone()[0] == site


# ---------- Naanum taps

def test_the_storyteller_is_told_about_the_first_naanum(person, app, phones, store):
    mine, teller, listener = add(store), person(), person()
    subscribe(teller, "teller", mine)
    listener.post(f"/api/stories/{mine.id}/naanum")
    listener.post(f"/api/stories/{mine.id}/saved")  # private, so nobody hears about it
    listener.post(f"/api/stories/{mine.id}/reached")
    listener.portal.call(app.state.notices.settled)
    [(who, message)] = phones.sent
    assert who == "teller" and message == {"title": "Someone said Naanum to your voice", "body": "You are not the only one. Tap to open.",
                                           "url": f"/?voice={mine.id}", "tag": f"naanum-{mine.id}"}
    assert phones.site == "https://testserver"


def test_a_popular_voice_does_not_fill_the_phone(person, app, phones, store):
    mine, teller = add(store), person()
    subscribe(teller, "teller", mine)
    for i in range(30):
        store.mark(mine.id, f"browser-{i:014}", "naanum")
        teller.portal.call(app.state.notices.naanum, mine.id, f"browser-{i:014}")
    teller.portal.call(app.state.notices.settled)
    counts = [re.search(r"\d+", message["title"]) for _, message in phones.sent]
    assert [int(found[0]) if found else 1 for found in counts] == [1, 2, 3, 5, 10, 25]


def test_tapping_again_and_again_tells_nobody_again(person, app, phones, store):
    mine, teller, listener = add(store), person(), person()
    subscribe(teller, "teller", mine)
    for _ in range(4):
        listener.post(f"/api/stories/{mine.id}/naanum"), listener.delete(f"/api/stories/{mine.id}/naanum")
    assert told(listener, app, phones) == [("teller", "naanum")]


def test_nobody_is_told_about_their_own_tap(person, app, phones, store):
    mine, teller = add(store), person()
    subscribe(teller, "teller", mine)
    teller.post(f"/api/stories/{mine.id}/naanum")
    assert told(teller, app, phones) == []


def test_after_turning_it_off_nothing_comes(person, app, phones, store):
    mine, teller, listener = add(store), person(), person()
    subscribe(teller, "teller", mine), teller.delete("/api/notices")
    listener.post(f"/api/stories/{mine.id}/naanum")
    assert told(listener, app, phones) == []


# ---------- answers

def publish(admin, store, story):
    store.teller_approves(story.id, revision=store.get(story.id).revision)
    reply = admin.post(f"/admin/api/stories/{story.id}/publish", json={"revision": store.get(story.id).revision, "show_help": False})
    assert reply.status_code == 200, reply.text


def test_a_voice_that_is_out_and_an_answer_to_it(person, admin, app, phones, store):
    first, teller, friend = add(store, published=False, theme="job"), person(), person()
    subscribe(teller, "teller", first)
    publish(admin, store, first)
    assert told(admin, app, phones) == [("teller", "out")]
    answer = add(store, published=False, theme="job", replies_to=first.id)
    subscribe(friend, "friend", answer)
    publish(admin, store, answer)
    admin.portal.call(app.state.notices.settled)
    assert {who: message["url"] for who, message in phones.sent} == {"teller": f"/?voice={first.id}", "friend": f"/?voice={first.id}"}
    assert phones.told() == [("friend", "out"), ("teller", "response")]


def test_a_question_reaches_the_storyteller_and_the_reply_reaches_whoever_asked(person, admin, app, phones, store, fake):
    mine, teller, asker = add(store, source="visitor"), person(), person()
    subscribe(teller, "teller", mine), subscribe(asker, "asker", language="ta-IN")
    fake.scores = FINE
    sent = asker.post(f"/api/stories/{mine.id}/questions", json={"text": "How did you tell them?", "language": "en-IN", "adult": True})
    assert sent.json() == {"result": "sent"}
    asker.portal.call(app.state.notices.settled)
    [(who, message)] = phones.sent
    assert (who, message["url"], "tell them" in json.dumps(message)) == ("teller", "/?go=timeline", False)
    phones.sent = []
    [question] = app.state.questions.waiting(mine.id)
    app.state.questions.answer(question.id, b"mp3", "I just did", "gist", {}, computer_voice=False, unsure=False, flagged=False)
    revision = app.state.questions.get(question.id).revision
    app.state.questions.approve(question.id, revision=revision)
    assert admin.post(f"/admin/api/replies/{question.id}/publish", json={"revision": revision}).status_code == 200
    admin.portal.call(app.state.notices.settled)
    [(who, message)] = phones.sent
    assert who == "asker" and message["url"] == "/" and re.search("[஀-௿]", message["title"])


# ---------- someone who has been there

def test_people_who_lived_the_same_are_told_about_a_new_voice(person, admin, app, phones, store):
    old, other = add(store, theme="abroad"), add(store, theme="exam")
    lived, tapped, elsewhere, nobody = (person() for _ in range(4))
    subscribe(lived, "lived", old), subscribe(tapped, "tapped"), subscribe(elsewhere, "elsewhere", other), subscribe(nobody, "nobody")
    tapped.post(f"/api/stories/{old.id}/naanum")
    told(admin, app, phones)
    new, newcomer = add(store, published=False, theme="abroad", nickname="Meera"), person()
    subscribe(newcomer, "newcomer", new)
    publish(admin, store, new)
    admin.portal.call(app.state.notices.settled)
    messages = {who: message for who, message in phones.sent}
    assert phones.told() == [("lived", "someone"), ("newcomer", "out"), ("tapped", "someone")]
    assert messages["lived"]["url"] == f"/?voice={new.id}"
    assert not re.search("Meera|abroad", json.dumps(messages["lived"]))  # a lock screen isn't private


def test_at_most_one_of_those_a_day_and_none_at_night(person, admin, app, phones, store):
    old, one = add(store, theme="abroad"), person()
    subscribe(one, "one", old)

    def another(when):
        app.state.notices.clock = lambda: when
        publish(admin, store, add(store, published=False, theme="abroad"))
        return told(admin, app, phones)
    assert another(NOON) == [("one", "someone")] and another(NOON + timedelta(hours=3)) == []
    assert another(NOON + timedelta(hours=12)) == []  # half past midnight
    assert another(NOON + timedelta(days=1)) == [("one", "someone")]


def test_nobody_is_called_for_a_topic_that_says_nothing(person, admin, app, phones, store):
    old, one = add(store, theme="other"), person()
    subscribe(one, "one", old)
    publish(admin, store, add(store, published=False, theme="other"))
    assert told(admin, app, phones) == []


def test_people_who_answered_the_same_question_are_told_too(person, admin, app, phones, store):
    old, one = add(store, theme="other", answers="hackathon"), person()
    subscribe(one, "one", old)
    publish(admin, store, add(store, published=False, theme="other", answers="hackathon"))
    assert told(admin, app, phones) == [("one", "someone")]


# ---------- phones that go away, and trouble

def test_a_phone_that_has_gone_is_forgotten(person, app, phones, store, conn):
    mine, teller, listener = add(store), person(), person()
    subscribe(teller, "teller", mine)
    phones.answer = "gone"
    listener.post(f"/api/stories/{mine.id}/naanum")
    told(listener, app, phones)
    assert conn.execute("SELECT COUNT(*) FROM phone").fetchone()[0] == 0


def test_trouble_with_a_push_service_never_reaches_whoever_tapped(person, app, phones, store, conn):
    mine, teller, listener = add(store), person(), person()
    subscribe(teller, "teller", mine)
    phones.answer = RuntimeError("no")
    assert listener.post(f"/api/stories/{mine.id}/naanum").json()["naanum"] == 1
    told(listener, app, phones)
    assert conn.execute("SELECT COUNT(*) FROM phone").fetchone()[0] == 1


def test_removing_a_voice_forgets_whose_it_was(person, conn, store):
    mine = add(store)
    subscribe(person(), "a", mine)
    store.remove(mine.id)
    assert conn.execute("SELECT COUNT(*) FROM follow").fetchone()[0] == 0


# ---------- the words

def test_every_message_is_written_in_every_language_naanum_can_speak():
    from naanum.config import VOICES
    for language in VOICES:
        for kind in KINDS:
            title, body = words(kind, language, 7)
            assert title and body and "{" not in title + body, (kind, language)
            assert ("7" in title) == (kind == "naanum_many"), (kind, language)
    assert words("out", "ks-IN") == words("out", "en-IN")


def test_the_worker_and_the_app_card_are_served_from_the_top(person):
    one = person()
    worker, card = one.get("/sw.js"), one.get("/static/manifest.json")
    assert "javascript" in worker.headers["content-type"] and "showNotification" in worker.text
    page = one.get("/").text
    assert 'rel="manifest" href="/static/manifest.json"' in page and "apple-touch-icon" in page
    assert all(one.get(icon["src"]).headers["content-type"] == "image/png" for icon in card.json()["icons"])


def test_without_its_library_notifications_are_simply_off(person, admin, app, phones, store, monkeypatch):
    first, teller = add(store, published=False, theme="job"), person()
    assert subscribe(teller, "teller", first).status_code == 200
    monkeypatch.setattr("naanum.webpush.READY", False)
    assert teller.get("/api/notices").json()["key"] is None
    assert subscribe(person(), "late").status_code == 422
    publish(admin, store, first)
    assert told(admin, app, phones) == []
