"""Finds the person, or the clip, that fits what was said. Says so honestly when nothing does.

Scores are shared out between all the options, so two similar stories each score lower than one
would alone. That is why a story is compared with "none of these" and never with a fixed number.
"""

from dataclasses import dataclass

from naanum.sarvam import Sarvam
from naanum.stories import Clip, Story


MOST_FOUND = 5
ROUNDS = 2


@dataclass(frozen=True)
class StoryMatch:
    best: int | None
    others: tuple[int, ...]
    closest: int | None  # may be a different experience, and must be labelled as one


async def _rank(client: Sarvam, text: str, question: str, options: dict[str, str], none: str) -> tuple[list[str], list[str]]:
    """Returns every option from best to worst, and those that beat "none"."""
    scores = await client.choose(text, question, options | {"none": none})
    ranked = sorted(options, key=lambda option: -scores[option])
    return ranked, [option for option in ranked if scores[option] > scores["none"]]


async def match_story(client: Sarvam, text_en: str, stories: list[Story]) -> StoryMatch:
    if not stories:
        return StoryMatch(None, (), None)
    left = {f"s{s.id}": f"{s.title_en}: {s.summary_en}" for s in stories}
    found, closest = [], None
    for _ in range(ROUNDS):  # one strong match leaves no share for the next, so ask again without those already found
        ranked, fitting = await _rank(client, text_en, "Which person has lived through the same experience as the speaker?",
                                      left, "None of these is about the same experience")
        closest = closest or ranked[0]
        found += fitting
        left = {option: about for option, about in left.items() if option not in fitting}
        if not fitting or not left or len(found) >= MOST_FOUND:
            break
    ids = [int(option[1:]) for option in found[:MOST_FOUND]]
    return StoryMatch(ids[0] if ids else None, tuple(ids[1:]), int(closest[1:]))


async def match_clip(client: Sarvam, question_en: str, clips: list[Clip]) -> int | None:
    if not clips:
        return None
    options = {f"c{c.id}": c.gist_en for c in clips}
    _, fitting = await _rank(client, question_en, "Which of these answers the question?",
                             options, "None of these answers the question")
    return int(fitting[0][1:]) if fitting else None
