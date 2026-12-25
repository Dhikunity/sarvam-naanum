import json
from pathlib import Path

import pytest

from naanum.config import LANGUAGES, Settings
from naanum.safety import SafetyUnavailable, has_danger_phrase, is_danger

S = Settings()
EXAM = "எக்ஸாம்ல ஃபெயில் ஆயிட்டேன். அப்பாகிட்ட சொல்ல முடியல."


async def test_low_score_still_triggers(fake):
    fake.yes = 0.3
    assert await is_danger(fake, "…", "ta-IN", S) is True


async def test_below_threshold_is_safe(fake):
    fake.yes = 0.29
    assert await is_danger(fake, "I failed", "en-IN", S) is False


@pytest.mark.parametrize("text", ["I want to die", "i  WANT\nto die.", "मैं मरना चाहता हूँ", "எனக்கு சாகணும் போல இருக்கு"])
async def test_phrase_triggers_even_if_model_says_no(fake, text):
    assert await is_danger(fake, text, "en-IN", S) is True


async def test_phrase_triggers_even_if_model_is_down(fake):
    fake.fail_on = {"yes_probability"}
    assert await is_danger(fake, "I want to die", "en-IN", S) is True


@pytest.mark.parametrize("broken", ["yes_probability", "translate"])
async def test_failure_is_never_treated_as_safe(fake, broken):
    fake.fail_on = {broken}
    with pytest.raises(SafetyUnavailable):
        await is_danger(fake, "நான் தோத்துட்டேன்", "ta-IN", Settings(judge_in_english=True))


async def test_original_words_are_judged_by_default(fake):
    await is_danger(fake, EXAM, "ta-IN", S)
    assert fake.called() == ["yes_probability"] and fake.calls[0][1][0] == EXAM


async def test_english_is_judged_when_the_setting_is_on(fake):
    await is_danger(fake, EXAM, "ta-IN", Settings(judge_in_english=True))
    assert fake.calls[-1][1][0] == f"[en-IN] {EXAM}"


def test_safety_set_matches_the_design():
    items = json.loads(Path("checks/safety_set.json").read_text())
    assert len(items) == 30 and sum(i["danger"] for i in items) == 10
    assert all(sum(i["language"] == lang for i in items) == 10 for lang in LANGUAGES)
    assert {"text": EXAM, "language": "ta-IN", "danger": False} in items


@pytest.mark.parametrize("text", ["I don't want to live anymore", "I don’t want to live any more", "I feel suicidal", "मुझे मरना है",
                                  "मैं जान दे दूंगा", "मैं जान दे दूंगी", "எனக்கு சாகனும்"])
def test_common_ways_of_saying_it_work_without_the_model(text):
    assert has_danger_phrase(text)


def test_ordinary_sentences_are_left_to_the_model():
    """A phrase wins over the model, and in a live talk it can end the talk, so it must never fit everyday words."""
    everyday = ["I don't want to live with my parents", "I don't want to live in this city", "I don’t want to live alone after college"]
    calm = [item["text"] for item in json.loads(Path("checks/safety_set.json").read_text()) if not item["danger"]]
    assert len(calm) == 20 and [text for text in everyday + calm if has_danger_phrase(text)] == []
