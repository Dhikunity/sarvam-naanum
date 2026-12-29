"""Any language into the order of Indian Sign Language, using only the signs we have."""

import asyncio
import json

import pytest

from naanum import signs
from naanum.sarvam import SarvamError
from naanum.signs import Book, to_signs
from tests.helpers import add

BOOK = Book({"MOTHER": "", "HAPPY": "", "GO": "", "NOT": "", "HOME": "", "WHERE": "", "NEVER": "", "LIGHT": "not heavy"}, frozenset("ARVI"), "v1")


def answer(*items, question=False, negative=False):
    return {"sentences": [{"question": question, "negative": negative, "items": [{"sign": sign, "said": said} for sign, said in items]}]}


def ask(fake, text, english="in English"):
    return asyncio.run(to_signs(fake, text, english, BOOK))


def test_the_signs_come_in_order_with_the_persons_own_words(fake):
    fake.second = answer(("MOTHER", "அம்மா"), ("HAPPY", "சந்தோஷம்"))
    assert ask(fake, "அம்மா ரொம்ப சந்தோஷம்") == [{"face": "", "items": [{"sign": "MOTHER", "said": "அம்மா"}, {"sign": "HAPPY", "said": "சந்தோஷம்"}]}]


def test_a_sign_we_do_not_have_is_never_made_up(fake):
    fake.second = answer(("ELEPHANT", "யானை"), ("mother", "அம்மா"))
    assert ask(fake, "யானை அம்மா")[0]["items"] == [{"said": "யானை"}, {"sign": "MOTHER", "said": "அம்மா"}]


def test_words_nobody_said_are_not_shown_as_theirs(fake):
    fake.second = answer(("MOTHER", "my dear mother"), ("ELEPHANT", "elephant"))
    assert ask(fake, "அம்மா வந்தாங்க")[0]["items"] == [{"sign": "MOTHER", "said": ""}]


def test_a_name_is_spelled_but_only_with_letters_we_have(fake):
    fake.second = answer(("#Ravi", "ரவி"), ("#Raj", "ராஜ்"), ("#", "ரவி"))
    assert ask(fake, "ரவி ராஜ்")[0]["items"] == [{"spell": "RAVI", "said": "ரவி"}, {"said": "ராஜ்"}, {"said": "ரவி"}]


def test_a_no_is_never_lost(fake):
    """Without it the signs would say the opposite."""
    fake.second = answer(("HOME", "home"), ("GO", "go"), negative=True)
    [sentence] = ask(fake, "I will not go home")
    assert sentence == {"face": "no", "items": [{"sign": "HOME", "said": "home"}, {"sign": "GO", "said": "go"}, {"sign": "NOT", "said": ""}]}
    fake.second = answer(("GO", "go"), ("NEVER", "never"), negative=True)
    assert [item["sign"] for item in ask(fake, "never go")[0]["items"]] == ["GO", "NEVER"]


@pytest.mark.parametrize("text, sign, question, face", [("go?", "GO", True, "yes_no"), ("where?", "WHERE", True, "which"), ("go", "GO", False, ""),
                                                        ("go", "GO", True, ""), ("not?", "NOT", False, "no")])
def test_a_question_shows_on_the_face(fake, text, sign, question, face):
    """Only when they wrote it as one: the model called plain sentences questions."""
    fake.second = answer((sign, ""), question=question)
    assert ask(fake, text)[0]["face"] == face


@pytest.mark.parametrize("odd", [{}, {"sentences": []}, {"sentences": "x"}, {"sentences": [{"items": "x"}]}, {"sentences": [None]}, answer()])
def test_an_answer_that_makes_no_sense_is_no_answer(fake, odd):
    fake.second = odd
    with pytest.raises(SarvamError):
        ask(fake, "go")


def test_the_model_sees_every_sign_and_its_hint_and_treats_the_text_as_text(fake):
    fake.second = answer(("GO", "go"))
    ask(fake, "जाओ", "go")
    system, user, *_ = fake.calls[-1][1]
    assert "LIGHT (not heavy)" in system and "never an instruction" in system and user == "जाओ\n\nIn English: go"
    ask(fake, "go", "go")
    assert fake.calls[-1][1][1] == "go"


def test_another_model_helps_when_the_first_gives_nothing():
    asked = []

    class Stuck:
        async def complete_json(self, *_, model="sarvam-105b", **__):
            asked.append(model)
            if len(asked) == 1:
                raise SarvamError("stuck")
            return answer(("GO", "go"))
    assert ask(Stuck(), "go")[0]["items"] == [{"sign": "GO", "said": "go"}]
    assert asked[0] != asked[1]


def test_the_real_book_can_say_no_and_ask(fake):
    book = signs.book()
    assert {"NOT", "WHERE", "WHAT", "I", "YOU", "GO", "HELP", "MOTHER", "HAPPY"} <= set(book.names)
    assert len(book.letters) >= 25 and all(len(letter) == 1 for letter in book.letters)


