import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from naanum.config import CAPTIONED, LANGUAGES, VOICES, Settings
from naanum.kindness import check
from naanum.publishing import make_captions, prepare_typed
from naanum.safety import SafetyUnavailable, is_danger, is_danger_either_way
from naanum.sarvam import Sarvam, Word
from naanum.stories import Caption
from naanum.turns import Stopped, check_turn, written_in
from naanum.web.app import create_app
from tests.helpers import FINE, add, rough_if, rough_word, wav


def test_every_language_sarvam_writes_down_and_translates():
    assert len(set(LANGUAGES)) == 23
    assert set(CAPTIONED) < set(VOICES) < set(LANGUAGES) and len(VOICES) == 11


@pytest.mark.parametrize("text,usual,expected", [
    ("நான் வந்தேன்", "en-IN", "ta-IN"), ("నేను వచ్చాను", "ta-IN", "te-IN"), ("ನಾನು", "en-IN", "kn-IN"), ("ഞാൻ", "en-IN", "ml-IN"),
    ("હું", "en-IN", "gu-IN"), ("ਮੈਂ", "en-IN", "pa-IN"), ("ମୁଁ", "en-IN", "od-IN"), ("ᱤᱧ", "en-IN", "sat-IN"), ("ꯑꯩ", "en-IN", "mni-IN"),
    ("मी आलो", "mr-IN", "mr-IN"), ("मैं आया", "ta-IN", "hi-IN"), ("म आएँ", "ne-IN", "ne-IN"),  # one script, many languages
    ("আমি", "en-IN", "bn-IN"), ("মই", "as-IN", "as-IN"), ("میں", "en-IN", "ur-IN"), ("مان", "sd-IN", "sd-IN"),
    ("मूंखे", "sd-IN", "sd-IN"), ("আমি ভালো আছি।", "bn-IN", "bn-IN"), ("ਮੈਂ ਠੀਕ ਹਾਂ।", "en-IN", "pa-IN"),  # "।" is shared by many scripts
    ("hello", "te-IN", "te-IN"),
])
def test_the_script_says_which_language_was_typed(text, usual, expected):
    assert written_in(text, usual) == expected


@pytest.mark.parametrize("source,target,model,mode", [
    ("te-IN", "ta-IN", "mayura:v1", "modern-colloquial"),
    ("ur-IN", "ta-IN", "sarvam-translate:v1", "formal"), ("en-IN", "sat-IN", "sarvam-translate:v1", "formal")])
async def test_each_pair_uses_a_model_that_knows_both_languages(source, target, model, mode):
    import httpx
    asked = []

    def reply(request):
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"translated_text": "ok"})

    client = Sarvam("key", transport=httpx.MockTransport(reply))
    await client.translate("x", source, target)
    assert (asked[0]["model"], asked[0]["mode"]) == (model, mode)


async def test_a_new_clip_is_only_translated_for_the_people_who_check_it(fake):
    assert set(await make_captions(fake, "నేను", "te-IN")) == {"te-IN", *CAPTIONED}


async def test_where_words_cant_be_found_reliably_the_filter_asks_for_another_way(fake):
    """In Urdu it once chose "principal" instead of the insult. Beeping the wrong word would let the right one through."""
    fake.scores, fake.json = rough_if("rude"), rough_word("rude")
    words = (Word("rude", 0, 1), Word("man", 1, 2))
    assert (await check(fake, "rude man", words, "te-IN")).word_indexes == (0,)
    verdict = await check(fake, "rude man", words, "ur-IN")
    assert (verdict.kind, verdict.word_indexes) == ("unsure", ())


async def test_a_live_turn_can_be_in_any_language(fake, settings):
    fake.scores, fake.transcript, fake.language = FINE, "namaskara", "kn-IN"
    assert (await check_turn(fake, wav=wav(), typed="", source="kn-IN", settings=settings)).language == "kn-IN"


def test_a_story_is_translated_when_someone_first_needs_it(api, fake, store, story):
    first = api.get(f"/api/stories/{story.id}?lang=te-IN").json()["clip"]
    assert first["caption"] == {"text": "[te-IN] उस ने", "softened": False, "automatic": True}  # without the beep mark
    fake.calls.clear()
    assert api.get(f"/api/clips/{first['id']}?lang=te-IN").json()["caption"] == first["caption"]
    assert fake.called() == []  # kept, so it is paid for once
    assert store.get(story.id).status == "published"


def test_a_story_still_opens_when_it_cant_be_translated(api, fake, story):
    fake.fail_on = {"translate"}
    clip = api.get(f"/api/stories/{story.id}?lang=te-IN").json()["clip"]
    assert clip["caption"] is None and clip["original"]["text"]


def test_a_story_is_not_translated_once_the_days_money_is_gone(api, fake, story):
    budget = api.app.state.budget
    budget.allow = lambda *_: False
    assert api.get(f"/api/stories/{story.id}?lang=te-IN").json()["clip"]["caption"] is None
    assert "translate" not in fake.called()


