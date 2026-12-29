"""With `publish_at_once`, a voice the checks find nothing wrong with is heard by everyone as soon as it is posted."""

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.kindness import decent_name, surely_kind
from naanum.web.app import create_app
from tests.helpers import FINE, add, wav

AGREED = {"nickname": "Cosmic Jalebi", "language": "en-IN", "answers": "smile", "adult": True, "consent": True}


@pytest.fixture(autouse=True)
def fine(fake):
    fake.transcript, fake.scores = "My dog danced to my song", FINE
    fake.json, fake.second = {"gist": "A dog danced."}, {"kind": "fine"}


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
    fake.scores = FINE | {"fine": 0.4, "details": 0.4}  # the first judge can't tell
    key, done = post(live)
    assert done.json() == {"status": "review"} and store.clips(store.by_token(key["X-Naanum-Story"]).id)[0].unsure
    fake.scores, fake.yes = FINE, 0.9
    key, done = post(live)
    assert done.json() == {"status": "review"} and store.by_token(key["X-Naanum-Story"]).flagged
    assert feed(live) == []


@pytest.mark.parametrize("name", ["call 9876543210", "me@example.com", "www.example.com", "९८७६५४३२१०",
                                  "9 - 8 - 7 - 6 - 5 - 4", "9\u200b8\u200b7\u200b6\u200b5\u200b4", "９８７６５４３２１０", "find me t.me/ravi", "ravi.xyz", "ravi . com", "ravi。com", "⓽⓼⓻⓺⓹⓸", "❾❽❼❻❺❹❸❷❶❶", "➒➑➐➏➎➍", "➈➇➆➅➄➃"])
def test_a_name_with_a_way_to_reach_someone_waits(live, name):
    assert post(live, nickname=name)[1].json() == {"status": "review"}


def test_ordinary_names_with_dots_and_numbers_go_out(live):
    for name in ("S.Ravi", "Dr. Meena K.", "Arjun 2026"):
        assert post(live, nickname=name)[1].json() == {"status": "published"}, name


@pytest.mark.parametrize("answer", [{}, {"kind": "insult"}])
def test_without_a_clear_word_from_the_second_judge_it_waits(live, fake, answer):
    fake.second = answer  # nothing at all, as when it is too slow
    assert post(live)[1].json() == {"status": "review"}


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


async def test_the_second_judge_reads_a_beeped_voice_without_its_marks(fake):
    assert await surely_kind(fake, "That ▇▇▇ cheated me, but I moved on.")
    [(_, (_, words))] = [call for call in fake.calls if call[0] == "second_judge"]
    assert "▇" not in words and "cheated me" in words


async def test_a_name_is_judged_the_way_people_read_it(fake):
    assert await decent_name(fake, "Ru\u200cde \uff2eame")
    assert [state for call, (state, _) in fake.calls if call == "yes_probability"] == ["Rude Name"]


@pytest.mark.parametrize("name", ["\u202eemaN eduR", "Ru\u200bde", "\u2067Ravi\u2069", "Ra\u00advi", "Ru\u034fde", "ravi.\u034fcom", "Ru\u3164de", "Ru\u2800de", "Ru\U000e0101de", "Рude", "ravi.🅲🅾🅼", "🇷🇺🇩🇪", "Ru\U0001d159de", "Ru\ufffcde"])
async def test_a_name_with_hidden_characters_waits(fake, name):
    assert not await decent_name(fake, name)


@pytest.mark.parametrize("name", [
    "Starry Laddu", "José", "dev_99", "O'Neil (Chennai)", "ரவி", "मोहन", "রিমা", "પ્રિયા", "ಕಾವ್ಯ", "മഴ", "ଅନୁ", "ਗੁਰਪ੍ਰੀਤ", "పద్మ", "سارہ", "ᱥᱟᱱᱛᱟᱲ", "ꯃꯅꯤ",
    "Ravi 🌻", "Asha ❤️", "Meena ⭐", "Dev 👋🏽"])
async def test_names_in_every_language_of_naanum_go_out(fake, name):
    assert await decent_name(fake, name)


async def test_indian_scripts_keep_their_joiners(fake):
    assert await decent_name(fake, "ക്രിസ്\u200dറ്റി") and await decent_name(fake, "श्री\u200cराम")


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
