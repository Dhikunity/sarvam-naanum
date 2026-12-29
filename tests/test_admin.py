from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.sarvam import Word
from naanum.stories import Caption
from naanum.web.app import create_app
from tests.helpers import add, rough_if, rough_word, wav

PASSWORD = "a long test password"
NEW = {"nickname": "Kavin", "language": "ta-IN", "theme": "exam", "title_en": "Failed", "summary_en": "Hid it",
       "consent": True, "consent_date": "2026-12-01", "video_ok": False}
FINE = {"fine": 0.96, "swearing": 0.01, "insult": 0.01, "hate": 0.01, "details": 0.01}
CAPTIONS = "/admin/api/clips/{}/captions/{}"


@pytest.fixture
def admin(settings, fake, conn):
    fake.json = {"gist": "They hid the result."}
    fake.scores = FINE
    app = create_app(Settings(data_dir=settings.data_dir, admin_password=PASSWORD), fake, conn)
    with TestClient(app, base_url="https://testserver", headers={"X-Naanum": "admin"}) as client:
        client.auth = ("admin", PASSWORD)
        yield client


def upload(admin, story_id, prompt=1, audio=None):
    return admin.post(f"/admin/api/stories/{story_id}/clips", data={"prompt": prompt},
                      files={"audio": ("a.wav", wav() if audio is None else audio, "audio/wav")})


def only(admin):
    [story] = admin.get("/admin/api/stories").json()["stories"]
    return story


@pytest.mark.parametrize("auth", [None, ("admin", "wrong"), ("admin", ""), ("admin", "пароль")])
def test_nothing_opens_without_the_password(admin, story, auth):
    paths = [("GET", "/admin"), ("GET", "/admin/api/stories"), ("POST", "/admin/api/stories"), ("DELETE", f"/admin/api/stories/{story.id}"),
             ("POST", f"/admin/api/stories/{story.id}/publish"), ("POST", "/admin/api/samples"), ("GET", "/admin/api/clips/1/audio")]
    admin.auth = None
    for method, path in paths:
        reply = admin.request(method, path, auth=auth)
        assert reply.status_code == 401 and (auth == ("admin", "пароль") or "www-authenticate" not in reply.headers), path  # some hosts drop that sign-in, so the page asks itself


def test_the_password_opens_the_page_without_the_sign_in_header_some_hosts_drop(admin):
    admin.auth = None
    asked = admin.get("/admin")
    assert asked.status_code == 401 and 'type="password"' in asked.text
    assert admin.post("/admin/enter", data={"password": "wrong"}).status_code == 401 and not admin.cookies.get("naanum_admin")
    entered = admin.post("/admin/enter", data={"password": PASSWORD}, follow_redirects=False)
    cookie = entered.headers["set-cookie"].lower()
    assert entered.status_code == 303 and entered.headers["location"] == "/admin"
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie and PASSWORD not in cookie
    assert admin.get("/admin/api/stories").status_code == 200 and 'type="password"' not in admin.get("/admin").text


@pytest.mark.parametrize("way", ["page", "header"])
def test_the_password_cannot_be_guessed_again_and_again(admin, way):
    def guess(password):
        if way == "page":
            return admin.post("/admin/enter", data={"password": password}, follow_redirects=False).status_code
        return admin.get("/admin/api/stories", auth=("admin", password)).status_code

    admin.auth = None
    inside = admin.post("/admin/enter", data={"password": PASSWORD}, follow_redirects=False).cookies["naanum_admin"]
    admin.cookies.clear()
    assert [guess(f"guess number {n}") for n in range(10)] == [401] * 10
    assert guess("one more") == 429 and guess(PASSWORD) == 429, "even the right one waits, or guessing would go on"
    assert admin.get("/admin/api/stories", headers={"Cookie": f"naanum_admin={inside}"}).status_code == 200, "who is inside stays inside"