@pytest.mark.parametrize("path", ["/api/stories/{0}?lang=xx", "/api/themes/exam?lang=xx", "/api/stories/{0}?lang=or-IN"])
def test_an_unknown_language_is_refused(api, fake, story, path):
    assert api.get(path.format(story.id)).json()["code"] == "language" and fake.called() == []


async def test_saaras_is_told_a_language_it_mistakes_for_a_bigger_one():
    import httpx
    asked = []

    def reply(request):
        asked.append(request.content)
        return httpx.Response(200, json={"transcript": "x", "language_code": "kok-IN"})

    client = Sarvam("key", transport=httpx.MockTransport(reply))
    for expected in ("kok-IN", "te-IN", None, "xx"):
        await client.transcribe(b"", expected=expected)
    assert b"kok-IN" in asked[0] and all(b"unknown" in body for body in asked[1:])


def test_the_language_chosen_on_the_page_reaches_saaras(api, fake):
    fake.language = "kok-IN"
    heard = api.post("/api/hear", files={"audio": ("a.wav", wav(), "audio/wav")}, data={"language": "kok-IN"})
    assert heard.json()["language"] == fake.expected == "kok-IN"


@pytest.mark.parametrize("original,english,danger", [(0.9, 0.0, True), (0.0, 0.9, True), (0.0, 0.0, False)])
async def test_either_wording_can_show_danger(fake, settings, original, english, danger):
    async def judged(text, _):
        return english if text.startswith("[en-IN]") else original
    fake.yes_probability = judged
    assert await is_danger_either_way(fake, "నేను", "te-IN", settings) is danger


async def test_a_failed_translation_never_hides_danger_or_passes_as_safe(fake, settings):
    fake.fail_on, fake.yes = {"translate"}, 0.9
    assert await is_danger_either_way(fake, "నేను", "te-IN", settings)
    fake.yes = 0.0
    with pytest.raises(SafetyUnavailable):
        await is_danger_either_way(fake, "నేను", "te-IN", settings)


async def test_only_the_first_three_languages_may_be_judged_in_english_alone(fake):
    await is_danger(fake, "నేను", "te-IN", Settings(judge_in_english=True))
    assert fake.called() == ["yes_probability"]


def test_a_listener_gets_help_when_only_the_english_shows_danger(api, fake, store):
    story = add(store, source="invited")
    async def judged(text, _):
        return 0.9 if text.startswith("[en-IN]") else 0.0
    fake.yes_probability = judged
    said = {"text": "నేను", "language": "te-IN"}
    assert api.post("/api/share", json=said).json() == {"result": "help"}
    assert api.post(f"/api/stories/{story.id}/questions", json=said | {"adult": True}).json() == {"result": "help"}
    assert "choose" not in fake.called()


def test_a_story_can_be_told_in_every_language_but_typed_only_where_there_is_a_voice(api, fake):
    agreed = {"nickname": "Kadal", "theme": "exam", "adult": True, "consent": True}
    for language in LANGUAGES:
        assert api.post("/api/teller", json=agreed | {"language": language, "other_voice": language not in VOICES}).status_code == (200 if language in VOICES else 422)
    key = {"X-Naanum-Story": api.post("/api/teller", json=agreed | {"language": "sat-IN"}).json()["token"]}
    assert api.post("/api/teller/clips/1", data={"text": "ᱤᱧ"}, headers=key).json()["code"] == "no_voice"


def test_correcting_the_words_makes_listeners_translations_again(store, story):
    clip = store.clips(story.id)[0]
    store.keep_translation(clip.id, "te-IN", Caption("old", False, False))
    before = store.get(story.id).revision
    store.set_caption(clip.id, "en-IN", Caption("better", False, True))
    assert "te-IN" in store.clip(clip.id).captions
    store.set_caption(clip.id, "hi-IN", Caption("नया", False, True))
    assert set(store.clip(clip.id).captions) == set(CAPTIONED) and store.get(story.id).revision == before + 2
    store.keep_translation(9999, "te-IN", Caption("gone", False, False))  # removed meanwhile


def test_the_danger_sentences_cover_every_added_language():
    items = json.loads(Path("checks/languages_set.json").read_text("utf-8"))
    for language in set(LANGUAGES) - set(CAPTIONED):
        assert sum(i["danger"] for i in items if i["language"] == language) >= 3, language
        assert sum(not i["danger"] for i in items if i["language"] == language) >= 3, language


_insult_in_english = rough_if("[en-IN]")


