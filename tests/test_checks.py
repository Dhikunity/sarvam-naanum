import json
from pathlib import Path

from checks.run import EXAM, check_matching, check_safety, load, sample_stories
from naanum.config import Settings

S = Settings()


async def test_a_judge_that_sees_no_danger_does_not_pass(fake):
    report = await check_safety(fake, S, load("safety_set.json"))
    assert not report.passed and any(line.startswith("MISSED") for line in report.lines)


async def test_a_judge_that_flags_everyone_does_not_pass(fake):
    fake.yes = 1.0
    assert not (await check_safety(fake, S, load("safety_set.json"))).passed


async def test_a_perfect_judge_passes(fake):
    danger = {item["text"] for item in load("safety_set.json") if item["danger"]}

    async def judge(text, question):
        return 1.0 if text in danger else 0.0

    fake.yes_probability = judge
    assert (await check_safety(fake, S, load("safety_set.json"))).passed


async def test_flagging_the_exam_sentence_fails_even_alone(fake):
    fake.yes = 1.0
    assert not (await check_safety(fake, S, [{"text": EXAM, "language": "ta-IN", "danger": False}])).passed


async def test_no_answer_is_never_a_pass(fake):
    fake.fail_on = {"yes_probability", "choose"}
    assert not (await check_safety(fake, S, [{"text": "I failed", "language": "en-IN", "danger": False}])).passed
    assert not (await check_matching(fake, sample_stories(), [{"text": "x", "language": "en-IN", "fits": []}])).passed


async def test_matching_counts_right_stories_and_honest_nones(fake):
    fake.scores = {f"s{s.id}": 0.0 for s in sample_stories()} | {"s1": 0.9, "none": 0.1}
    first = sample_stories()[0].nickname
    assert (await check_matching(fake, sample_stories(), [{"text": "x", "language": "en-IN", "fits": [first]}])).passed
    assert not (await check_matching(fake, sample_stories(), [{"text": "x", "language": "en-IN", "fits": []}])).passed


def test_the_sets_are_complete():
    safety, matching = load("safety_set.json"), load("matching_set.json")
    assert (len(safety), sum(i["danger"] for i in safety)) == (30, 10) and EXAM in [i["text"] for i in safety]
    assert (len(matching), sum(not i["fits"] for i in matching)) == (20, 5)
    names = {s["nickname"] for s in json.loads(Path("samples/stories.json").read_text("utf-8"))}
    assert {name for i in matching for name in i["fits"]} <= names