def test_the_password_cannot_be_guessed_by_making_up_a_pass(admin, conn):
    from naanum.web.admin import _mark
    admin.auth = None
    assert admin.post("/admin/enter", data={"password": PASSWORD}, follow_redirects=False).status_code == 303
    admin.cookies.clear()
    made_up = f"9999999999.{_mark('9999999999', PASSWORD, '')}"  # the right password, without the part only the server knows
    assert admin.get("/admin/api/stories", headers={"Cookie": f"naanum_admin={made_up}"}).status_code == 401


def test_the_password_page_says_what_went_wrong(admin):
    admin.auth = None
    assert "right password" not in admin.get("/admin").text
    assert "isn’t the right password" in admin.post("/admin/enter", data={"password": "wrong"}).text


def test_an_old_or_changed_pass_opens_nothing(admin):
    admin.auth = None
    admin.post("/admin/enter", data={"password": PASSWORD})
    ends, mark = admin.cookies["naanum_admin"].split(".")
    for made_up in (f"{int(ends) + 9999}.{mark}", f"{ends}.", "", "x.y", f"1.{mark}"):
        admin.cookies.clear()
        assert admin.get("/admin/api/stories", headers={"Cookie": f"naanum_admin={made_up}"}).status_code == 401


def test_the_hosting_check_says_what_works(admin):
    found = admin.get("/admin/api/host", headers={"X-Forwarded-For": "1.1.1.1, 2.2.2.2"}).json()
    assert found == {"sound": True, "bucket": False, "proxies": 2, "believed": 0}


def test_no_password_set_means_nobody_gets_in(api):
    for auth in (None, ("admin", ""), ("admin", "None")):
        assert api.get("/admin/api/stories", auth=auth).status_code == 401


def test_another_website_cannot_press_the_buttons(admin, store, story):
    del admin.headers["X-Naanum"]
    assert admin.delete(f"/admin/api/stories/{story.id}").status_code == 403 and store.get(story.id)
    assert upload(admin, story.id).status_code == 403


def test_every_admin_address_is_locked(admin):
    for route in admin.app.routes:
        if getattr(route, "path", "").startswith("/admin"):
            for method in route.methods - {"HEAD"}:
                assert admin.request(method, route.path.replace("{", "").replace("}", ""), auth=("x", "y")).status_code == 401, route.path


@pytest.mark.parametrize("change", [{"consent": False}, {"consent_date": ""}, {"consent_date": "soon"}, {"consent_date": "2999-01-01"},
                                    {"nickname": "  "}, {"language": "fr-FR"}, {"theme": "love"}])
def test_a_story_needs_consent_and_details(admin, store, change):
    assert admin.post("/admin/api/stories", json=NEW | change).status_code in (400, 422)
    assert store.all() == []


def test_a_missing_consent_box_is_a_clear_400(admin):
    without = {k: v for k, v in NEW.items() if k != "consent"}
    assert admin.post("/admin/api/stories", json=without).status_code == 400


def test_from_recording_to_published(admin, fake, store):
    fake.transcript, fake.language = "நான் ஃபெயில்", "ta-IN"
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    assert upload(admin, story_id).status_code == 200
    story = only(admin)
    assert (story["status"], story["flagged"]) == ("draft", False)
    clip = story["clips"][0]
    assert clip["captions"]["ta-IN"] == {"text": "நான் ஃபெயில்", "softened": False, "checked": True}
    assert clip["captions"]["hi-IN"] == {"text": "[hi-IN] நான் ஃபெயில்", "softened": False, "checked": False}
    assert clip["gist"] == "How are you today, and what did you come through? They hid the result."
    sound = admin.get(clip["audio"])
    assert sound.headers["content-type"] == "audio/mpeg" and len(sound.content) > 500

    assert admin.post(f"/admin/api/stories/{story_id}/publish", json={"revision": story["revision"]}).status_code == 409
    assert admin.post(f"/admin/api/stories/{story_id}/approve", json={"revision": story["revision"]}).status_code == 200
    assert store.published() == []
    assert admin.post(f"/admin/api/stories/{story_id}/publish", json={"revision": story["revision"]}).status_code == 200
    assert [s.id for s in store.published()] == [story_id]