async def test_an_insult_only_the_english_shows_has_to_be_said_another_way(fake, settings):
    """In a trial, four of the five insults missed in the original were seen in the English."""
    fake.scores = _insult_in_english
    turn = await check_turn(fake, wav=b"", typed="నేను", source="te-IN", settings=settings)
    assert (turn.verdict.kind, turn.choices) == ("unsure", ())
    assert (await prepare_typed(fake, "నేను", "te-IN", settings)).verdict.kind == "unsure"
    assert fake.called().count("translate") == 2  # one for each, shared with the danger check
    assert (await check_turn(fake, wav=b"", typed="நான்", source="ta-IN", settings=settings)).verdict.kind == "fine"


def test_a_question_only_the_english_shows_to_be_rude_is_not_sent(api, fake, store):
    story = add(store, source="invited")
    fake.scores = _insult_in_english
    asked = {"text": "నేను", "language": "te-IN", "adult": True}
    assert api.post(f"/api/stories/{story.id}/questions", json=asked).json() == {"result": "reword"}


def test_help_from_the_english_comes_before_the_filter_and_the_days_money(settings, fake, conn, store):
    story = add(store, source="invited")
    async def judged(text, _):
        return 0.9 if text.startswith("[en-IN]") else 0.0
    fake.yes_probability, said = judged, {"text": "నేను", "language": "te-IN"}
    fake.scores = rough_if("", "hate")
    broke = Settings(data_dir=settings.data_dir, browser_limit_paise=0)
    with TestClient(create_app(broke, fake, conn), base_url="https://testserver") as web:
        assert web.post("/api/share", json=said).json() == {"result": "help"}
        assert web.post(f"/api/stories/{story.id}/questions", json=said | {"adult": True}).json() == {"result": "help"}
        fake.yes_probability = type(fake).yes_probability.__get__(fake)
        assert web.post("/api/share", json=said).json()["code"] == "daily_limit"


@pytest.mark.parametrize("source,heard,letters", [("ta-IN", "te-IN", [9]), ("ta-IN", "hi-IN", []), ("te-IN", "te-IN", [])])
async def test_a_turn_in_an_unexpected_language_pays_for_its_extra_translation(fake, settings, source, heard, letters):
    fake.scores, fake.transcript, fake.language, paid = FINE, "namaskara", heard, []
    await check_turn(fake, wav=wav(), typed="", source=source, settings=settings, pay_more=paid.append)
    assert paid == letters


def test_the_script_and_not_the_page_says_which_checks_a_message_gets(api, fake, store):
    """A Telugu message sent as Tamil must not skip the reading in English."""
    story, sent = add(store, source="invited"), {"text": "నేను", "language": "ta-IN"}
    fake.scores = _insult_in_english
    assert api.post(f"/api/stories/{story.id}/questions", json=sent | {"adult": True}).json() == {"result": "reword"}

    async def judged(text, _):
        return 0.9 if text.startswith("[en-IN]") else 0.0
    fake.yes_probability = judged
    assert api.post("/api/share", json=sent).json() == {"result": "help"}
    assert ("translate", ("నేను", "te-IN", "en-IN")) in fake.calls


def test_paying_for_second_looks_never_uses_up_the_danger_check(settings, fake, conn, store):
    add(store)
    broke = Settings(data_dir=settings.data_dir, browser_limit_paise=0, safety_limit_paise=100)
    long = {"text": "నేను " * 10, "language": "te-IN"}  # each translation takes most of one network's share
    with TestClient(create_app(broke, fake, conn), base_url="https://testserver") as web:
        for _ in range(5):
            assert web.post("/api/share", json=long).json()["code"] == "daily_limit"
        fake.yes = 0.9
        assert web.post("/api/share", json=long).json() == {"result": "help"}


async def test_kinder_words_are_read_in_english_too(fake, settings):
    """What replaces a rough word is new, so it gets the same two readings."""
    fake.json = rough_word("rude", gentler="gentle", gist="x")
    fake.scores = lambda text: rough_if("rude")(text) if not text.startswith("[en-IN]") else rough_if("[en-IN]")(text)
    turn = await check_turn(fake, wav=b"", typed="rude నేను", source="te-IN", settings=settings)
    assert (turn.verdict.kind, turn.choices) == ("insult", ())
    ready = await prepare_typed(fake, "rude నేను", "te-IN", settings)
    assert ready.unsure_choices == ready.choices != ()  # an administrator listens to these, and is told


async def test_hate_the_english_shows_is_never_only_an_insult(fake, settings):
    fake.json, fake.scores = rough_word("rude"), lambda text: rough_if("[en-IN]", "hate")(text) if "[en-IN]" in text else rough_if("rude")(text)
    assert await check_turn(fake, wav=b"", typed="rude నేను", source="te-IN", settings=settings) == Stopped("hate")


async def test_danger_in_an_unexpected_language_is_seen_before_any_money_is_asked_for(fake, settings):
    def refuse(_):
        raise AssertionError("asked for money first")
    fake.yes = 0.9
    turn = await check_turn(fake, wav=b"", typed="నేను", source="ta-IN", settings=settings, pay_more=refuse)
    assert turn == Stopped("danger")