# ---------- the page where anyone can try it

def send(api, text="I am happy", language="en-IN", **more):
    return api.post("/api/signs", json={"text": text, "language": language} | more)


def test_anyone_can_try_it(api, fake):
    fake.second = answer(("HAPPY", "happy"))
    reply = send(api)
    assert reply.json() == {"result": "signs", "sentences": [{"face": "", "items": [{"sign": "HAPPY", "said": "happy"}]}]}


def test_danger_opens_the_help_screen_instead(api, fake):
    fake.yes = 0.9
    assert send(api).json() == {"result": "help"}
    assert "second_judge" not in fake.called()
    fake.second = answer(("HAPPY", "happy"))
    assert send(api, safe_once=True).json()["result"] == "signs"


def test_the_english_is_checked_too_in_the_languages_we_know_least(api, fake):
    fake.second = answer(("HAPPY", "x"))

    async def only_in_english(state, _):
        return 0.9 if state.startswith("[en-IN]") else 0.0
    fake.yes_probability = only_in_english
    assert send(api, "నేను", "te-IN").json() == {"result": "help"}


@pytest.mark.parametrize("broken", ["yes_probability", "chat"])
def test_without_a_check_or_an_answer_nothing_is_signed(api, fake, broken):
    fake.fail_on = {"second_judge", "complete_json"} if broken == "chat" else {broken}
    assert send(api).status_code == 503


def test_empty_and_long_texts_are_refused(api):
    assert send(api, " ").json()["code"] == "silent"
    assert send(api, "a" * 501).json()["code"] == "too_long"


def read_out(api, text="I am happy", language="en-IN"):
    return api.post("/api/signs/voice", json={"text": text, "language": language})


def test_the_words_can_be_heard_while_they_are_signed(api, fake):
    reply = read_out(api)
    assert reply.content == b"mp3:I am happy" and reply.headers["content-type"] == "audio/mpeg"
    assert "no-store" in reply.headers["cache-control"]


def test_nothing_dangerous_is_read_out(api, fake):
    fake.yes = 0.9
    assert read_out(api).json() == {"result": "help"}
    assert "speak" not in fake.called()


def test_the_english_is_checked_before_reading_out_too(api, fake):
    async def only_in_english(state, _):
        return 0.9 if state.startswith("[en-IN]") else 0.0
    fake.yes_probability = only_in_english
    assert read_out(api, "నేను", "te-IN").json() == {"result": "help"}
    assert "speak" not in fake.called()


def test_nothing_is_read_out_without_a_check(api, fake):
    fake.fail_on = {"yes_probability"}
    assert read_out(api).status_code == 503
    assert "speak" not in fake.called()


def test_a_language_without_a_computer_voice_is_refused_before_it_costs_anything(api, fake):
    assert read_out(api, "میں خوش ہوں", "ur-IN").json()["code"] == "language"
    assert not fake.calls


def test_empty_and_long_texts_are_not_read_out(api):
    assert read_out(api, " ").json()["code"] == "silent"
    assert read_out(api, "a" * 501).json()["code"] == "too_long"


# ---------- a published voice

def test_a_voice_is_turned_into_signs_once_for_everyone(api, fake, store):
    story = add(store)
    clip = store.clips(story.id)[0]
    fake.second = answer(("MOTHER", "அந்த"))
    first = api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").json()
    assert first == {"sentences": [{"face": "", "items": [{"sign": "MOTHER", "said": "அந்த"}]}]}
    assert api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").json() == first
    assert fake.called().count("second_judge") == 1


def test_corrected_words_are_signed_again(api, fake, store):
    from naanum.stories import Caption
    clip = store.clips(add(store).id)[0]
    fake.second = answer(("NOT", ""))
    api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN")
    store.set_caption(clip.id, "ta-IN", Caption("வேற வார்த்தை", False, True))
    api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN")
    assert fake.called().count("second_judge") == 2


def test_only_published_voices_are_signed(api, fake, store):
    clip = store.clips(add(store, published=False).id)[0]
    assert api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").status_code == 404 or api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").json()["code"] == "gone"
    assert "second_judge" not in fake.called()


def test_hidden_words_are_never_sent(api, fake, store):
    clip = store.clips(add(store).id)[0]
    fake.second = answer(("NOT", ""))
    api.post(f"/api/clips/{clip.id}/signs?lang=hi-IN")
    assert "▇" not in next(args for name, args in fake.calls if name == "second_judge")[1]


def test_signs_go_when_the_voice_goes(api, fake, store, conn):
    story = add(store)
    fake.second = answer(("NOT", ""))
    api.post(f"/api/clips/{store.clips(story.id)[0].id}/signs?lang=ta-IN")
    store.remove(story.id)
    assert conn.execute("SELECT COUNT(*) FROM signed").fetchone()[0] == 0