def test_a_version_nobody_looked_at_is_not_published(admin, store):
    s = add(store, published=False)
    seen = store.get(s.id).revision
    store.set_caption(store.clips(s.id)[0].id, "en-IN", Caption("changed", False, False))
    assert admin.post(f"/admin/api/stories/{s.id}/approve", json={"revision": seen}).status_code == 409


def test_a_worrying_recording_is_flagged_and_carries_help(admin, fake, store):
    fake.yes = 0.9
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    upload(admin, story_id)
    story = only(admin)
    assert story["flagged"]
    for step in ("approve", "publish"):
        admin.post(f"/admin/api/stories/{story_id}/{step}", json={"revision": story["revision"]})
    assert store.get(story_id).show_help


@pytest.mark.parametrize("broken", ["transcribe", "yes_probability", "choose", "translate", "complete_json"])
def test_a_failure_half_way_stores_nothing(admin, fake, store, settings, broken):
    fake.fail_on = {broken}
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    assert upload(admin, story_id).status_code == 503
    assert store.clips(story_id) == [] and list((settings.data_dir / "audio").iterdir()) == []


@pytest.mark.parametrize("audio,code", [(wav(31), "too_long"), (wav(0.2), "silent"), (b"junk", "silent")])
def test_bad_recordings_are_explained(admin, fake, audio, code):
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    assert upload(admin, story_id, audio=audio).json()["code"] == code and fake.calls == []


@pytest.mark.parametrize("prompt", [0, 7])
def test_only_six_prompts(admin, story, prompt):
    assert upload(admin, story.id, prompt).status_code == 422


def test_published_stories_refuse_new_recordings_before_spending(admin, fake, story):
    assert upload(admin, story.id).status_code == 409 and upload(admin, 999).status_code == 404
    assert fake.calls == []


def test_checking_a_caption_removes_the_automatic_label(admin, api, store, story):
    clip = store.clips(story.id)[0]
    assert admin.put(CAPTIONS.format(clip.id, "en-IN"), json={"text": " That principal ", "checked": True}).status_code == 200
    assert store.clip(clip.id).captions["en-IN"] == Caption("That principal", True, True)
    assert api.get(f"/api/clips/{clip.id}?lang=en-IN").json()["caption"]["automatic"] is False


def test_captions_must_have_words_and_a_known_language(admin, store, story):
    clip = store.clips(story.id)[0]
    assert admin.put(CAPTIONS.format(clip.id, "en-IN"), json={"text": " ", "checked": True}).status_code == 422
    assert admin.put(CAPTIONS.format(clip.id, "fr-FR"), json={"text": "x", "checked": True}).status_code == 422
    assert admin.put(CAPTIONS.format(999, "en-IN"), json={"text": "x", "checked": True}).status_code == 404


def test_declining_and_removing(admin, store, settings):
    s = add(store, published=False)
    store.teller_approves(s.id, revision=store.get(s.id).revision)
    assert admin.post(f"/admin/api/stories/{s.id}/decline").status_code == 200 and store.get(s.id).status == "declined"
    assert admin.delete(f"/admin/api/stories/{s.id}").status_code == 204
    assert store.get(s.id) is None and list((settings.data_dir / "audio").iterdir()) == []


def test_samples_load_once(admin, store):
    left = []  # a few at a time, because a host may stop any request after 30 seconds
    while not left or left[-1]:
        left.append(admin.post("/admin/api/samples").json()["left"])
    assert left == [31, 27, 23, 19, 15, 11, 7, 3, 0]
    assert admin.post("/admin/api/samples").json() == {"left": 0} and len(store.published()) == 32


