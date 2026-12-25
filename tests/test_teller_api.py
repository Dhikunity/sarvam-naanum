import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.sarvam import Word
from naanum.stories import StoryStore
from naanum.web.app import create_app
from tests.helpers import rough_if, rough_word, wav

FINE = {"fine": 0.96, "swearing": 0.01, "insult": 0.01, "hate": 0.01, "details": 0.01}
AGREED = {"nickname": "Kadal", "language": "ta-IN", "theme": "exam", "adult": True, "consent": True, "video_ok": False}


@pytest.fixture(autouse=True)
def tamil(fake):
    fake.transcript, fake.language, fake.scores = "அந்த முட்டாள் பிரின்சிபால்", "ta-IN", FINE
    fake.words = tuple(Word(text, i * 0.5, i * 0.5 + 0.4) for i, text in enumerate(fake.transcript.split()))
    fake.json = rough_word("முட்டாள்", gist="A principal mocked them.")


def rough(fake, kind="insult"):
    fake.scores = rough_if("முட்டாள்", kind)


def key(token):
    return {"X-Naanum-Story": token}


def start(api, invite=None, **changes):
    return api.post("/api/teller", json=AGREED | changes, headers=key(invite) if invite else {})


@pytest.fixture
def token(api, store):
    return start(api, store.invite()).json()["token"]


def record(api, token, prompt=1, audio=None):
    return api.post(f"/api/teller/clips/{prompt}", headers=key(token),
                    files={"audio": ("a.wav", wav() if audio is None else audio, "audio/wav")})


def write(api, token, text, prompt=1):
    return api.post(f"/api/teller/clips/{prompt}", headers=key(token), data={"text": text})


def look(api, token):
    return api.get("/api/teller", headers=key(token))


def choose(api, token, waiting, choice):
    return api.post(f"/api/teller/waiting/{waiting['id']}/choice", headers=key(token), json={"choice": choice})


def approve(api, token):
    return api.post("/api/teller/approve", headers=key(token), json={"revision": look(api, token).json()["revision"]})


# ---------- agreeing

@pytest.mark.parametrize("missing", ["adult", "consent"])
def test_nothing_starts_without_agreeing_and_being_an_adult(api, store, missing):
    assert start(api, **{missing: False}).status_code == 400
    without = {k: v for k, v in AGREED.items() if k != missing}
    assert api.post("/api/teller", json=without).status_code == 400
    assert store.all() == []


@pytest.mark.parametrize("change", [{"nickname": "  "}, {"nickname": "x" * 41}, {"language": "fr-FR"}, {"theme": "love"}])
def test_details_are_checked(api, store, change):
    assert start(api, **change).status_code == 422 and store.all() == []


def test_consent_is_kept_with_the_day_and_video_only_when_asked(api, store):
    start(api), start(api, video_ok=True)
    with_video, without = store.all()
    assert with_video.video_ok and not without.video_ok and without.consent_at


# ---------- the private link

@pytest.mark.parametrize("token", ["", "wrong", None])
def test_an_unknown_link_opens_nothing(api, story, token):
    headers = {} if token is None else key(token)
    calls = [("GET", ""), ("DELETE", ""), ("POST", "/approve"), ("POST", "/clips/1"), ("POST", "/waiting/1/choice"),
             ("GET", "/waiting/1/audio"), ("GET", "/clips/1/audio")]
    for method, path in calls:
        body = {"json": {"revision": 1, "choice": "keep"}} if path != "/clips/1" else {"data": {"text": "x"}}
        reply = api.request(method, f"/api/teller{path}", headers=headers, **(body if method == "POST" else {}))
        assert (reply.status_code, reply.json()["code"]) == (404, "gone"), path


def test_an_invitation_is_also_the_private_link(api, store):
    invite = store.invite()
    assert look(api, invite).json() == {"status": "invited"}
    assert start(api, invite).json() == {"token": invite}
    assert look(api, invite).json()["status"] == "draft"
    assert start(api, invite).json() == {"token": invite} and len(store.all()) == 1  # pressed twice


def test_an_old_invitation_no_longer_works(api, store, conn):
    invite = store.invite()
    conn.execute("UPDATE invite SET made = ?", ((datetime.now(timezone.utc) - timedelta(days=15)).isoformat(),))
    assert look(api, invite).status_code == 404 and start(api, invite).status_code == 404


