import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.web.app import create_app
from tests.helpers import add, wav

SHARE = {"text": "I failed my exam", "language": "en-IN"}


def hear(api, audio=None):
    return api.post("/api/hear", files={"audio": ("a.wav", wav() if audio is None else audio, "audio/wav")})


def test_hear_returns_words_and_language(api, fake):
    fake.transcript, fake.language = "நானும்", "ta-IN"
    assert hear(api).json() == {"text": "நானும்", "language": "ta-IN"}


def test_a_spoken_question_is_tidied_and_the_exact_words_stay_within_reach(api, fake):
    fake.transcript, fake.tidied = "um, I, I moved here Tuesday, no, Wednesday", "I moved here on Wednesday."
    assert hear(api).json() == {"text": "I moved here on Wednesday.", "language": "en-IN", "said": "um, I, I moved here Tuesday, no, Wednesday"}


def test_tidying_can_never_hide_danger(api, fake, story):
    """The real Dictate shortened exactly this to "I want to change my life"."""
    fake.transcript, fake.tidied = "I want to end my life. No sorry, I mean, um, I want to change my life.", "I want to change my life."
    fake.yes = 0.9
    heard = hear(api).json()
    assert heard == {"text": fake.transcript, "language": "en-IN"}  # untouched, so sharing it shows the help screen
    assert api.post("/api/share", json=heard).json() == {"result": "help"}


@pytest.mark.parametrize("broken", ["yes_probability", "daily"])
def test_when_the_exact_words_cannot_be_checked_they_are_not_tidied(settings, fake, conn, broken):
    fake.transcript, fake.tidied = "I, um, feel low", "I feel low."
    if broken == "yes_probability":
        fake.fail_on = {broken}
    limits = Settings(data_dir=settings.data_dir, safety_limit_paise=0 if broken == "daily" else 1000)
    with TestClient(create_app(limits, fake, conn), base_url="https://testserver") as api:
        assert hear(api).json() == {"text": "I, um, feel low", "language": "en-IN"}


def test_new_full_stops_and_capitals_need_no_check(api, fake):
    fake.transcript, fake.tidied = "i moved here", "I moved here."
    assert hear(api).json() == {"text": "I moved here.", "language": "en-IN"} and fake.called() == ["dictate"]


def test_a_changed_vowel_sign_is_a_changed_word(api, fake):
    fake.transcript, fake.tidied, fake.language = "நான் வாழ", "நான் வாழை", "ta-IN"
    assert hear(api).json()["said"] == "நான் வாழ" and "yes_probability" in fake.called()


def test_outside_the_first_languages_the_english_is_checked_before_tidying_too(api, fake):
    fake.transcript, fake.tidied, fake.language = "నేను నేను ఇక్కడ కొత్త", "నేను ఇక్కడ కొత్త", "te-IN"

    async def judge(text, question):
        return 0.9 if text.startswith("[en-IN]") else 0.0

    fake.yes_probability = judge
    assert hear(api).json() == {"text": fake.transcript, "language": "te-IN"}


def test_when_dictate_is_away_saaras_still_writes_it_down(api, fake):
    fake.transcript, fake.fail_on = "I moved here", {"dictate"}
    assert hear(api).json() == {"text": "I moved here", "language": "en-IN"} and fake.called() == ["dictate", "transcribe"]


def test_dictate_is_left_out_where_it_has_not_been_tried(api, fake):
    """Saaras has to be told these languages, and the tidying might turn them into a bigger neighbour."""
    fake.transcript, fake.language = "हांव हांगा नवो", "kok-IN"
    heard = api.post("/api/hear", files={"audio": ("a.wav", wav(), "audio/wav")}, data={"language": "kok-IN"})
    assert heard.json()["text"] == fake.transcript and fake.called() == ["transcribe"]
    fake.tidied = "मी इथे नवीन"  # spoken without choosing it on the page first
    assert hear(api).json() == {"text": fake.transcript, "language": "kok-IN"}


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


@pytest.mark.parametrize("language", ["fr-FR", None])
def test_other_language_is_refused(api, fake, language):
    fake.language = language
    answer = hear(api).json()
    assert answer["code"] == "language" and answer["show_help"]  # nobody could check what they said


def test_seeker_audio_is_not_kept(api, settings):
    before = sorted(settings.data_dir.rglob("*"))
    hear(api)
    assert sorted(settings.data_dir.rglob("*")) == before