def test_private_links_are_not_shown(admin, store, story):
    assert store.get(story.id).token not in admin.get("/admin/api/stories").text


# ---------- the Kind Filter

@pytest.fixture
def rough(admin, fake):
    fake.transcript, fake.language = "அந்த முட்டாள் பிரின்சிபால்", "ta-IN"
    fake.words = tuple(Word(text, i * 0.5, i * 0.5 + 0.4) for i, text in enumerate(fake.transcript.split()))
    fake.scores = rough_if("முட்டாள்")
    fake.json = rough_word("முட்டாள்", gist="A principal.")
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    return story_id


def choose(admin, waiting, choice):
    return admin.post(f"/admin/api/waiting/{waiting['id']}/choice", json={"choice": choice})


def test_a_rough_word_waits_for_the_speakers_choice(admin, store, rough):
    assert upload(admin, rough).json() == {"result": "choose"}
    assert store.clips(rough) == []
    [waiting] = only(admin)["waiting"]
    assert (waiting["prompt"], waiting["kind"], waiting["choices"], waiting["kinder"]) == (1, "insult", ["beep", "kinder"], "அந்த பிரின்சிபால்")
    assert [w["flagged"] for w in waiting["words"]] == [False, True, False]
    original, beeped = (admin.get(f"/admin/api/waiting/{waiting['id']}/audio?beeped={b}") for b in ("false", "true"))
    assert original.status_code == beeped.status_code == 200 and original.content != beeped.content


def test_after_the_choice_the_original_is_gone(admin, store, rough, conn, settings):
    upload(admin, rough)
    [waiting] = only(admin)["waiting"]
    assert choose(admin, waiting, "beep").status_code == 200
    assert only(admin)["waiting"] == [] and store.clips(rough)[0].captions["ta-IN"].text == "அந்த ▇▇▇ பிரின்சிபால்"
    assert admin.get(f"/admin/api/waiting/{waiting['id']}/audio").status_code == 404
    conn.commit()
    assert "முட்டாள்".encode() not in (settings.data_dir / "naanum.db").read_bytes()


def test_a_choice_that_was_not_offered_is_refused(admin, store, rough):
    upload(admin, rough)
    [waiting] = only(admin)["waiting"]
    assert choose(admin, waiting, "keep").status_code == 409 and store.clips(rough) == []


def test_a_choice_about_an_older_recording_is_refused(admin, rough):
    upload(admin, rough)
    [old] = only(admin)["waiting"]
    upload(admin, rough)
    assert choose(admin, old, "beep").status_code == 404 and len(only(admin)["waiting"]) == 1


def test_hate_is_refused_and_not_kept(admin, fake, store, conn, rough):
    fake.scores = FINE | {"fine": 0.05, "hate": 0.92}
    assert upload(admin, rough).json() == {"result": "refused"}
    assert only(admin)["waiting"] == [] and store.clips(rough) == []


def test_a_refused_recording_still_tells_the_administrator_about_danger(admin, fake, store, rough):
    fake.scores, fake.yes = FINE | {"fine": 0.05, "hate": 0.92}, 0.9
    assert upload(admin, rough).json() == {"result": "refused"}
    assert store.get(rough).flagged


def test_a_story_cannot_go_out_while_a_choice_is_waiting(admin, fake, store, rough):
    fake.scores = FINE
    upload(admin, rough, 1)
    fake.scores = rough_if("முட்டாள்")
    upload(admin, rough, 2)
    assert admin.post(f"/admin/api/stories/{rough}/approve", json={"revision": store.get(rough).revision}).status_code == 409


def test_a_failure_while_finishing_keeps_the_recording_waiting(admin, fake, store, rough):
    upload(admin, rough)
    [waiting] = only(admin)["waiting"]
    fake.fail_on = {"translate"}
    assert choose(admin, waiting, "beep").status_code == 503
    assert len(only(admin)["waiting"]) == 1 and store.clips(rough) == []


