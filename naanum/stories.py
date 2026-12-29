"""Stories and their clips: storing, approving, publishing and removing."""

import json
import secrets
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from naanum.config import CAPTIONED

Theme = Literal["exam", "job", "money", "confidence", "motivation", "legal", "abroad", "smile", "wins", "food", "other"]
Status = Literal["draft", "review", "published", "declined"]
Feeling = Literal["yes", "little", "no"]
Source = Literal["admin", "invited", "visitor"]  # who made the story

Mark = Literal["naanum", "saved", "reposted"]  # what one tap on a voice can say

INVITE_DAYS = 14


class NotApproved(Exception):
    """The story is missing an approval, consent or its first answer."""


@dataclass(frozen=True)
class Caption:
    text: str
    softened: bool
    checked: bool


@dataclass(frozen=True)
class Clip:
    id: int
    story_id: int
    prompt: int
    audio: Path
    transcript: str
    gist_en: str
    captions: dict[str, Caption]
    computer_voice: bool = False
    unsure: bool = False


@dataclass(frozen=True)
class Waiting:
    """An answer the speaker still has to choose about. Typed answers have no sound."""
    id: int
    story_id: int
    prompt: int
    wav: bytes = field(repr=False)
    prepared: str = field(repr=False)
    question_id: int | None = None  # set when this is a reply to a question


@dataclass(frozen=True)
class Story:
    id: int
    nickname: str
    language: str
    theme: str
    title_en: str
    summary_en: str
    status: Status
    is_sample: bool
    show_help: bool
    flagged: bool
    video_ok: bool
    consent_at: str | None
    token: str = field(repr=False)
    revision: int = 0  # approvals name the revision that was heard, so later changes are never approved unseen
    source: Source = "admin"
    created: str = ""
    described: int | None = None
    other_voice: bool = False  # a computer voice reads their words, everywhere
    own_voice: str | None = None  # the day they agreed to a copy of their voice reading their translations
    answers: str | None = None  # the shared question this is a quick answer to (see voices.py)
    replies_to: int | None = None  # the voice this responds to


_FLAGS = ("is_sample", "show_help", "flagged", "video_ok", "other_voice")


def _story(row: sqlite3.Row | None) -> Story | None:
    if row is None:
        return None
    return Story(**(dict(row) | {name: bool(row[name]) for name in _FLAGS}))