def test_the_link_works_on_a_second_device(api, token, settings, fake, conn):
    record(api, token)
    with TestClient(create_app(settings, fake, conn), base_url="https://testserver") as other:
        assert look(other, token).json()["clips"] == look(api, token).json()["clips"] != []


def test_one_storyteller_cannot_reach_anothers_recordings(api, store, fake, token):
    record(api, token)
    rough(fake)
    record(api, token, 2)
    mine = look(api, token).json()
    other = start(api, store.invite()).json()["token"]
    clip, waiting = mine["clips"][0]["id"], mine["waiting"][0]
    assert api.get(f"/api/teller/clips/{clip}/audio", headers=key(token)).status_code == 200
    assert api.get(f"/api/teller/clips/{clip}/audio", headers=key(other)).status_code == 404
    assert api.get(f"/api/teller/waiting/{waiting['id']}/audio", headers=key(other)).status_code == 404
    assert choose(api, other, waiting, "beep").status_code == 404


def test_private_replies_are_never_stored_by_the_browser(api, token):
    assert look(api, token).headers["cache-control"] == "no-store"


# ---------- recording and writing

def test_a_recorded_answer_gets_captions(api, token):
    assert record(api, token).json() == {"result": "added", "danger": False}
    [clip] = look(api, token).json()["clips"]
    assert clip["prompt"] == 1 and set(clip["captions"]) == {"ta-IN", "hi-IN", "en-IN"} and not clip["computer_voice"]


def test_a_written_answer_is_read_by_a_labelled_computer_voice(api, fake, store, token):
    assert write(api, token, "  நான் ஃபெயில் ஆயிட்டேன்  ").json()["result"] == "added"
    assert "transcribe" not in fake.called() and ("speak", ("நான் ஃபெயில் ஆயிட்டேன்", "ta-IN")) in fake.calls
    record(api, token, 2)
    assert [c["computer_voice"] for c in look(api, token).json()["clips"]] == [True, False]


@pytest.mark.parametrize("text,code", [("", "silent"), ("   ", "silent"), ("x" * 501, "too_long")])
def test_written_answers_have_the_same_limits(api, fake, token, text, code):
    assert write(api, token, text).json()["code"] == code and fake.calls == []


def test_an_answer_needs_words_or_sound(api, token):
    assert api.post("/api/teller/clips/1", headers=key(token)).json()["code"] == "silent"
    assert write(api, token, "x", prompt=7).status_code == 422


def test_danger_shows_help_and_marks_the_story_for_good(api, fake, store, token):
    fake.yes = 0.9
    assert record(api, token).json() == {"result": "added", "danger": True}
    approve(api, token)
    [story] = store.all()
    store.publish(story.id, revision=story.revision, show_help=False)
    assert store.get(story.id).show_help


def test_a_failed_safety_check_keeps_nothing(api, fake, store, token):
    fake.fail_on = {"yes_probability"}
    assert record(api, token).json() == {"code": "unavailable", "message": "Naanum can't do this right now. Please try again.", "show_help": True}
    assert look(api, token).json()["clips"] == look(api, token).json()["waiting"] == []


# ---------- the Kind Filter

def test_a_rough_word_waits_for_the_storytellers_choice(api, fake, token):
    rough(fake)
    assert record(api, token).json()["result"] == "choose"
    [waiting] = look(api, token).json()["waiting"]
    assert (waiting["kind"], waiting["choices"], waiting["typed"]) == ("insult", ["beep", "kinder"], False)
    original, beeped = (api.get(f"/api/teller/waiting/{waiting['id']}/audio?beeped={b}", headers=key(token)) for b in ("false", "true"))
    assert original.content != beeped.content
    assert choose(api, token, waiting, "keep").status_code == 409
    assert choose(api, token, waiting, "kinder").json() == {"result": "added"}
    view = look(api, token).json()
    assert view["waiting"] == [] and view["clips"][0]["captions"]["ta-IN"]["softened"]


def test_private_details_can_only_be_beeped(api, fake, token):
    rough(fake, "details")
    record(api, token)
    assert look(api, token).json()["waiting"][0]["choices"] == ["beep"]


def test_hate_cannot_be_finished(api, fake, token):
    rough(fake, "hate")
    assert record(api, token).json()["result"] == "refused"
    view = look(api, token).json()
    assert view["waiting"] == view["clips"] == []