def test_danger_is_shown_at_once_even_if_nobody_ever_chooses(admin, fake, store, rough):
    fake.yes = 0.9
    assert upload(admin, rough).json() == {"result": "choose"}
    assert store.get(rough).flagged
    store.clear_unfinished(datetime.now(timezone.utc) + timedelta(hours=25))
    assert store.get(rough).flagged


def test_a_story_published_while_we_listened_is_not_changed(admin, fake, store, rough, monkeypatch):
    listen = fake.transcribe

    async def slow(*args, **more):
        store._conn.execute("UPDATE story SET status = 'published' WHERE id = ?", (rough,))
        return await listen(*args, **more)

    monkeypatch.setattr(fake, "transcribe", slow)
    assert upload(admin, rough).status_code == 409 and only(admin)["waiting"] == []


def test_removing_a_story_removes_what_is_waiting(admin, conn, rough):
    upload(admin, rough)
    admin.delete(f"/admin/api/stories/{rough}")
    assert conn.execute("SELECT COUNT(*) FROM waiting").fetchone()[0] == 0


def test_recordings_nobody_chose_for_are_deleted_after_a_day(admin, store, rough):
    upload(admin, rough)
    now = datetime.now(timezone.utc)
    store.clear_unfinished(now + timedelta(hours=23))
    assert len(only(admin)["waiting"]) == 1
    store.clear_unfinished(now + timedelta(hours=25))
    assert only(admin)["waiting"] == []


# ---------- stories that storytellers record themselves

@pytest.fixture
def told(admin, store, fake):
    path = admin.post("/admin/api/invites").json()["path"]
    assert path.startswith("/tell#")
    token = path.removeprefix("/tell#")
    agreed = {"nickname": "Kadal", "language": "ta-IN", "theme": "other", "adult": True, "consent": True}
    headers = {"X-Naanum-Story": token}
    assert admin.post("/api/teller", json=agreed, headers=headers).status_code == 200
    admin.post("/api/teller/clips/1", headers=headers, data={"text": "நான்"})
    return store.by_token(token)


def put_about(admin, store, story_id, **changes):
    words = {"theme": "exam", "title_en": "Failed an exam", "summary_en": "Told their mother", "revision": store.get(story_id).revision}
    return admin.put(f"/admin/api/stories/{story_id}", json=words | changes)


def send_for_review(store, story):
    store.teller_approves(story.id, revision=store.get(story.id).revision)


def test_the_administrator_cannot_open_a_story_before_the_storyteller_approves(admin, store, told):
    view = only(admin)
    clip = store.clips(told.id)[0]
    assert view["clips"] == view["waiting"] == [] and view["source"] == "invited"
    assert admin.get(f"/admin/api/clips/{clip.id}/audio").status_code == 404
    assert admin.put(CAPTIONS.format(clip.id, "ta-IN"), json={"text": "x", "checked": True}).status_code == 404
    send_for_review(store, told)
    assert len(only(admin)["clips"]) == 1 and admin.get(f"/admin/api/clips/{clip.id}/audio").status_code == 200


def test_the_administrator_cannot_approve_or_record_for_them(admin, store, told):
    revision = store.get(told.id).revision
    assert admin.post(f"/admin/api/stories/{told.id}/approve", json={"revision": revision}).status_code == 409
    assert upload(admin, told.id).status_code == 409


def test_the_administrator_never_sees_their_private_link(admin, told):
    assert told.token not in admin.get("/admin/api/stories").text


def test_the_administrator_cannot_hear_what_they_are_still_choosing_about(admin, store, told):
    store.hold(told.id, 2, b"private", "{}")
    waiting = store.all_waiting(told.id)[0]
    assert only(admin)["waiting"] == [] and only(admin)["choosing"]
    assert admin.get(f"/admin/api/waiting/{waiting.id}/audio").status_code == 404
    assert admin.post(f"/admin/api/waiting/{waiting.id}/choice", json={"choice": "keep"}).status_code == 404