class StoryStore:
    def __init__(self, conn: sqlite3.Connection, data_dir: Path):
        self._conn = conn
        self._audio = data_dir / "audio"
        self._audio.mkdir(parents=True, exist_ok=True)

    def add_story(self, *, nickname: str, language: str, theme: str, title_en: str, summary_en: str,
                  is_sample: bool = False, video_ok: bool = False, consent_at: str | None = None,
                  source: Source = "admin", token: str | None = None, other_voice: bool = False, own_voice: str | None = None,
                  answers: str | None = None, replies_to: int | None = None) -> Story:
        """Uses up the invitation if `token` is one, so the same private link keeps working."""
        token = token or secrets.token_urlsafe(32)
        described = 0 if source == "admin" and not is_sample else None  # the administrator wrote it
        with self._conn:
            added = self._conn.execute(
                "INSERT INTO story (nickname, language, theme, title_en, summary_en, is_sample,"
                " video_ok, consent_at, token, source, created, described, other_voice, own_voice, answers, replies_to) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (nickname, language, theme, title_en, summary_en, is_sample, video_ok,
                 consent_at, token, source, datetime.now(timezone.utc).isoformat(), described, other_voice, own_voice, answers, replies_to),
            )
            self._conn.execute("DELETE FROM invite WHERE token = ?", (token,))
        return self.get(added.lastrowid)

    def was_preloaded(self, nickname: str) -> bool:
        return self._conn.execute("SELECT 1 FROM preloaded WHERE nickname = ?", (nickname,)).fetchone() is not None

    def mark_preloaded(self, nickname: str) -> None:
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO preloaded VALUES (?)", (nickname,))

    def retag(self, story_id: int, theme: str, answers: str | None) -> None:
        """Moves a sample to another topic. Its words and approvals stay as they are."""
        with self._conn:
            self._conn.execute("UPDATE story SET theme = ?, answers = ? WHERE id = ? AND is_sample", (theme, answers, story_id))

    def invite(self) -> str:
        """Makes a private link for someone who will tell their story."""
        token = secrets.token_urlsafe(32)
        with self._conn:
            self._conn.execute("INSERT INTO invite VALUES (?, ?)", (token, datetime.now(timezone.utc).isoformat()))
        return token

    def is_invited(self, token: str) -> bool:
        oldest = (datetime.now(timezone.utc) - timedelta(days=INVITE_DAYS)).isoformat()
        return self._conn.execute("SELECT 1 FROM invite WHERE token = ? AND made > ?", (token, oldest)).fetchone() is not None

    def describe(self, story_id: int, *, theme: str, title_en: str, summary_en: str, revision: int, drafted: bool = False) -> None:
        """Changes how the story is found. Listeners never see this, so approvals still stand.

        `revision` is the version it was written for. If the answers have changed since, nothing is saved.
        """
        with self._conn:
            saved = self._conn.execute("UPDATE story SET theme = ?, title_en = ?, summary_en = ?, described = ?"
                                       " WHERE id = ? AND revision = ?",
                                       (theme, title_en, summary_en, None if drafted else revision, story_id, revision))
        if saved.rowcount != 1:
            raise NotApproved("the answers have changed")

    def add_clip(self, story_id: int, prompt: int, audio: bytes, transcript: str, gist_en: str,
                 captions: dict[str, Caption], *, computer_voice: bool = False, unsure: bool = False, language: str | None = None) -> Clip:
        """Adds an answer, replacing any earlier answer to the same prompt. `language` is what it turned out to be spoken in."""
        story = self.get(story_id)
        if story is None or story.status in ("published", "declined"):
            raise NotApproved("this story can no longer be changed")
        old = [clip for clip in self.clips(story_id) if clip.prompt == prompt]
        name = self.save_sound(audio)
        with self._conn:
            self._conn.execute("DELETE FROM clip WHERE story_id = ? AND prompt = ?", (story_id, prompt))
            self._conn.execute("DELETE FROM waiting WHERE story_id = ? AND prompt = ? AND question_id IS NULL", (story_id, prompt))
            added = self.write_clip(story_id, prompt, name, transcript, gist_en, captions, computer_voice=computer_voice, unsure=unsure)
            # A drafted description may repeat what was just replaced.
            self._conn.execute("UPDATE story SET title_en = '', summary_en = ''"
                               " WHERE id = ? AND source <> 'admin' AND described IS NULL", (story_id,))
            if not old:  # a new answer takes nothing out, so a description that was up to date still is
                self._conn.execute("UPDATE story SET described = described + 1 WHERE id = ? AND described = revision", (story_id,))
            # Whatever was approved before has now changed.
            self._conn.execute("UPDATE story SET status = 'draft', revision = revision + 1, language = ? WHERE id = ?", (language or story.language, story_id))
        for clip in old:
            clip.audio.unlink(missing_ok=True)
        return self.clip(added)

    def save_sound(self, audio: bytes) -> str:
        name = f"{secrets.token_hex(16)}.mp3"
        self.sound(name).write_bytes(audio)
        return name

    def sound(self, name: str) -> Path:
        return self._audio / name

    def write_clip(self, story_id: int, prompt: int, sound: str, transcript: str, gist_en: str,
                   captions: dict[str, Caption], *, computer_voice: bool, unsure: bool) -> int:
        """Only the rows, inside the caller's transaction. It checks no approval, so the caller must."""
        added = self._conn.execute(
            "INSERT INTO clip (story_id, prompt, audio, transcript, gist_en, computer_voice, unsure) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (story_id, prompt, sound, transcript, gist_en, computer_voice, unsure)).lastrowid
        for language, caption in captions.items():
            self._write_caption(added, language, caption)
        return added

    def get(self, story_id: int) -> Story | None:
        return _story(self._conn.execute("SELECT * FROM story WHERE id = ?", (story_id,)).fetchone())

    def by_token(self, token: str) -> Story | None:
        return _story(self._conn.execute("SELECT * FROM story WHERE token = ?", (token,)).fetchone())

    def published(self) -> list[Story]:
        """Every voice people can find. A response is heard only under the voice it answers."""
        return [_story(row) for row in self._conn.execute("SELECT * FROM story WHERE status = 'published' AND replies_to IS NULL ORDER BY id")]

    def responses(self, story_id: int) -> list[Story]:
        """What people said to this voice, the first ones first."""
        return [_story(row) for row in self._conn.execute("SELECT * FROM story WHERE status = 'published' AND replies_to = ? ORDER BY id", (story_id,))]

    def answered_voice(self, story: Story) -> Story | None:
        """The public voice that `story` responds to, if it is still there."""
        found = self.get(story.replies_to) if story.replies_to else None
        return found if found and found.status == "published" else None

    def all(self) -> list[Story]:
        return [_story(row) for row in self._conn.execute("SELECT * FROM story ORDER BY id DESC")]

    def clip(self, clip_id: int) -> Clip | None:
        row = self._conn.execute("SELECT * FROM clip WHERE id = ?", (clip_id,)).fetchone()
        return self._clip(row) if row else None

    def clips(self, story_id: int) -> list[Clip]:
        rows = self._conn.execute("SELECT * FROM clip WHERE story_id = ? ORDER BY prompt, id", (story_id,))
        return [self._clip(row) for row in rows.fetchall()]

    def hold(self, story_id: int, prompt: int, wav: bytes, prepared: str, question_id: int | None = None) -> None:
        """Keeps a recording until the speaker chooses, replacing any earlier one for the same prompt or question."""
        self.drop(story_id, prompt, question_id)
        with self._conn:
            self._conn.execute("INSERT INTO waiting (story_id, prompt, wav, prepared, since, question_id) VALUES (?, ?, ?, ?, ?, ?)",
                               (story_id, prompt, wav, prepared, datetime.now(timezone.utc).isoformat(), question_id))

    def drop(self, story_id: int, prompt: int, question_id: int | None = None) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM waiting WHERE story_id = ? AND prompt = ? AND question_id IS ?", (story_id, prompt, question_id))

    def waiting(self, waiting_id: int) -> Waiting | None:
        row = self._conn.execute("SELECT id, story_id, prompt, wav, prepared, question_id FROM waiting WHERE id = ?", (waiting_id,)).fetchone()
        return Waiting(**dict(row)) if row else None

    def all_waiting(self, story_id: int) -> list[Waiting]:
        """Replies to questions are among these. They hold up only their own question, never the story."""
        rows = self._conn.execute(
            "SELECT id, story_id, prompt, wav, prepared, question_id FROM waiting WHERE story_id = ? ORDER BY prompt, id", (story_id,))
        return [Waiting(**dict(row)) for row in rows.fetchall()]

    def clear_unfinished(self, now: datetime) -> None:
        """Forgets day-old recordings nobody chose about, and visitors' stories with nothing in them."""
        yesterday = (now - timedelta(hours=24)).isoformat()
        with self._conn:
            self._conn.execute("DELETE FROM waiting WHERE since < ?", (yesterday,))
            self._conn.execute(
                "DELETE FROM story WHERE source = 'visitor' AND created < ? AND id NOT IN"
                " (SELECT story_id FROM clip UNION SELECT story_id FROM waiting)", (yesterday,))

    def keep_translation(self, clip_id: int, language: str, caption: Caption) -> None:
        """A translation made for a listener. Nothing anyone approved has changed, so the version stays the same."""
        with self._conn:
            if self._conn.execute("SELECT 1 FROM clip WHERE id = ?", (clip_id,)).fetchone():
                self._write_caption(clip_id, language, caption)

    def set_caption(self, clip_id: int, language: str, caption: Caption) -> None:
        with self._conn:
            own = self._conn.execute("SELECT language FROM story WHERE id = (SELECT story_id FROM clip WHERE id = ?)", (clip_id,)).fetchone()
            if own and own["language"] == language:  # translations made for listeners came from the old words, and are made again
                self._conn.execute(f"DELETE FROM caption WHERE clip_id = ? AND language NOT IN ({', '.join('?' * len(CAPTIONED))})",
                                   (clip_id, *CAPTIONED))
                self._conn.execute("DELETE FROM voiced WHERE clip_id = ?", (clip_id,))
                self._conn.execute("DELETE FROM signed WHERE clip_id = ?", (clip_id,))
            self._write_caption(clip_id, language, caption)
            self._conn.execute(
                "UPDATE story SET revision = revision + 1 WHERE id = (SELECT story_id FROM clip WHERE id = ?)", (clip_id,))

    def allow_own_voice(self, story_id: int, day: str | None) -> None:
        """Only the storyteller may call for this. Without a day it is a no, and every copy of their voice goes at once."""
        with self._conn:
            self._conn.execute("UPDATE story SET own_voice = ? WHERE id = ?", (day, story_id))
            if day is None:
                self._conn.execute("DELETE FROM voiced WHERE clip_id IN (SELECT id FROM clip WHERE story_id = ?)", (story_id,))

    def voice_in(self, clip_id: int, language: str) -> bytes | None:
        row = self._conn.execute("SELECT audio FROM voiced WHERE clip_id = ? AND language = ?", (clip_id, language)).fetchone()
        return row["audio"] if row else None

    def keep_voice(self, clip_id: int, language: str, said: str, audio: bytes) -> bool:
        """False, and nothing kept, if they have taken back their yes or the words have changed since it was made."""
        with self._conn:
            kept = self._conn.execute(
                "INSERT OR REPLACE INTO voiced SELECT clip.id, caption.language, ? FROM clip JOIN story ON story.id = story_id"
                " JOIN caption ON caption.clip_id = clip.id WHERE clip.id = ? AND caption.language = ? AND caption.text = ?"
                " AND own_voice IS NOT NULL", (audio, clip_id, language, said))
        return kept.rowcount == 1

    def signs_in(self, clip_id: int, language: str, text: str, book: str) -> list[dict] | None:
        row = self._conn.execute("SELECT signs FROM signed WHERE clip_id = ? AND language = ? AND text = ? AND book = ?",
                                 (clip_id, language, text, book)).fetchone()
        return json.loads(row["signs"]) if row else None

    def keep_signs(self, clip_id: int, language: str, text: str, book: str, signs: list[dict]) -> None:
        with self._conn:
            if self._conn.execute("SELECT 1 FROM clip WHERE id = ?", (clip_id,)).fetchone():
                self._conn.execute("INSERT OR REPLACE INTO signed VALUES (?, ?, ?, ?, ?)",
                                   (clip_id, language, text, book, json.dumps(signs, ensure_ascii=False)))

    def flag(self, story_id: int) -> None:
        """A danger check triggered on this story, so it must carry the help link."""
        with self._conn:
            self._conn.execute("UPDATE story SET flagged = 1 WHERE id = ?", (story_id,))

    def teller_approves(self, story_id: int, *, revision: int) -> None:
        if not any(clip.prompt == 1 for clip in self.clips(story_id)):
            raise NotApproved("the first answer is missing")
        self._move(story_id, "draft", "review", revision)

    def publish(self, story_id: int, *, revision: int, show_help: bool = False) -> None:
        story = self.get(story_id)
        if story is None or not (story.is_sample or story.consent_at):
            raise NotApproved("consent is missing")
        self._move(story_id, "review", "published", revision, show_help=show_help)

    def decline(self, story_id: int) -> None:
        story = self.get(story_id)
        self._move(story_id, "review", "declined", story.revision if story else -1)

    def remove(self, story_id: int) -> None:
        for clip in self.clips(story_id):
            clip.audio.unlink(missing_ok=True)
        replies = self._conn.execute("SELECT audio FROM reply JOIN question ON question.id = question_id WHERE story_id = ?", (story_id,))
        for row in replies.fetchall():
            self.sound(row["audio"]).unlink(missing_ok=True)
        with self._conn:
            self._conn.execute("DELETE FROM story WHERE id = ?", (story_id,))

    def record_reach(self, story_id: int, browser_id: str, language: str | None = None) -> None:
        if self.get(story_id) is None:
            return
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO reach (story_id, browser_id, language) VALUES (?, ?, ?)", (story_id, browser_id, language))

    def reach(self, story_id: int) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM reach WHERE story_id = ?", (story_id,)).fetchone()[0]

    def heard_in(self, story_id: int) -> int:
        """How many languages it has been listened to in."""
        return self._conn.execute("SELECT COUNT(DISTINCT language) FROM reach WHERE story_id = ?", (story_id,)).fetchone()[0]

    def mark(self, story_id: int, browser_id: str, kind: Mark) -> None:
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO mark (story_id, browser_id, kind) VALUES (?, ?, ?)", (story_id, browser_id, kind))

    def unmark(self, story_id: int, browser_id: str, kind: Mark) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM mark WHERE story_id = ? AND browser_id = ? AND kind = ?", (story_id, browser_id, kind))

    def marks(self, story_id: int, kind: Mark) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM mark WHERE story_id = ? AND kind = ?", (story_id, kind)).fetchone()[0]

    def marks_by(self, story_id: int, browser_id: str) -> list[Mark]:
        return [row["kind"] for row in self._conn.execute(
            "SELECT kind FROM mark WHERE story_id = ? AND browser_id = ? ORDER BY kind", (story_id, browser_id))]

    def marked(self, browser_id: str, kind: Mark) -> list[Story]:
        """The public voices someone saved or passed on, newest first."""
        return [_story(row) for row in self._conn.execute(
            "SELECT story.* FROM story JOIN mark ON story_id = story.id WHERE browser_id = ? AND kind = ? AND status = 'published'"
            " AND (replies_to IS NULL OR replies_to IN (SELECT id FROM story WHERE status = 'published'))"
            " ORDER BY mark.id DESC LIMIT 100", (browser_id, kind))]

    def timeline_link(self, browser_id: str) -> str:
        with self._conn:
            self._conn.execute("INSERT OR IGNORE INTO timeline VALUES (?, ?)", (secrets.token_urlsafe(9), browser_id))
        return self._conn.execute("SELECT link FROM timeline WHERE browser_id = ?", (browser_id,)).fetchone()["link"]

    def whose_timeline(self, link: str) -> str | None:
        row = self._conn.execute("SELECT browser_id FROM timeline WHERE link = ?", (link,)).fetchone()
        return row["browser_id"] if row else None

    def record_feeling(self, answer: Feeling) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO feeling VALUES (?, 1) ON CONFLICT (answer) DO UPDATE SET total = total + 1", (answer,))

    def feelings(self) -> dict[Feeling, int]:
        return {"yes": 0, "little": 0, "no": 0} | dict(self._conn.execute("SELECT answer, total FROM feeling").fetchall())

    def pass_key(self, *, make: bool = True) -> str | None:
        if make:
            with self._conn:
                self._conn.execute("INSERT OR IGNORE INTO pass_key VALUES (1, ?)", (secrets.token_hex(32),))
        row = self._conn.execute("SELECT value FROM pass_key").fetchone()
        return row["value"] if row else None

    def record_talk(self, room: str, started: str, ended: str, reason: str) -> None:
        with self._conn:
            self._conn.execute("INSERT INTO talk (room, started, ended, reason) VALUES (?, ?, ?, ?)", (room, started, ended, reason))

    def report_talk(self, room: str, who: Literal["seeker", "teller"], reason: str) -> None:
        """Each person has their own place, so one report never hides the other."""
        with self._conn:
            self._conn.execute(f"UPDATE talk SET {'seeker_report' if who == 'seeker' else 'teller_report'} = ? WHERE room = ?", (reason, room))

    def talks(self) -> list[dict]:
        return [dict(row) for row in self._conn.execute("SELECT * FROM talk ORDER BY started DESC LIMIT 100")]

    def _move(self, story_id: int, before: Status, after: Status, revision: int, *, show_help: bool = False) -> None:
        if after in ("review", "published") and any(held.question_id is None for held in self.all_waiting(story_id)):
            raise NotApproved("a recording is still waiting for the speaker's choice")
        with self._conn:
            moved = self._conn.execute(
                "UPDATE story SET status = ?, show_help = (? OR flagged) WHERE id = ? AND status = ? AND revision = ?",
                (after, show_help, story_id, before, revision))
        if moved.rowcount != 1:
            raise NotApproved(f"the story is not ready to be {after}")

    def _write_caption(self, clip_id: int, language: str, caption: Caption) -> None:
        self._conn.execute("DELETE FROM voiced WHERE clip_id = ? AND language = ?", (clip_id, language))
        self._conn.execute("DELETE FROM signed WHERE clip_id = ? AND language = ?", (clip_id, language))  # it holds the old words
        self._conn.execute(
            "INSERT OR REPLACE INTO caption VALUES (?, ?, ?, ?, ?)",
            (clip_id, language, caption.text, caption.softened, caption.checked),
        )

    def _clip(self, row: sqlite3.Row) -> Clip:
        captions = {
            c["language"]: Caption(c["text"], bool(c["softened"]), bool(c["checked"]))
            for c in self._conn.execute("SELECT * FROM caption WHERE clip_id = ? ORDER BY language", (row["id"],))
        }
        return Clip(row["id"], row["story_id"], row["prompt"], self.sound(row["audio"]),
                    row["transcript"], row["gist_en"], captions, bool(row["computer_voice"]), bool(row["unsure"]))
