"""With `publish_at_once`, a voice the checks find nothing wrong with is heard by everyone as soon as it is posted."""

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.web.app import create_app
from tests.helpers import FINE, add, wav

AGREED = {"nickname": "Cosmic Jalebi", "language": "en-IN", "answers": "smile", "adult": True, "consent": True}


@pytest.fixture(autouse=True)
def fine(fake):
    fake.transcript, fake.scores = "My dog danced to my song", FINE
    fake.json = {"gist": "A dog danced."}


@pytest.fixture
def live(settings, fake, conn):
    with TestClient(create_app(Settings(data_dir=settings.data_dir, publish_at_once=True), fake, conn), base_url="https://testserver") as client:
        yield client


def other(web):
    return TestClient(web.app, base_url="https://testserver")


def post(web, **changes):
    key = {"X-Naanum-Story": web.post("/api/teller", json=AGREED | changes).json()["token"]}
    web.post("/api/teller/clips/1", headers=key, files={"audio": ("a.wav", wav(), "audio/wav")})
    done = web.post("/api/teller/approve", headers=key, json={"revision": web.get("/api/teller", headers=key).json()["revision"]})
    return key, done


def feed(web):
    return [voice["nickname"] for voice in web.get("/api/voices?question=smile&lang=en-IN").json()["voices"]]


def test_three_testers_hear_each_other_at_once(live):
    people = [other(live) for _ in range(3)]
    for person, name in zip(people, ("Asha", "Ravi", "Meena"), strict=True):
        key, done = post(person, nickname=name)
        assert done.json() == {"status": "published"} and person.get("/api/teller", headers=key).json()["status"] == "published"
    assert all(set(feed(person)) == {"Asha", "Ravi", "Meena"} for person in people)


def test_a_doubt_or_danger_still_waits(live, fake, store):
    fake.scores = FINE | {"fine": 0.3, "insult": 0.3}  # nobody is sure
    assert post(live)[1].json() == {"status": "review"}
    fake.scores, fake.yes = FINE, 0.9
    key, done = post(live)
    assert done.json() == {"status": "review"} and store.by_token(key["X-Naanum-Story"]).flagged
    assert feed(live) == []


@pytest.mark.parametrize("name", ["call 9876543210", "me@example.com", "www.example.com", "९८७६५४३२१०"])
def test_a_name_with_a_way_to_reach_someone_waits(live, name):
    assert post(live, nickname=name)[1].json() == {"status": "review"}


def test_a_rude_name_waits_and_so_does_one_that_could_not_be_checked(live, fake, monkeypatch):
    async def rude(state, instructions):
        return 0.9 if state == "Rude Name" else 0.0
    monkeypatch.setattr(fake, "yes_probability", rude)
    assert post(live, nickname="Rude Name")[1].json() == {"status": "review"}
    assert post(live)[1].json() == {"status": "published"}
    monkeypatch.undo()
    key = {"X-Naanum-Story": live.post("/api/teller", json=AGREED).json()["token"]}
    live.post("/api/teller/clips/1", headers=key, files={"audio": ("a.wav", wav(), "audio/wav")})
    fake.fail_on = {"yes_probability"}
    done = live.post("/api/teller/approve", headers=key, json={"revision": live.get("/api/teller", headers=key).json()["revision"]})
    assert done.json() == {"status": "review"}


def test_a_reply_to_a_question_goes_out_at_once_too(live, store):
    story = add(store, source="visitor")
    listener, mine = other(live), {"X-Naanum-Story": store.get(story.id).token}
    listener.post(f"/api/stories/{story.id}/questions", json={"text": "How did you do it?", "language": "en-IN", "adult": True})
    [question] = live.get("/api/teller", headers=mine).json()["questions"]
    live.post(f"/api/teller/questions/{question['id']}/answer", headers=mine, files={"audio": ("a.wav", wav(), "audio/wav")})
    [question] = live.get("/api/teller", headers=mine).json()["questions"]
    done = live.post(f"/api/teller/questions/{question['id']}/approve", headers=mine, json={"revision": question["reply"]["revision"]})
    assert done.json() == {"status": "published"}
    assert len(store.clips(story.id)) == 3


def test_it_is_on_unless_the_host_turns_it_off():
    assert Settings.from_env({}).publish_at_once and not Settings.from_env({"PUBLISH_AT_ONCE": "false"}).publish_at_once
