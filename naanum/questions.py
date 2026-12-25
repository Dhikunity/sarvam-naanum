"""Questions left for a storyteller, and their replies.

A question is stored only after it passed the danger check and the Kind Filter. A reply stays in its own table
until the storyteller and then the administrator approve it. Only then does it become a clip of the story, so
nothing a listener can reach ever sees an unapproved reply, and replying never takes the story down.
"""

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from naanum.stories import Caption, NotApproved, Story, StoryStore

KEEP_DAYS = 30  # after the last change
PER_BROWSER = 3  # unanswered questions one person can have with one storyteller
PER_STORY = 20
PER_NETWORK = 6  # sent to one storyteller in a day, because a browser can drop its cookie and look new
FIRST_PROMPT = 7  # the storyteller's own six answers come before any reply


class TooMany(Exception):
    """This inbox can't take another question from this person right now."""


@dataclass(frozen=True)
class Reply:
    audio: Path
    transcript: str
    gist_en: str
    captions: dict[str, Caption]
    computer_voice: bool
    unsure: bool
    flagged: bool  # the danger check was triggered by it


@dataclass(frozen=True)
class Question:
    id: int
    story_id: int
    browser_id: str | None = field(repr=False)
    text: str
    language: str
    heard: str  # in the storyteller's language
    text_en: str
    status: Literal["waiting", "review", "published"]
    returned: bool
    revision: int
    clip_id: int | None
    reply: Reply | None


