"""Tells people on their phone that someone answered, said Naanum, or is going through what they once did.

Only phones whose owners asked for it are told. A message never holds anyone's words, name or topic, because a lock
screen isn't private. Sending happens afterwards, so it never delays or fails what somebody else was doing.
"""

import asyncio
import json
import logging
import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from naanum import webpush
from naanum.budget import IST
from naanum.questions import Question
from naanum.stories import StoryStore
from naanum.webpush import Address

TEXTS: dict[str, dict[str, list[str]]] = json.loads(Path(__file__).with_name("notices.json").read_text("utf-8"))
KINDS = tuple(TEXTS["en-IN"])
WORTH_TELLING = (1, 2, 3, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000)  # so a popular voice doesn't fill someone's phone
AWAKE = range(8, 22)  # hours in India when someone may be asked to listen to a stranger
MOST = 200  # phones told about one new voice
AT_ONCE = 8

log = logging.getLogger("naanum")


def words(kind: str, language: str, count: int = 0) -> tuple[str, str]:
    title, body = TEXTS.get(language, TEXTS["en-IN"])[kind]
    return title.replace("{count}", str(count)), body


class Notices:
    def __init__(self, conn: sqlite3.Connection, stories: StoryStore, post: webpush.Post, changed: Callable[[], None] = lambda: None):
        self._conn, self._stories, self.post, self._changed = conn, stories, post, changed
        self.clock = lambda: datetime.now(timezone.utc)
        self._sending: set[asyncio.Task] = set()
        self._free = asyncio.Semaphore(AT_ONCE)

    # ---------- turning it on and off

    def is_on(self, browser_id: str) -> bool:
        return self._conn.execute("SELECT 1 FROM phone WHERE browser_id = ?", (browser_id,)).fetchone() is not None

    def follows(self, browser_id: str, story_id: int) -> bool:
        return self._conn.execute("SELECT 1 FROM follow WHERE browser_id = ? AND story_id = ?", (browser_id, story_id)).fetchone() is not None

    def public_key(self) -> str | None:
        return webpush.public_key(self._key()) if webpush.READY else None

    def turn_on(self, browser_id: str, address: Address, language: str, site: str, story_ids: set[int]) -> None:
        """Adds to the voices that are theirs, so that turning it on for one never forgets another."""
        with self._conn:
            # The same phone, after its browser forgot who it was.
            self._conn.execute("DELETE FROM phone WHERE endpoint = ? AND browser_id <> ?", (address.endpoint, browser_id))
            self._conn.execute(
                "INSERT INTO phone (browser_id, endpoint, p256dh, auth, language, site) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (browser_id) DO UPDATE SET"
                " endpoint = excluded.endpoint, p256dh = excluded.p256dh, auth = excluded.auth, language = excluded.language, site = excluded.site",
                (browser_id, address.endpoint, address.p256dh, address.auth, language, site))
            for story_id in story_ids:
                self._conn.execute("INSERT OR IGNORE INTO follow (browser_id, story_id, told) VALUES (?, ?, ?)",
                                   (browser_id, story_id, self._stories.marks(story_id, "naanum")))

    def turn_off(self, browser_id: str) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM phone WHERE browser_id = ?", (browser_id,))

    # ---------- what happened

    def naanum(self, story_id: int, browser_id: str) -> None:
        """Someone tapped. Taking it back and tapping again tells nobody twice."""
        count = self._stories.marks(story_id, "naanum")
        if count not in WORTH_TELLING:
            return
        phones = self._phones("JOIN follow USING (browser_id) WHERE story_id = ? AND told < ? AND browser_id <> ?", story_id, count, browser_id)
        with self._conn:
            self._conn.execute("UPDATE follow SET told = ? WHERE story_id = ? AND told < ?", (count, story_id, count))
        self._tell(phones, "naanum" if count == 1 else "naanum_many", f"/?voice={story_id}", f"naanum-{story_id}", count)

    def question(self, story_id: int) -> None:
        # Only their private link opens a question. It never goes into a message, so this opens the list of their voices.
        self._tell(self._theirs(story_id), "question", "/?go=timeline", f"question-{story_id}")

    def reply(self, question: Question | None) -> None:
        if question and question.browser_id:
            self._tell(self._phones("WHERE browser_id = ?", question.browser_id), "reply", "/", f"reply-{question.id}")

    def published(self, story_id: int) -> None:
        story = self._stories.get(story_id)
        if story is None or story.status != "published" or story.is_sample:
            return
        first = story.replies_to or story.id  # a response is heard under the voice it answers
        theirs = self._theirs(story_id)
        self._tell(theirs, "out", f"/?voice={first}", f"out-{story_id}")
        if story.replies_to:
            own = {phone["browser_id"] for phone in theirs}
            others = [phone for phone in self._theirs(first) if phone["browser_id"] not in own]
            return self._tell(others, "response", f"/?voice={first}", f"response-{story_id}")
        now = self.clock().astimezone(IST)
        if now.hour not in AWAKE:
            return
        today, alike = now.date().isoformat(), "status = 'published' AND ((theme = :theme AND theme <> 'other') OR answers = :answers)"
        phones = self._conn.execute(
            "SELECT * FROM phone WHERE asked IS NOT :today AND browser_id NOT IN (SELECT browser_id FROM follow WHERE story_id = :id) AND browser_id IN ("
            f" SELECT browser_id FROM follow JOIN story ON story.id = story_id WHERE {alike}"
            f" UNION SELECT browser_id FROM mark JOIN story ON story.id = story_id WHERE kind = 'naanum' AND {alike}"
            ") ORDER BY RANDOM() LIMIT :most",
            {"today": today, "id": story_id, "theme": story.theme, "answers": story.answers, "most": MOST}).fetchall()
        with self._conn:
            self._conn.executemany("UPDATE phone SET asked = ? WHERE browser_id = ?", [(today, phone["browser_id"]) for phone in phones])
        self._tell(phones, "someone", f"/?voice={story_id}", f"someone-{story_id}")

    # ---------- sending

    async def settled(self) -> None:
        """Waits for every message on its way."""
        while self._sending:
            await asyncio.gather(*self._sending)

    async def close(self) -> None:
        try:
            await asyncio.wait_for(self.settled(), 3)
        except TimeoutError:
            pass
        await self.post.close()

    def _tell(self, phones: list[sqlite3.Row], kind: str, url: str, tag: str, count: int = 0) -> None:
        for phone in phones if webpush.READY else ():
            title, body = words(kind, phone["language"], count)
            message = json.dumps({"title": title, "body": body, "url": url, "tag": tag}, ensure_ascii=False).encode()
            sending = asyncio.create_task(self._send(phone, message, self._key()))
            self._sending.add(sending)
            sending.add_done_callback(self._sending.discard)

    async def _send(self, phone: sqlite3.Row, message: bytes, key: str) -> None:
        async with self._free:
            try:
                result = await self.post(Address(phone["endpoint"], phone["p256dh"], phone["auth"]), message, key, phone["site"])
                if result == "gone":  # they turned it off in the browser, or the phone is new
                    with self._conn:
                        self._conn.execute("DELETE FROM phone WHERE endpoint = ?", (phone["endpoint"],))
                    self._changed()
            except Exception as error:  # its text could hold the phone's address
                log.error("A notification failed: %s", type(error).__name__)

    # ---------- inside

    def _key(self) -> str:
        row = self._conn.execute("SELECT value FROM push_key").fetchone()
        if row is None:
            with self._conn:
                self._conn.execute("INSERT INTO push_key VALUES (1, ?)", (webpush.new_key(),))
            row = self._conn.execute("SELECT value FROM push_key").fetchone()
        return row["value"]

    def _theirs(self, story_id: int) -> list[sqlite3.Row]:
        return self._phones("JOIN follow USING (browser_id) WHERE story_id = ?", story_id)

    def _phones(self, which: str, *values) -> list[sqlite3.Row]:
        return self._conn.execute(f"SELECT phone.* FROM phone {which}", values).fetchall()