def test_the_description_used_for_matching_can_be_corrected(admin, store, told):
    send_for_review(store, told)
    before = store.get(told.id).revision
    assert put_about(admin, store, told.id).status_code == 200
    now = store.get(told.id)
    assert (now.theme, now.title_en, now.summary_en, now.revision) == ("exam", "Failed an exam", "Told their mother", before)
    assert put_about(admin, store, told.id, title_en=" ").status_code == 422


def test_an_unsure_answer_is_pointed_out(admin, store, told):
    send_for_review(store, told)
    assert only(admin)["clips"][0]["unsure"] is False


def test_a_description_written_before_an_answer_changed_is_pointed_out(admin, store, told):
    send_for_review(store, told)
    put_about(admin, store, told.id)
    assert only(admin)["description_old"] is False
    admin.post("/api/teller/clips/1", headers={"X-Naanum-Story": told.token}, data={"text": "வேற"})
    send_for_review(store, told)
    assert only(admin)["description_old"] is True and only(admin)["title_en"] == "Failed an exam"
    put_about(admin, store, told.id)
    assert only(admin)["description_old"] is False


def test_an_old_page_cannot_save_a_description_over_newer_answers(admin, store, told):
    send_for_review(store, told)
    put_about(admin, store, told.id)
    on_screen = store.get(told.id).revision
    admin.post("/api/teller/clips/1", headers={"X-Naanum-Story": told.token}, data={"text": "வேற"})
    send_for_review(store, told)
    assert put_about(admin, store, told.id, title_en="They named Suresh", revision=on_screen).status_code == 409
    assert store.get(told.id).title_en == "Failed an exam" and only(admin)["description_old"] is True


def test_a_description_cannot_be_confirmed_while_the_answers_are_private(admin, store, told):
    assert put_about(admin, store, told.id).status_code == 409 and store.get(told.id).title_en == ""


def test_replacing_a_recording_or_caption_asks_the_administrator_to_check_their_own_description(admin, store, fake):
    fake.transcript, fake.language = "நான்", "ta-IN"
    story_id = admin.post("/admin/api/stories", json=NEW).json()["id"]
    upload(admin, story_id)
    upload(admin, story_id, prompt=2)
    assert only(admin)["description_old"] is False  # new answers take nothing out
    upload(admin, story_id)
    assert only(admin)["description_old"] is True
    upload(admin, story_id, prompt=3)
    assert only(admin)["description_old"] is True  # still not checked
    put_about(admin, store, story_id)
    assert only(admin)["description_old"] is False
    admin.put(CAPTIONS.format(store.clips(story_id)[0].id, "en-IN"), json={"text": "x", "checked": True})
    assert only(admin)["description_old"] is True


@pytest.mark.parametrize("source,published,allowed", [("invited", True, False), ("visitor", True, False), ("admin", True, False), ("admin", False, True)])
def test_a_speakers_own_words_never_change_once_they_have_approved_them(admin, store, source, published, allowed):
    s = add(store, language="ta-IN", published=published, source=source)
    clip = store.clips(s.id)[0]
    mine = clip.captions["ta-IN"].text
    edited = admin.put(CAPTIONS.format(clip.id, "ta-IN"), json={"text": "வேற வார்த்தை", "checked": True})
    assert edited.status_code == (200 if allowed else 409)
    assert (store.clip(clip.id).captions["ta-IN"].text == mine) is not allowed
    # Ticking them as checked, and correcting a translation, are still possible.
    assert admin.put(CAPTIONS.format(clip.id, "ta-IN"), json={"text": store.clip(clip.id).captions["ta-IN"].text, "checked": True}).status_code == 200
    assert admin.put(CAPTIONS.format(clip.id, "en-IN"), json={"text": "Me too.", "checked": True}).status_code == 200
