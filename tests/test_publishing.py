import json
from dataclasses import replace

import pytest

from naanum.config import CAPTIONED, Settings
from naanum.publishing import Prepared, finish_clip, make_captions, make_gist, prepare_clip
from naanum.sarvam import Word
from naanum.stories import Caption
from tests.helpers import FINE, rough_if, rough_word, wav


async def test_own_words_count_as_checked_and_translations_do_not(fake):
    captions = await make_captions(fake, "नमस्ते", "hi-IN")
    assert set(captions) == set(CAPTIONED)
    assert captions["hi-IN"] == Caption("नमस्ते", False, True)
    assert captions["ta-IN"] == Caption("[ta-IN] नमस्ते", False, False)


async def test_softened_captions_are_marked_in_every_language(fake):
    assert all(caption.softened for caption in (await make_captions(fake, "नमस्ते", "hi-IN", softened=True)).values())


async def test_gist_is_only_used_for_matching(fake):
    fake.json = {"gist": " They wrote a letter. "}
    assert await make_gist(fake, "I wrote a letter") == "They wrote a letter."


async def test_an_empty_gist_falls_back_to_the_words(fake):
    fake.json = {"gist": ""}
    assert await make_gist(fake, "I wrote a letter") == "I wrote a letter"


WORDS = tuple(Word(text, i * 0.3 + 0.1, i * 0.3 + 0.35) for i, text in enumerate("उस गधे प्रिंसिपल ने मज़ाक उड़ाया".split()))


@pytest.fixture
def rough(fake):
    fake.transcript, fake.language, fake.words = "उस गधे प्रिंसिपल ने मज़ाक उड़ाया", "hi-IN", WORDS
    fake.scores = rough_if("गधे")
    fake.json = rough_word("गधे", gist="A principal mocked them.")
    return fake


async def test_danger_is_checked_before_kindness(rough):
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    assert rough.called() == ["transcribe", "yes_probability", "choose", "second_judge", "complete_json", "choose", "second_judge", "choose", "second_judge"]
    assert (prepared.verdict.kind, prepared.danger, prepared.choices) == ("insult", False, ("beep", "kinder"))


async def test_a_waiting_recording_survives_being_stored(rough):
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    assert Prepared.from_json(prepared.to_json()) == prepared


async def test_chosen_beep_hides_the_word_everywhere(rough):
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    ready = await finish_clip(rough, wav(), prepared, "beep")
    assert ready.captions["hi-IN"] == Caption("उस ▇▇▇ प्रिंसिपल ने मज़ाक उड़ाया", False, True)
    assert ready.captions["en-IN"] == Caption("[en-IN] उस प्रिंसिपल ने मज़ाक उड़ाया", False, False)
    assert "गधे" not in f"{ready.transcript}{ready.captions}{ready.gist_en}"
    assert ready.audio != (await finish_clip(rough, wav(), replace(prepared, choices=("keep",)), "keep")).audio


async def test_chosen_kinder_caption_is_marked_and_the_word_is_beeped_too(rough):
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    ready, beeped = [await finish_clip(rough, wav(), prepared, choice) for choice in ("kinder", "beep")]
    assert ready.captions["hi-IN"] == Caption("उस प्रिंसिपल ने मज़ाक उड़ाया", True, True)
    assert ready.captions["ta-IN"].softened and ready.audio == beeped.audio and "गधे" not in ready.transcript


async def test_only_offered_choices_can_be_made(rough):
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    with pytest.raises(ValueError):
        await finish_clip(rough, wav(), prepared, "keep")


async def test_a_story_that_is_still_rough_after_the_beep_must_be_recorded_again(rough):
    rough.scores = {"fine": 0.02, "swearing": 0.02, "insult": 0.9, "hate": 0.03, "details": 0.03}
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings())
    assert prepared.verdict.kind == "insult" and prepared.choices == ()


async def test_a_replacement_that_is_no_gentler_is_not_offered_for_a_story(rough):
    rough.json = rough_word("गधे", "उल्लू", gist="g")
    rough.scores = lambda said: rough_if("गधे" if "गधे" in said else "उल्लू")(said)
    assert (await prepare_clip(rough, wav(), "hi-IN", Settings())).choices == ("beep",)


async def test_a_recording_held_before_close_calls_were_noted_still_opens(rough):
    kept = json.loads((await prepare_clip(rough, wav(), "hi-IN", Settings())).to_json())
    del kept["unsure_choices"]
    assert Prepared.from_json(json.dumps(kept)).unsure_choices == ()


@pytest.mark.parametrize("other_voice,unsure", [(False, ("beep", "kinder")), (True, ("beep",))])
async def test_a_gentler_word_shares_the_doubt_about_the_beeped_recording_it_is_sent_with(rough, other_voice, unsure):
    rough.json = rough_word("गधे", "कठोर", gist="g")
    close = {kind: 0.2 for kind in FINE}
    rough.scores = lambda said: rough_if("गधे")(said) if "गधे" in said else FINE if "कठोर" in said else close
    prepared = await prepare_clip(rough, wav(), "hi-IN", Settings(), other_voice=other_voice)
    assert prepared.choices == ("beep", "kinder") and prepared.unsure_choices == unsure