class QuestionStore:
    def __init__(self, conn: sqlite3.Connection, stories: StoryStore):
        self._conn = conn
        self._stories = stories

    @staticmethod
    def can_ask(story: Story) -> bool:
        """Only people with a private link have an inbox. Samples are invented, so there is nobody to ask."""
        return story.status == "published" and not story.is_sample and story.source != "admin"

    # ---------- the person asking

    def check_room(self, story_id: int, browser_id: str, text: str) -> int | None:
        """The question's id if they have already sent this one. Raises TooMany when there is no room."""
        waiting = self.waiting(story_id)
        own = [question for question in waiting if question.browser_id == browser_id]
        for question in own:
            if question.text == text:
                return question.id
        if len(own) >= PER_BROWSER or len(waiting) >= PER_STORY:
            raise TooMany
        return None

    def ask(self, story_id: int, browser_id: str, text: str, language: str, *, heard: str, text_en: str) -> int:
        """Only for questions that have passed both checks."""
        if (sent := self.check_room(story_id, browser_id, text)) is not None:
            return sent
        with self._conn:
            return self._conn.execute(
                "INSERT INTO question (story_id, browser_id, text, language, heard, text_en, changed) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (story_id, browser_id, text, language, heard, text_en, _now())).lastrowid

    def replies(self, browser_id: str) -> list[Question]:
        """Published replies this browser asked for and hasn't opened yet."""
        return self._all("status = 'published' AND clip_id IS NOT NULL AND browser_id = ?", browser_id)

    def opened(self, question_id: int) -> None:
        """They have it now, so there is no reason to remember who asked."""
        with self._conn:
            self._conn.execute("UPDATE question SET browser_id = NULL WHERE id = ?", (question_id,))

    # ---------- the storyteller

    def get(self, question_id: int) -> Question | None:
        return next(iter(self._all("id = ?", question_id)), None)

    def waiting(self, story_id: int) -> list[Question]:
        """Everything that isn't published yet, oldest first."""
        return self._all("status <> 'published' AND story_id = ?", story_id)

    def answered(self, story_id: int) -> dict[int, Question]:
        """Published questions by their clip."""
        return {question.clip_id: question for question in self._all("clip_id IS NOT NULL AND story_id = ?", story_id)}

    def answer(self, question_id: int, audio: bytes, transcript: str, gist_en: str, captions: dict[str, Caption], *,
               computer_voice: bool, unsure: bool, flagged: bool) -> None:
        """Saves a reply, replacing any earlier one. Nobody else hears it until both approvals."""
        question = self._open(question_id)
        name = self._stories.save_sound(audio)
        kept = json.dumps({language: asdict(caption) for language, caption in captions.items()}, ensure_ascii=False)
        with self._conn:
            self._conn.execute("INSERT OR REPLACE INTO reply VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                               (question_id, name, transcript, f"{question.text_en} {gist_en}", kept, computer_voice, unsure, flagged))
            self._conn.execute("DELETE FROM waiting WHERE question_id = ?", (question_id,))
            self._change(question_id, "waiting", returned=False)
        if question.reply:
            question.reply.audio.unlink(missing_ok=True)

    def take_back(self, question_id: int) -> None:
        """They are recording it again, so what was shared earlier can no longer be published."""
        self._open(question_id)
        with self._conn:
            self._change(question_id, "waiting", returned=False)

    def approve(self, question_id: int, *, revision: int) -> None:
        question = self._at(question_id, "waiting", revision)
        if any(held.question_id == question_id for held in self._stories.all_waiting(question.story_id)):
            raise NotApproved("a recording is still waiting for the speaker's choice")
        with self._conn:
            self._conn.execute("UPDATE question SET status = 'review', changed = ? WHERE id = ?", (_now(), question_id))

    def leave(self, question_id: int) -> None:
        """Forgets a question and any reply that isn't published."""
        question = self._open(question_id)
        with self._conn:
            self._conn.execute("DELETE FROM question WHERE id = ?", (question_id,))
        if question.reply:
            question.reply.audio.unlink(missing_ok=True)

    # ---------- the administrator

    def to_check(self) -> list[Question]:
        return self._all("status = 'review'")

    def publish(self, question_id: int, *, revision: int) -> int:
        """Makes the reply the story's next clip."""
        question = self._at(question_id, "review", revision)
        reply = question.reply
        with self._conn:
            last = self._conn.execute("SELECT MAX(prompt) FROM clip WHERE story_id = ?", (question.story_id,)).fetchone()[0] or 0
            clip_id = self._stories.write_clip(
                question.story_id, max(last + 1, FIRST_PROMPT), reply.audio.name, reply.transcript, reply.gist_en, reply.captions,
                computer_voice=reply.computer_voice, unsure=reply.unsure)
            self._conn.execute("DELETE FROM reply WHERE question_id = ?", (question_id,))
            self._conn.execute("UPDATE question SET status = 'published', clip_id = ?, changed = ? WHERE id = ?", (clip_id, _now(), question_id))
            if reply.flagged:
                self._conn.execute("UPDATE story SET flagged = 1, show_help = 1 WHERE id = ?", (question.story_id,))
        return clip_id

    def send_back(self, question_id: int, *, revision: int) -> None:
        """Removes the reply and lets the storyteller record another."""
        question = self._at(question_id, "review", revision)
        with self._conn:
            self._conn.execute("DELETE FROM reply WHERE question_id = ?", (question_id,))
            self._change(question_id, "waiting", returned=True)
        question.reply.audio.unlink(missing_ok=True)

    # ---------- keeping no more than needed

    def clear_old(self, now: datetime) -> None:
        """Forgets questions nothing has happened to for a while, and who asked the ones that were answered."""
        cutoff = (now - timedelta(days=KEEP_DAYS)).isoformat()
        for question in self._all("status <> 'published' AND changed < ?", cutoff):
            self.leave(question.id)
        with self._conn:
            self._conn.execute("UPDATE question SET browser_id = NULL WHERE changed < ?", (cutoff,))

    # ---------- inside

    def _open(self, question_id: int) -> Question:
        question = self.get(question_id)
        if question is None or question.status == "published":
            raise NotApproved("this question is no longer here")
        return question

    def _at(self, question_id: int, status: str, revision: int) -> Question:
        """The question, if it is still exactly what the person approving it saw."""
        question = self.get(question_id)
        if question is None or question.reply is None or (question.status, question.revision) != (status, revision):
            raise NotApproved("the reply has changed")
        return question

    def _change(self, question_id: int, status: str, *, returned: bool) -> None:
        self._conn.execute("UPDATE question SET status = ?, returned = ?, revision = revision + 1, changed = ? WHERE id = ?",
                           (status, returned, _now(), question_id))

    def _all(self, where: str, *values) -> list[Question]:
        rows = self._conn.execute(f"SELECT * FROM question WHERE {where} ORDER BY id", values).fetchall()
        return [Question(**{name: row[name] for name in row.keys() if name != "changed"} | {
            "returned": bool(row["returned"]), "reply": self._reply(row["id"])}) for row in rows]

    def _reply(self, question_id: int) -> Reply | None:
        row = self._conn.execute("SELECT * FROM reply WHERE question_id = ?", (question_id,)).fetchone()
        if row is None:
            return None
        captions = {language: Caption(**caption) for language, caption in json.loads(row["captions"]).items()}
        return Reply(self._stories.sound(row["audio"]), row["transcript"], row["gist_en"], captions,
                     bool(row["computer_voice"]), bool(row["unsure"]), bool(row["flagged"]))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
