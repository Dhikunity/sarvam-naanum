from pathlib import Path

from naanum.matching import MOST_FOUND, StoryMatch, match_clip, match_story
from naanum.stories import Clip, Story


def story(id):
    return Story(id, "Kavin", "ta-IN", "exam", f"Title {id}", f"Summary {id}", "published",
                 False, False, False, False, False, None, "token")


def clip(id):
    return Clip(id, 1, id, Path("x.mp3"), "transcript", f"Gist {id}", {})


s1, s2, s3, c1, c2 = story(1), story(2), story(3), clip(1), clip(2)


async def test_best_and_others(fake):
    fake.scores = {"s1": 0.55, "s2": 0.25, "s3": 0.1, "none": 0.1}
    assert await match_story(fake, "x", [s1, s2, s3]) == StoryMatch(1, (2,), 1)


async def test_two_similar_stories_do_not_cancel_out(fake):
    fake.scores = {"s1": 0.40, "s2": 0.38, "none": 0.22}
    assert await match_story(fake, "x", [s1, s2]) == StoryMatch(1, (2,), 1)


async def test_others_are_in_order_of_fit(fake):
    fake.scores = {"s1": 0.2, "s2": 0.3, "s3": 0.4, "none": 0.1}
    assert await match_story(fake, "x", [s1, s2, s3]) == StoryMatch(3, (2, 1), 3)


async def test_it_asks_again_without_those_it_found_because_one_strong_match_hides_the_next(fake):
    rounds = [{"s1": 0.8, "s2": 0.05, "s3": 0.05, "none": 0.1}, {"s2": 0.7, "s3": 0.1, "none": 0.2}]
    fake.scores = lambda text: rounds[fake.called().count("choose") - 1]
    assert await match_story(fake, "x", [s1, s2, s3]) == StoryMatch(1, (2,), 1)
    assert [set(call[1][2]) for call in fake.calls] == [{"s1", "s2", "s3", "none"}, {"s2", "s3", "none"}]


async def test_a_few_good_ones_are_enough(fake):
    many = [story(id) for id in range(1, 10)]
    fake.scores = {f"s{s.id}": 0.1 for s in many} | {"none": 0.01}
    found = await match_story(fake, "x", many)
    assert len(found.others) == MOST_FOUND - 1 and len(fake.calls) == 1


async def test_none_wins_but_offers_closest(fake):
    fake.scores = {"s1": 0.3, "none": 0.7}
    assert await match_story(fake, "x", [s1]) == StoryMatch(None, (), 1)


async def test_a_tie_with_none_is_not_a_match(fake):
    fake.scores = {"s1": 0.5, "none": 0.5}
    assert (await match_story(fake, "x", [s1])).best is None


async def test_no_stories_makes_no_call(fake):
    assert await match_story(fake, "x", []) == StoryMatch(None, (), None) and fake.calls == []


async def test_only_title_and_summary_are_sent(fake):
    fake.scores = {"s1": 0.9, "none": 0.1}
    await match_story(fake, "I failed", [s1])
    state, _, options = fake.calls[0][1]
    assert state == "I failed" and options["s1"] == "Title 1: Summary 1" and set(options) == {"s1", "none"}


async def test_question_finds_the_clip_that_answers_it(fake):
    fake.scores = {"c1": 0.1, "c2": 0.8, "none": 0.1}
    assert await match_clip(fake, "How did you tell him?", [c1, c2]) == 2


async def test_unanswered_question_returns_none(fake):
    fake.scores = {"c1": 0.4, "none": 0.6}
    assert await match_clip(fake, "Was he angry?", [c1]) is None


async def test_no_clips_makes_no_call(fake):
    assert await match_clip(fake, "x", []) is None and fake.calls == []
