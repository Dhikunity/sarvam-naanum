"""Questions everybody gets, one a day, and the voices that answered them.

A quick voice is a story with one answer, so every check and approval of a story holds for it too.
"""

from dataclasses import dataclass
from datetime import date, datetime

from naanum.budget import IST
from naanum.stories import Story, StoryStore, Theme

SHOWN = 12
MORE = 40


@dataclass(frozen=True)
class Question:
    text_en: str  # used for matching. The pages have their own hand-written wording in each language.
    theme: Theme
    daily: bool = True  # False for a topic that is always open, and so never takes a day


QUESTIONS = {
    "unstuck": Question("What got you unstuck this week?", "motivation"),
    "smile": Question("What made you smile today?", "smile"),
    "small_win": Question("What small win are you happy about?", "wins"),
    "song": Question("Which song is on repeat for you?", "smile"),
    "first_job": Question("What did your first job teach you?", "job"),
    "food": Question("Where is the best food near you?", "food"),
    "laugh": Question("Who always makes you laugh?", "smile"),
    "new_place": Question("What helped you feel at home in a new place?", "abroad"),
    "city": Question("What is your city like, in one line?", "food"),
    "money": Question("What is the best thing you have learned about money?", "money"),
    "hot_take": Question("What is your hot take on food, films or cricket?", "food"),
    "kindness": Question("Who was kind to you when you needed it?", "confidence"),
    "studies": Question("What helped you through a hard time in your studies?", "exam"),
    "proud": Question("What are you quietly proud of?", "wins"),
    "change": Question("What would you like to change around you?", "other"),
    "hackathon": Question("What has the Sarvam Hackathon been like for you?", "other", daily=False),
    "open": Question("What is on your mind?", "other", daily=False),
}
_FIRST_DAY = date(2026, 12, 27)


def todays(now: datetime) -> str:
    """The same question for everyone, all day in India."""
    daily = [name for name, question in QUESTIONS.items() if question.daily]
    return daily[(now.astimezone(IST).date() - _FIRST_DAY).days % len(daily)]


def topics(now: datetime) -> list[str]:
    """The ones that are always open, then today's question, then the rest. The page opens on the first."""
    first = [*(name for name, question in QUESTIONS.items() if not question.daily), todays(now)]
    return first + [name for name in QUESTIONS if name not in first]


def about(store: StoryStore, question: str | None, theme: str, *, but: int | None = None) -> list[Story]:
    """Public voices: first the ones that answered this question, then others on the same theme. Newest first, samples last.

    "Other" isn't a theme anyone would look for, so those voices have nothing in common.
    """
    found = [s for s in store.published() if s.id != but and ((question and s.answers == question) or (s.theme == theme and theme != "other"))]
    return sorted(found, key=lambda s: (s.is_sample, not question or s.answers != question, -s.id))[:SHOWN]


def others(store: StoryStore, shown: list[Story]) -> list[Story]:
    """Everyone else, so that the feed goes on after a topic's own voices."""
    ids = {story.id for story in shown}
    return sorted((s for s in store.published() if s.id not in ids), key=lambda s: (s.is_sample, -s.id))[:MORE]


def row(store: StoryStore, story: Story, lang: str | None = None) -> dict:
    """What a list shows. Words only if they are already in this language, so a list never pays for a translation."""
    caption = next((clip.captions.get(lang) for clip in store.clips(story.id) if clip.prompt == 1), None)
    return {"id": story.id, "nickname": story.nickname, "language": story.language, "is_sample": story.is_sample,
            "heard": store.reach(story.id), "naanum": store.marks(story.id, "naanum"), "reposted": store.marks(story.id, "reposted"),
            "responded": len(store.responses(story.id)), "to": to(store, story), "words": caption.text if caption else None}


def to(store: StoryStore, story: Story) -> dict | None:
    """Whom a response is for. Their name is gone once they have removed their voice."""
    if story.replies_to is None:
        return None
    first = store.answered_voice(story)
    return {"id": story.replies_to, "nickname": first and first.nickname}
