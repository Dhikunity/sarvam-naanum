"""Anyone can respond to a voice with their own. A response goes through every check and approval a voice does."""

import json

import pytest

from naanum.db import connect
from tests.helpers import FINE, add, wav

AGREED = {"nickname": "Selvi", "language": "ta-IN", "adult": True, "consent": True}


@pytest.fixture(autouse=True)
def tamil(fake):
    fake.transcript, fake.language, fake.scores = "நானும் தான்", "ta-IN", FINE
    fake.json = {"gist": "Someone who has been there too."}


def respond(api, to, **changes):
    begun = api.post("/api/teller", json=AGREED | {"replies_to": to} | changes)
    if begun.status_code != 200:
        return begun
    mine = {"X-Naanum-Story": begun.json()["token"]}
    api.post("/api/teller/clips/1", headers=mine, files={"audio": ("a.wav", wav(), "audio/wav")})
    revision = api.get("/api/teller", headers=mine).json()["revision"]
    assert api.post("/api/teller/approve", headers=mine, json={"revision": revision}).status_code == 200
    return mine


def publish(store, mine):
    story = store.by_token(mine["X-Naanum-Story"])
    store.publish(story.id, revision=story.revision)
    return story.id


def test_a_response_is_heard_under_the_voice_only_after_both_approvals(api, store, story):
    mine = respond(api, story.id)
    page = lambda: api.get(f"/api/stories/{story.id}?lang=ta-IN").json()
    assert page()["responses"] == []
    given = publish(store, mine)
    [shown] = page()["responses"]
    assert (shown["id"], shown["nickname"], shown["to"]) == (given, "Selvi", {"id": story.id, "nickname": "Kavin"})
    assert shown["clip"]["caption"]["text"] == "நானும் தான்" and page()["responded"] == 1


def test_a_response_is_never_found_away_from_the_voice_it_answers(api, store, story):
    given = publish(store, respond(api, story.id))
    assert store.get(given).theme == story.theme
    assert given not in [s.id for s in store.published()]
    assert given not in [voice["id"] for voice in api.get(f"/api/themes/{story.theme}?lang=ta-IN").json()["voices"]]


def test_its_owner_sees_whom_it_answers_and_the_first_person_sees_how_many_responded(api, store, story):
    mine = respond(api, story.id)
    publish(store, mine)
    assert api.get("/api/teller", headers=mine).json()["to"] == {"id": story.id, "nickname": "Kavin"}
    first = api.get("/api/teller", headers={"X-Naanum-Story": story.token}).json()
    assert first["responded"] == 1 and first["to"] is None


def test_a_response_has_one_answer(api, store, story):
    mine = respond(api, story.id)
    assert api.post("/api/teller/clips/2", headers=mine, files={"audio": ("a.wav", wav(), "audio/wav")}).json()["code"] == "closed"


def test_only_a_public_voice_can_be_answered_and_a_response_cannot(api, store, story):
    given = publish(store, respond(api, story.id))
    hidden = add(store, published=False)
    for one in (given, hidden.id, 999):
        assert respond(api, one).json()["code"] == "gone"
    assert respond(api, story.id, answers="first_job").status_code == 422


def test_when_the_first_voice_is_removed_its_responses_are_no_longer_heard_anywhere(api, store, story):
    mine = respond(api, story.id)
    given = publish(store, mine)
    store.remove(story.id)
    assert given not in [s.id for s in store.published()]
    assert api.get(f"/api/stories/{given}?lang=ta-IN").json()["code"] == "gone"
    assert api.get("/api/teller", headers=mine).json()["to"] == {"id": story.id, "nickname": None}  # it is still theirs, to keep or remove


def test_the_administrator_sees_what_is_being_answered(api, store, story, settings, fake, conn):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from naanum.web.app import create_app

    respond(api, story.id)
    with TestClient(create_app(replace(settings, admin_password="long enough secret"), fake, conn), base_url="https://testserver") as admin:
        listed = admin.get("/admin/api/stories", auth=("admin", "long enough secret")).json()
    assert "Kavin" in json.dumps(listed) and any("That man" in (one["asked"] or "") for one in listed["stories"])


def test_a_database_from_before_responses_still_opens(tmp_path):
    old = connect(tmp_path)
    old.execute("ALTER TABLE story DROP COLUMN replies_to")
    old.commit(), old.close()
    assert "replies_to" in {row["name"] for row in connect(tmp_path).execute("PRAGMA table_info(story)")}


def test_the_storytellers_page_can_open_their_own_voice(api, store):
    """Its link to the responses needs the number, and once opened /?voice=undefined."""
    mine = add(store)
    assert api.get("/api/teller", headers={"X-Naanum-Story": mine.token}).json()["id"] == mine.id
