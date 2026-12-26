import pytest

from naanum.audio import beep, to_mp3
from naanum.config import Settings
from naanum.kindness import Verdict
from naanum.publishing import Prepared, beeped
from naanum.sarvam import SarvamError, Word
from naanum.turns import Stopped, check_turn, deliver_turn
from tests.helpers import FINE, rough_if, rough_word, wav


@pytest.fixture(autouse=True)
def hindi(fake):
    fake.transcript, fake.language, fake.scores = "उस गधे ने डाँटा", "hi-IN", FINE
    fake.words = tuple(Word(text, i * 0.4, i * 0.4 + 0.3) for i, text in enumerate(fake.transcript.split()))
    fake.json = rough_word("गधे")


def rough(fake, kind="insult"):
    fake.scores = rough_if("गधे", kind)


async def check(fake, sound=wav(), typed=""):
    return await check_turn(fake, wav=b"" if typed else sound, typed=typed, source="hi-IN", settings=Settings())


async def test_a_fine_turn_is_translated_once_and_keeps_its_sound(fake):
    prepared = await check(fake)
    turn = await deliver_turn(fake, prepared, wav(), "keep", "ta-IN")
    assert (turn.text, turn.caption, turn.typed, turn.softened) == ("उस गधे ने डाँटा", "[ta-IN] उस गधे ने डाँटा", False, False)
    assert turn.audio and fake.called() == ["transcribe", "yes_probability", "choose", "second_judge", "translate"]


async def test_danger_stops_before_kindness_and_translation(fake):
    fake.yes = 0.9
    assert await check(fake) == Stopped("danger") and fake.called() == ["transcribe", "yes_probability"]


@pytest.mark.parametrize("broken", ["transcribe", "yes_probability", "choose"])
async def test_any_failed_check_stops_the_turn(fake, broken):
    fake.fail_on = {broken}
    assert await check(fake) == Stopped("unavailable")


async def test_a_failed_translation_delivers_nothing(fake):
    prepared = await check(fake)
    fake.fail_on = {"translate"}
    assert await deliver_turn(fake, prepared, wav(), "keep", "ta-IN") == Stopped("unavailable")


async def test_hate_silence_and_other_languages_stop(fake):
    rough(fake, "hate")
    assert await check(fake) == Stopped("hate")
    fake.scores, fake.transcript = FINE, ""
    assert await check(fake) == Stopped("silent")
    fake.transcript, fake.language = "bonjour", "fr-FR"
    assert await check(fake) == Stopped("language")


async def test_an_insult_waits_for_the_senders_choice(fake):
    rough(fake)
    prepared = await check(fake)
    assert prepared.verdict.kind == "insult" and prepared.choices == ("beep", "kinder") and "translate" not in fake.called()


async def test_a_chosen_beep_is_delivered_beeped_and_without_the_word(fake):
    rough(fake)
    prepared = await check(fake)
    plain = await deliver_turn(fake, await check(fake, typed=""), wav(), "beep", "ta-IN")
    assert (plain.text, plain.caption, plain.beeped) == ("उस ▇▇▇ ने डाँटा", "[ta-IN] उस ने डाँटा", True)
    kinder = await deliver_turn(fake, prepared, wav(), "kinder", "ta-IN")
    assert (kinder.text, kinder.caption, kinder.softened) == ("उस ने डाँटा", "[ta-IN] उस ने डाँटा", True)
    assert kinder.audio == plain.audio  # the word is beeped in both


async def test_a_choice_that_was_not_offered_is_refused(fake):
    rough(fake)
    with pytest.raises(ValueError):
        await deliver_turn(fake, await check(fake), wav(), "keep", "ta-IN")


async def test_a_typed_turn_has_the_same_checks_and_no_recording(fake):
    turn = await deliver_turn(fake, await check(fake, typed="मैं ठीक हूँ"), b"", "keep", "ta-IN")
    assert turn.typed and turn.audio is None and fake.called() == ["yes_probability", "choose", "second_judge", "translate"]
    fake.yes = 0.9
    assert await check(fake, typed="x") == Stopped("danger")