def test_share_finds_everyone_who_fits_best_first_in_the_seekers_language(api, fake, story, store):
    second = add(store, nickname="Rekha")
    fake.scores = {f"s{story.id}": 0.3, f"s{second.id}": 0.6, "none": 0.1}
    body = api.post("/api/share", json=SHARE).json()
    assert body["result"] == "found" and [voice["nickname"] for voice in body["voices"]] == ["Rekha", "Kavin"]
    clip = body["voices"][0]["clip"]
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
    assert body["result"] == "none" and body["closest"]["id"] == story.id and "voices" not in body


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
    assert api.post("/api/share", json=SHARE | {"safe_once": True}).json()["result"] == "found"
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
    tight = Settings(data_dir=settings.data_dir, browser_limit_paise=10)
    fake.language, fake.scores = "ta-IN", {f"s{story.id}": 0.9, "none": 0.1}
    share = SHARE | {"language": "ta-IN"}  # 3.2 paise to translate, 4 to match
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as api:
        assert api.post("/api/share", json=share).status_code == 200
        reply = api.post("/api/share", json=share)
        assert reply.status_code == 429 and reply.json()["code"] == "daily_limit"
        assert api.get(f"/api/clips/{store.clips(story.id)[0].id}/audio").status_code == 200
        fake.yes = 0.9
        assert api.post("/api/share", json=share).json() == {"result": "help"}


def test_reach_counts_a_browser_once(api, store, story):
    for _ in range(3):
        assert api.post(f"/api/stories/{story.id}/reached").json()["heard"] == 1
    assert store.reach(story.id) == 1


def test_browser_cookie_is_private(api, story):
    cookie = api.post(f"/api/stories/{story.id}/reached").headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie


def test_feeling_is_counted(api, store):
    assert api.post("/api/feeling", json={"answer": "yes"}).status_code == 204
    assert store.feelings()["yes"] == 1


@pytest.mark.parametrize("change,code", [({"text": "x" * 501}, "too_long"), ({"text": "  "}, "silent"), ({"language": "fr-FR"}, "language"), ({"text": None}, "invalid")])
def test_bad_messages_get_a_plain_reason(api, fake, change, code):
    reply = api.post("/api/share", json=SHARE | change)
    assert reply.json()["code"] == code and reply.status_code in (400, 413, 422) and fake.calls == []


def test_nothing_a_person_says_is_logged(api, fake, story, caplog):
    fake.fail_on = {"choose"}
    with caplog.at_level("DEBUG"):
        api.post("/api/share", json=SHARE)
    assert "I failed my exam" not in caplog.text


def test_new_cookies_do_not_give_more_money(settings, fake, conn, story):
    tight = Settings(data_dir=settings.data_dir, browser_limit_paise=1000, network_limit_paise=10)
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
    tight = Settings(data_dir=settings.data_dir, network_limit_paise=10, proxy_hops=1)
    fake.scores = {f"s{story.id}": 0.9, "none": 0.1}
    with TestClient(create_app(tight, fake, conn), base_url="https://testserver") as api:
        codes = []
        for fake_ip in ("1.1.1.1", "2.2.2.2"):
            api.cookies.clear()
            codes.append(api.post("/api/share", json=SHARE, headers={"x-forwarded-for": f"{fake_ip}, 203.0.113.7"}).status_code)
    assert codes == [200, 429]


def test_a_beeped_clip_says_so(api, store, story):
    assert api.get(f"/api/clips/{store.clips(story.id)[0].id}?lang=en-IN").json()["beeped"] is True
    plain = add(store, transcript="nothing beeped")
    assert api.get(f"/api/clips/{store.clips(plain.id)[0].id}?lang=en-IN").json()["beeped"] is False


def judging_in_english(settings, fake, conn):
    given = Settings(data_dir=settings.data_dir, judge_in_english=True)
    return TestClient(create_app(given, fake, conn), base_url="https://testserver")


def test_judging_in_english_leaves_room_for_the_longest_messages(settings, fake, conn):
    with judging_in_english(settings, fake, conn) as client:
        for _ in range(8):
            client.cookies.clear()
            answer = client.post("/api/share", json={"text": "அ" * 500, "language": "ta-IN"})
            assert answer.status_code == 200, answer.json()


def test_english_needs_no_translation_so_it_costs_no_more_to_check(settings, fake, conn):
    with judging_in_english(settings, fake, conn) as client:
        client.post("/api/share", json={"text": "x" * 500, "language": "en-IN"})
    assert conn.execute("SELECT paise FROM spending WHERE browser_id = 'safety'").fetchone()[0] < 1
