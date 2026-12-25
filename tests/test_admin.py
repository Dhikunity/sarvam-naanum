import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.stories import Caption
from naanum.web.app import create_app
from tests.helpers import add
from tests.test_seeker_api import wav

PASSWORD = "a long test password"
NEW = {"nickname": "Kavin", "language": "ta-IN", "theme": "exam", "title_en": "Failed", "summary_en": "Hid it",
       "consent": True, "consent_date": "2026-12-01", "video_ok": False}
CAPTIONS = "/admin/api/clips/{}/captions/{}"


@pytest.fixture
def admin(settings, fake, conn):
    fake.json = {"gist": "They hid the result."}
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
        assert reply.status_code == 401 and "Basic" in reply.headers["www-authenticate"], path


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
    assert clip["gist"] == "What happened? They hid the result."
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


@pytest.mark.parametrize("broken", ["transcribe", "yes_probability", "translate", "complete_json"])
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
    assert admin.post("/admin/api/samples").json() == {"added": 6}
    assert admin.post("/admin/api/samples").json() == {"added": 0} and len(store.published()) == 6


def test_private_links_are_not_shown(admin, store, story):
    assert store.get(story.id).token not in admin.get("/admin/api/stories").text