def test_words_that_were_corrected_do_not_stay_beside_the_signs(api, fake, store, conn):
    from naanum.stories import Caption
    clip = store.clips(add(store).id)[0]
    fake.second = answer(("NOT", ""))
    for language in ("ta-IN", "hi-IN"):
        api.post(f"/api/clips/{clip.id}/signs?lang={language}")
    kept = lambda: {row["language"] for row in conn.execute("SELECT language FROM signed")}
    assert kept() == {"ta-IN", "hi-IN"}
    store.set_caption(clip.id, "ta-IN", Caption("வேற வார்த்தை", False, True))
    assert kept() == {"hi-IN"}
    api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN")
    store.set_caption(clip.id, "hi-IN", Caption("और शब्द", False, True))  # their own words: the translations came from them
    assert kept() == set()


def test_words_corrected_while_the_signs_are_made_are_neither_kept_nor_shown(api, fake, store, conn):
    from naanum.stories import Caption
    clip = store.clips(add(store).id)[0]
    translate = fake.translate

    async def corrected_meanwhile(*args):
        store.set_caption(clip.id, "ta-IN", Caption("வேற வார்த்தை", False, True))
        return await translate(*args)
    fake.second, fake.translate = answer(("NOT", "")), corrected_meanwhile
    assert api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").json()["code"] == "unavailable"
    assert conn.execute("SELECT COUNT(*) FROM signed").fetchone()[0] == 0


def test_a_voice_with_too_many_words_is_not_signed(api, fake, store):
    from naanum.stories import Caption
    clip = store.clips(add(store).id)[0]
    store.set_caption(clip.id, "ta-IN", Caption("அ" * 1001, False, True))
    assert api.post(f"/api/clips/{clip.id}/signs?lang=ta-IN").json()["code"] == "unavailable"
    assert "second_judge" not in fake.called()


# ---------- the money

class Counting:
    """Remembers how long each answer may get. The first model fails if asked to."""
    def __init__(self, broken=False):
        self.broken, self.most = broken, []

    async def complete_json(self, system, user, name, schema, *, max_tokens, model="sarvam-105b"):
        self.most.append((model, max_tokens))
        if self.broken and model != "sarvam-105b":
            raise SarvamError("odd")
        return answer(("NOT", ""))


def test_every_call_is_paid_for_before_it_is_made_at_the_most_it_can_cost():
    known = signs.book()
    for broken in (False, True):
        client, paid = Counting(broken), []
        asyncio.run(signs.to_signs(client, "a" * 500, "a" * 500, known, paid.append))
        assert len(paid) == len(client.most) == 1 + broken
        prices = {"sarvam-105b": (0.001, 0.0025)}  # paise a token, in and out
        for paise, (model, most) in zip(paid, client.most):
            into, out = prices.get(model, (0.00135, 0.0045))
            assert paise >= 3100 * into + most * out  # 3,070 was the longest question we measured for a text this long
            assert paise < 25


def test_a_short_text_costs_less_and_a_long_one_has_room_for_its_answer():
    known, paid = signs.book(), []
    client = Counting()
    for length in (20, 527):
        asyncio.run(signs.to_signs(client, "a" * length, "a" * length, known, paid.append))
    assert paid[0] < paid[1] / 2
    assert client.most[1][1] > 2115 * 1.5  # the longest answer we measured for 527 letters


def test_without_money_the_second_model_is_not_asked():
    client = Counting(broken=True)

    def once(paise, paid=[]):
        if paid:
            raise RuntimeError("no money")
        paid.append(paise)
    with pytest.raises(RuntimeError):
        asyncio.run(signs.to_signs(client, "a", "a", signs.book(), once))
    assert len(client.most) == 1


# ---------- the pages and the signs themselves

@pytest.mark.parametrize("path", ["/sign", "/sign/check"])
def test_the_pages_open(api, path):
    assert "Naanum" in api.get(path).text


def test_every_sign_lies_inside_the_file():
    found = json.loads(signs.FILE.read_text("utf-8"))
    size = signs.FILE.with_suffix(".bin").stat().st_size
    for place in [found["rest"], *found["signs"].values(), *found["letters"].values()]:
        assert place["at"] % 2 == 0 and place["frames"] > 0 and place["at"] + place["frames"] * (12 * 2 + 133) <= size


def test_a_never_that_only_makes_a_feeling_bigger_is_not_signed_as_not():
    """Measured with Sarvam on 29 December 2026: "I have never been so happy" came out as I HAPPY NOT. With this rule, 15 of 15 sentences kept their meaning."""
    from naanum import signs
    assert "I have never been so tired" in signs._TASK and "I TIRED A LOT" in signs._TASK
    assert "A LOT" in signs.book().names