async def test_an_unsure_turn_is_returned_with_no_way_to_send_it_as_it_is(fake):
    fake.scores = FINE | {"fine": 0.5, "insult": 0.4}
    prepared = await check(fake)
    assert prepared.verdict.kind == "unsure" and prepared.choices == ()
    with pytest.raises(ValueError):
        await deliver_turn(fake, prepared, wav(), "keep", "ta-IN")


async def test_a_turn_is_translated_from_the_language_it_was_really_in(fake):
    fake.transcript, fake.language = "நான் நல்லா இருக்கேன்", "ta-IN"
    turn = await deliver_turn(fake, await check(fake), wav(), "keep", "en-IN")
    assert turn.language == "ta-IN" and fake.calls[-1] == ("translate", ("நான் நல்லா இருக்கேன்", "ta-IN", "en-IN"))
    for typed, language in (("நான்", "ta-IN"), ("मैं ठीक हूँ", "hi-IN"), ("theek hoon", "hi-IN")):
        assert (await check(fake, typed=typed)).language == language


async def test_no_recording_or_translation_is_made_for_someone_with_the_same_language(fake):
    turn = await deliver_turn(fake, await check(fake), wav(), "keep", "hi-IN")
    assert turn.caption == turn.text and "speak" not in fake.called()


async def test_the_kinder_wording_is_checked_like_anything_else(fake):
    """It is written by a model that has read what a stranger said, so it could be anything."""
    rough(fake)
    fake.json = rough_word("गधे", "गधेपन")
    assert (await check(fake)).choices == ("beep",)
    fake.json = rough_word("गधे", "I want to end my life")
    assert (await check(fake)).choices == ("beep",)


async def test_a_recording_that_is_still_rough_after_the_beep_is_never_sent(fake):
    fake.scores = lambda said: rough_if("गधे" if "गधे" in said else "उस ने")(said)
    fake.json = rough_word("गधे", "आदमी")
    assert (await check(fake)).choices == ()  # kinder words would come with the same recording
    assert (await check(fake, typed="उस गधे ने डाँटा")).choices == ("kinder",)  # typed words have none


async def test_a_recording_that_is_rough_all_through_can_be_fully_beeped(fake):
    fake.scores, fake.transcript, fake.words = rough_if("गधे"), "गधे", (Word("गधे", 0.1, 0.5),)
    fake.json = rough_word("गधे", "आदमी")
    prepared, sound = await check(fake), wav()
    assert prepared.choices == ("kinder",)
    turn = await deliver_turn(fake, prepared, sound, "kinder", "ta-IN")
    assert turn.audio == to_mp3(beep(sound, [(0.1 - 0.08, 0.5 + 0.08)])) != to_mp3(sound)


@pytest.mark.parametrize("words", [(Word("उस", 0, .1), Word("गधे", None, None), Word("ने", .5, .6), Word("डाँटा", .6, .9)), ()])
async def test_a_recording_with_no_word_times_is_never_sent(fake, words):
    rough(fake)
    fake.words = words
    prepared = await check(fake)
    assert getattr(prepared, "choices", ()) == ()


def test_a_recording_that_cannot_be_beeped_is_not_passed_on_as_it_is():
    words = (Word("गधे", None, None),)
    with pytest.raises(ValueError):
        beeped(wav(), Prepared("गधे", "hi-IN", words, Verdict("insult", (0,), "वह"), False, ("kinder",), typed=False))


async def test_a_failed_second_check_stops_the_turn(fake):
    rough(fake)
    judge, asked = fake.choose, []

    async def fails_second(state, *rest):
        asked.append(state)
        if len(asked) > 1:
            raise SarvamError("down")
        return await judge(state, *rest)

    fake.choose = fails_second
    assert await check(fake) == Stopped("unavailable")
