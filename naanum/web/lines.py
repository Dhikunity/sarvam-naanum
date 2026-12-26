"""Carries the lobby's messages to a page over ordinary requests.

The page asks for what is new, and the answer waits a few seconds for something to happen. Some hosts, such as Zoho
Catalyst, allow no other kind of connection. Every message has a number, so one that was lost on the way is given again.
"""

import asyncio
import secrets
import time
from collections.abc import Callable

MOST = 50  # messages that may wait for one page. A page that reads never has more than a few.
FORGET_AFTER = 60  # seconds a last message waits for a page that never came back


class Line:
    def __init__(self):
        self.session = None  # set once the lobby has let this page in
        self.closed_at: float | None = None
        self._count = 0
        self._messages: list[tuple[int, dict]] = []
        self._news = asyncio.Event()

    def send(self, message: dict) -> None:
        self._count += 1
        if message["type"] == "state":  # it says everything, so an older one that wasn't read yet is of no use
            self._messages = [one for one in self._messages if one[1]["type"] != "state"]
        if len(self._messages) >= MOST:  # nobody is reading. Should the page come back, this makes it join again.
            self._messages, message = [], {"type": "dropped"}
        self._messages.append((self._count, message))
        self._news.set()

    async def after(self, number: int, hold: float) -> list[dict]:
        """Everything later than this number. The page has all the earlier ones, so they are dropped."""
        self._messages = [one for one in self._messages if one[0] > number]
        if not self._messages and self.session and self.session.open:
            self._news.clear()
            try:
                await asyncio.wait_for(self._news.wait(), hold)
            except TimeoutError:
                pass
        return self.waiting()

    def waiting(self) -> list[dict]:
        return [{"n": number, "message": message} for number, message in self._messages]


class Lines:
    """Each open page's line. Its token is a secret, because it speaks for that page."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._lines: dict[str, Line] = {}

    def open(self) -> tuple[str, Line]:
        token, line = secrets.token_urlsafe(32), Line()
        self._lines[token] = line
        return token, line

    def find(self, token: str) -> Line | None:
        return self._lines.get(token)

    def drop(self, token: str) -> None:
        self._lines.pop(token, None)

    def tidy(self) -> None:
        """What was said must not stay in memory for a page that is gone."""
        now = self._clock()
        for token, line in list(self._lines.items()):
            if line.session and line.session.open:
                continue
            line.closed_at = now if line.closed_at is None else line.closed_at
            if now - line.closed_at > FORGET_AFTER:
                self.drop(token)
