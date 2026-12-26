"""Which step someone's words are at, so that a page can show it while they wait.

A page that wants to know sends a random name with its request, and asks with that name how far it is.
Only the names of steps, who does them and how long they take are kept, in memory, for a minute. Never any words.
"""

import re
import time
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from naanum.config import VOICES
from naanum.kindness import KINDS, SECOND_JUDGE

KEEP_SECONDS = 60
MOST = 500  # at the same time
HEADER = "X-Naanum-Steps"
_NAME = re.compile(r"[\w-]{22}", re.ASCII)


@dataclass
class _Step:
    name: str
    began: float
    ended: float | None = None
    running: int = 0  # two judges can be at the same step together
    by: list[str] = field(default_factory=list)


@dataclass
class _Request:
    began: float
    now: Callable[[], float]
    steps: dict[str, _Step] = field(default_factory=dict)

    @contextmanager
    def during(self, name: str, by: str):
        step = self.steps.setdefault(name, _Step(name, self.now()))
        step.running += 1
        if by not in step.by:
            step.by.append(by)
        try:
            yield
        finally:
            step.running -= 1
            step.ended = self.now()


_followed: ContextVar[_Request | None] = ContextVar("followed", default=None)


class Progress:
    """One worker, so memory is enough."""

    def __init__(self, now: Callable[[], float] = time.monotonic):
        self._now, self._requests = now, {}

    def __len__(self) -> int:
        return len(self._requests)

    def begin(self, name: str) -> _Request | None:
        """None when this can't be followed. The request itself goes on as usual."""
        now = self._now()
        self._requests = {kept: request for kept, request in self._requests.items() if now - request.began <= KEEP_SECONDS}
        if not _NAME.fullmatch(name) or name in self._requests:
            return None
        while len(self._requests) >= MOST:
            del self._requests[next(iter(self._requests))]
        self._requests[name] = _Request(now, self._now)
        return self._requests[name]

    @contextmanager
    def follow(self, name: str):
        """Whatever Sarvam is asked inside this block belongs to that request."""
        before = _followed.set(self.begin(name))
        try:
            yield
        finally:
            _followed.reset(before)

    def steps(self, name: str) -> list[dict]:
        request = self._requests.get(name)
        if request is None:
            return []
        return [{"name": step.name, "by": step.by, "done": not step.running,
                 "ms": round(((self._now() if step.running else step.ended) - step.began) * 1000)} for step in request.steps.values()]


class Watched:
    """Sarvam, as the rest of the app knows it, but each thing it is asked is noted as a step."""

    def __init__(self, client):
        self._client = client

    def __getattr__(self, name):
        return getattr(self._client, name)

    async def _note(self, step: str, by: str, asking):
        request = _followed.get()
        if request is None:
            return await asking
        with request.during(step, by):
            return await asking

    async def transcribe(self, *given, **more):
        return await self._note("writing", "Saaras", self._client.transcribe(*given, **more))

    async def dictate(self, *given, **more):
        return await self._note("writing", "Dictate", self._client.dictate(*given, **more))

    async def translate(self, text, source, target):
        asking = self._client.translate(text, source, target)
        if source == target:
            return await asking  # nobody is asked
        return await self._note("translating", "Mayura" if source in VOICES and target in VOICES else "Sarvam-Translate", asking)

    async def speak(self, *given, **more):
        return await self._note("voice", "Bulbul", self._client.speak(*given, **more))

    async def speak_as(self, *given, **more):
        return await self._note("voice", "Voice cloning", self._client.speak_as(*given, **more))

    async def yes_probability(self, *given, **more):
        return await self._note("safety", "Prism", self._client.yes_probability(*given, **more))

    async def choose(self, state, instructions, options):
        return await self._note("kindness" if set(options) == set(KINDS) else "matching", "Prism", self._client.choose(state, instructions, options))

    async def complete_json(self, system, user, name, schema, **more):
        asking = self._client.complete_json(system, user, name, schema, **more)
        if name not in ("judgement", "rough_words"):
            return await asking  # notes for matching, which nobody waits to hear about
        return await self._note("kindness", "GLM" if more.get("model") == SECOND_JUDGE else "105B", asking)
