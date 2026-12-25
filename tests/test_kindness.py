import pytest

from naanum.kindness import Verdict, beep_spans, check, choices, classify, masked, without
from naanum.sarvam import SarvamError, Word

WORDS = tuple(Word(text, i * 0.5 + 0.1, i * 0.5 + 0.4) for i, text in enumerate("That stupid principal mocked me".split()))
TEXT = "That stupid principal mocked me"


def judged(fake, kind, score=0.9):
    kinds = ("fine", "swearing", "insult", "hate", "details")
    fake.scores = {k: (1 - score) / 4 for k in kinds} | {kind: score}
    fake.json = {"word_indexes": [1], "kinder": "That principal mocked me"}


async def test_fine_text_never_reaches_the_large_model(fake):
    judged(fake, "fine")
    assert await check(fake, TEXT, WORDS) == Verdict("fine", (), None) and "complete_json" not in fake.called()


async def test_an_insult_is_found_with_a_kinder_wording(fake):
    judged(fake, "insult")
    assert await check(fake, TEXT, WORDS) == Verdict("insult", (1,), "That principal mocked me")


@pytest.mark.parametrize("score,kind", [(0.59, "unsure"), (0.6, "swearing")])
async def test_low_confidence_is_unsure(fake, score, kind):
    judged(fake, "swearing", score)
    assert (await check(fake, TEXT, WORDS)).kind == kind


@pytest.mark.parametrize("indexes", [[9], [-1], [1, 5], [], ["1"], [True], [1.0], None, "1"])
async def test_an_invented_position_is_unsure(fake, indexes):
    judged(fake, "insult")
    fake.json["word_indexes"] = indexes
    assert await check(fake, TEXT, WORDS) == Verdict("unsure", (), None)


async def test_repeated_positions_are_counted_once_and_in_order(fake):
    judged(fake, "insult")
    fake.json["word_indexes"] = [3, 1, 1]
    assert (await check(fake, TEXT, WORDS)).word_indexes == (1, 3)


async def test_hate_is_never_reworded(fake):
    judged(fake, "hate")
    assert await check(fake, TEXT, WORDS) == Verdict("hate", (), None) and "complete_json" not in fake.called()


async def test_private_details_are_never_put_in_other_words(fake):
    judged(fake, "details")
    assert await check(fake, TEXT, WORDS) == Verdict("details", (1,), None)


@pytest.mark.parametrize("kinder", ["", "  ", None, 5, TEXT, "A Stupid, unfair principal mocked me"])
async def test_a_useless_kinder_wording_is_not_offered(fake, kinder):
    judged(fake, "insult")
    fake.json["kinder"] = kinder
    assert await check(fake, TEXT, WORDS) == Verdict("insult", (1,), None)


async def test_a_failure_is_never_treated_as_fine(fake):
    for broken in ("choose", "complete_json"):
        judged(fake, "insult")
        fake.fail_on = {broken}
        with pytest.raises(SarvamError):
            await check(fake, TEXT, WORDS)


def test_padding_is_80ms_and_stays_inside():
    assert beep_spans([Word("a", .05, .5)], [0], .55) == [(0.0, .55)]


def test_touching_beeps_are_joined():
    words = [Word("a", .5, 1.0), Word("b", 1.1, 1.5), Word("c", 3, 3.5)]
    assert beep_spans(words, [0, 1, 2], 5) == [pytest.approx((.42, 1.58)), pytest.approx((2.92, 3.58))]


@pytest.mark.parametrize("start,end", [(None, None), (1, None), (None, 1), (2, 1), (1, 1), (9, 10), (float("nan"), 1)])
def test_a_word_without_a_usable_time_offers_no_beep(start, end):
    assert beep_spans([Word("ok", 0, 1), Word("a", start, end)], [0, 1], 5) is None


def test_flagged_words_are_hidden_or_left_out():
    assert masked(WORDS, (1,)) == "That ▇▇▇ principal mocked me"
    assert without(WORDS, (1,)) == "That principal mocked me"


@pytest.mark.parametrize("verdict,expected", [
    (Verdict("fine", (), None), ("keep",)),
    (Verdict("unsure", (), None), ("keep",)),
    (Verdict("insult", (1,), "kinder"), ("beep", "kinder")),
    (Verdict("swearing", (1,), None), ("beep",)),
    (Verdict("details", (1,), None), ("beep",)),
    (Verdict("hate", (), None), ()),
    (Verdict("insult", (0, 1, 2, 3, 4), "kinder"), ("kinder",)),  # nothing would be left to translate
])
def test_choices_offered(verdict, expected):
    assert choices(verdict, WORDS, 3) == expected


def test_no_choice_but_recording_again_when_the_word_cannot_be_beeped():
    untimed = [Word(w.text, None, None) for w in WORDS]
    assert choices(Verdict("insult", (1,), "kinder"), untimed, 3) == ()


CLOSE = {"fine": 0.45, "insult": 0.45, "swearing": 0.05, "hate": 0.03, "details": 0.02}


async def test_a_close_call_gets_a_second_opinion(fake):
    fake.scores, fake.json = CLOSE, {"who_and_feeling": "a hug", "kind": "fine"}
    assert await classify(fake, "லூசு, வா") == "fine" and fake.called() == ["choose", "complete_json"]


async def test_a_clear_answer_needs_no_second_opinion(fake):
    fake.scores = CLOSE | {"fine": 0.05, "insult": 0.85}
    assert await classify(fake, "x") == "insult" and fake.called() == ["choose"]


@pytest.mark.parametrize("answer", [{}, {"kind": "lovely"}, {"kind": ["fine"]}, {"kind": "unsure"}])
async def test_a_useless_second_opinion_stays_unsure(fake, answer):
    fake.scores, fake.json = CLOSE, answer
    assert await classify(fake, "x") == "unsure"


async def test_no_second_opinion_stays_unsure(fake):
    fake.scores, fake.fail_on = CLOSE, {"complete_json"}
    assert await classify(fake, "x") == "unsure"