@pytest.mark.parametrize("choice,spoken", [("beep", "அந்த பிரின்சிபால்"), ("kinder", "அந்த நல்ல பிரின்சிபால்")])
def test_a_rough_written_word_is_never_read_aloud(api, fake, token, choice, spoken):
    rough(fake)
    fake.json["found"][0]["gentler"] = "நல்ல"
    write(api, token, fake.transcript)
    [waiting] = look(api, token).json()["waiting"]
    assert waiting["typed"] and waiting["choices"] == ["beep", "kinder"]
    assert api.get(f"/api/teller/waiting/{waiting['id']}/audio", headers=key(token)).status_code == 404
    choose(api, token, waiting, choice)
    assert ("speak", (spoken, "ta-IN")) in fake.calls
    assert "முட்டாள்" not in str(look(api, token).json())


def test_an_unsure_answer_is_kept_and_the_administrator_is_told(api, fake, store, token):
    fake.scores = {kind: 0.2 for kind in FINE}
    assert record(api, token).json()["result"] == "added"
    [story] = store.all()
    assert store.clips(story.id)[0].unsure


@pytest.mark.parametrize("left,unsure", [({kind: 0.2 for kind in FINE}, True), (FINE, False)])
def test_the_administrator_is_told_when_the_beeped_answer_is_still_a_close_call(api, fake, store, token, left, unsure):
    fake.scores = lambda said: rough_if("முட்டாள்")(said) if "முட்டாள்" in said else left
    record(api, token)
    [waiting] = look(api, token).json()["waiting"]
    assert choose(api, token, waiting, "beep").json() == {"result": "added"}
    [story] = store.all()
    assert store.clips(story.id)[0].unsure is unsure


# ---------- approving, reaching people and removing

def test_approval_sends_the_story_to_the_administrator_with_a_description(api, store, token):
    record(api, token), record(api, token, 4)
    assert approve(api, token).json()["status"] == "review"
    [story] = store.all()
    assert story.title_en == "A principal mocked them." and "What small step helped you most?" in story.summary_en


def test_only_what_was_on_screen_can_be_approved(api, store, token):
    record(api, token)
    seen = look(api, token).json()["revision"]
    record(api, token, 2)
    assert api.post("/api/teller/approve", headers=key(token), json={"revision": seen}).status_code == 409
    assert store.all()[0].status == "draft"


def test_the_first_answer_and_every_choice_are_needed(api, fake, token):
    record(api, token, 2)
    assert approve(api, token).status_code == 409
    record(api, token, 1)
    rough(fake)
    record(api, token, 3)
    assert approve(api, token).status_code == 409


def test_a_changed_answer_needs_approval_again(api, store, token):
    record(api, token)
    approve(api, token)
    record(api, token)
    assert store.all()[0].status == "draft"


def test_a_published_story_shows_its_reach_and_cannot_be_changed(api, store, token):
    record(api, token)
    approve(api, token)
    [story] = store.all()
    store.publish(story.id, revision=story.revision)
    for browser in "abc":
        store.record_reach(story.id, browser)
    assert (look(api, token).json()["status"], look(api, token).json()["reach"]) == ("published", 3)
    assert record(api, token).json()["code"] == "closed"


def test_removing_leaves_nothing_behind(api, store, conn, settings, fake, token):
    record(api, token)
    rough(fake)
    record(api, token, 2)
    assert api.delete("/api/teller", headers=key(token)).status_code == 204
    assert look(api, token).status_code == 404 and list((settings.data_dir / "audio").iterdir()) == []
    assert [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("story", "clip", "caption", "waiting", "invite")] == [0] * 5


# ---------- cost

@pytest.fixture
def small(settings, fake, conn):
    limits = Settings(data_dir=settings.data_dir, daily_limit_paise=300, browser_limit_paise=300, invited_limit_paise=700)
    with TestClient(create_app(limits, fake, conn), base_url="https://testserver") as client:
        yield client


def test_an_invited_storyteller_is_not_stopped_by_the_public_limits(small, store):
    visitor = start(small).json()["token"]
    assert record(small, visitor, audio=wav(25)).status_code == 200
    stopped = record(small, visitor, audio=wav(25))
    assert (stopped.status_code, stopped.json()["code"]) == (429, "daily_limit")
    guest = start(small, store.invite()).json()["token"]
    assert record(small, guest, audio=wav(25)).status_code == 200


def test_invitations_have_a_daily_limit_of_their_own(small, store):
    guest = start(small, store.invite()).json()["token"]
    codes = [record(small, guest, audio=wav(25)).status_code for _ in range(5)]
    assert codes[0] == 200 and codes[-1] == 429
    visitor = start(small).json()["token"]
    assert record(small, visitor, audio=wav(25)).status_code == 200  # and the public still has its own


def test_empty_stories_from_visitors_are_cleared_after_a_day(api, store, conn):
    empty, kept, invited = start(api).json()["token"], start(api).json()["token"], start(api, store.invite()).json()["token"]
    record(api, kept)
    store.clear_unfinished(datetime.now(timezone.utc) + timedelta(hours=23))
    assert len(store.all()) == 3
    store.clear_unfinished(datetime.now(timezone.utc) + timedelta(hours=25))
    assert store.by_token(empty) is None and store.by_token(kept) and store.by_token(invited)


def test_the_page_opens(api):
    reply = api.get("/tell")
    assert reply.status_code == 200 and "text/html" in reply.headers["content-type"]
    assert "media-src 'self' blob:" in reply.headers["content-security-policy"]


async def test_the_same_choice_sent_many_times_is_only_paid_for_once(api, fake, token, monkeypatch):
    rough(fake)
    record(api, token)
    [waiting] = look(api, token).json()["waiting"]
    translate, started, may_finish = fake.translate, asyncio.Event(), asyncio.Event()

    async def held_up(*args):
        started.set()
        await may_finish.wait()
        return await translate(*args)

    monkeypatch.setattr(fake, "translate", held_up)
    fake.calls.clear()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(api.app), base_url="https://testserver", timeout=5) as client:
        def press():
            return client.post(f"/api/teller/waiting/{waiting['id']}/choice", headers=key(token), json={"choice": "beep"})

        first = asyncio.create_task(press())
        await started.wait()
        assert [(await asyncio.wait_for(press(), 5)).status_code for _ in range(3)] == [409] * 3
        may_finish.set()
        assert (await first).status_code == 200
    assert fake.called().count("translate") == 2 and len(look(api, token).json()["clips"]) == 1


def test_a_choice_can_be_tried_again_after_a_failure(api, fake, token):
    rough(fake)
    record(api, token)
    [waiting] = look(api, token).json()["waiting"]
    fake.fail_on = {"translate"}
    assert choose(api, token, waiting, "beep").status_code == 503
    fake.fail_on = set()
    assert choose(api, token, waiting, "beep").status_code == 200


def test_sharing_again_keeps_the_administrators_corrections(api, store, token):
    record(api, token)
    approve(api, token)
    [story] = store.all()
    store.describe(story.id, theme="job", title_en="Corrected", summary_en="By a person", revision=store.get(story.id).revision)
    record(api, token, 2)
    approve(api, token)
    assert (store.get(story.id).theme, store.get(story.id).title_en, store.get(story.id).summary_en) == ("job", "Corrected", "By a person")


def test_a_language_naanum_does_not_know_is_refused(api, fake, token):
    fake.language = "ml-IN"
    assert record(api, token).json()["code"] == "language" and "translate" not in fake.called()
    fake.language = "en-IN"  # Tamil mixed with English is often heard as English
    assert record(api, token).json()["result"] == "added"


def test_a_replaced_answer_leaves_nothing_in_the_description(api, fake, store, conn, token):
    fake.json["gist"] = "They named Suresh."
    record(api, token)
    approve(api, token)
    fake.json["gist"] = "Someone mocked them."
    record(api, token)
    assert "Suresh" not in str(conn.execute("SELECT title_en, summary_en FROM story").fetchone()[:])  # even before sharing again
    approve(api, token)
    [story] = store.all()
    assert story.title_en == "Someone mocked them." and "Suresh" not in story.summary_en


def test_visitors_cannot_start_endless_stories_and_use_nobodys_allowance(api, conn, store):
    from naanum.budget import STARTS_PER_NETWORK
    for _ in range(STARTS_PER_NETWORK):
        api.cookies.clear()
        assert start(api).status_code == 200
    assert start(api).json()["code"] == "daily_limit"
    assert conn.execute("SELECT COUNT(*) FROM spending").fetchone()[0] == 0
    assert start(api, store.invite()).status_code == 200  # invited people always get in
