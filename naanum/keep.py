"""Keeps everything in a bucket, for hosts that empty the server's disk.

Zoho Catalyst replaces a server after a few quiet minutes, and its files go with it. So the database and the recordings
are fetched with the first request, and sent back after every change. Nobody is told that something worked before it is kept.

Catalyst signs in to its storage with headers it adds to each request, so nothing can be fetched before the first one.
"""

import asyncio
import logging
import secrets
import sqlite3
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Protocol

from naanum.db import prepare

DATABASE = "naanum.db"
HOLDER = "holder"  # names the one server whose copy is the newest
SOUNDS = "audio/"
AT_ONCE = 8
PATIENCE = 10  # seconds to wait for changes in progress before asking people to try again
FRESH = 15  # seconds. A voice removed through another server stops playing here within this time.
SOON = 2  # seconds. Counts of listeners can wait this long, and are then sent together.

log = logging.getLogger("naanum")


class Bucket(Protocol):
    def names(self) -> set[str]: ...
    def read(self, name: str) -> bytes: ...
    def write(self, name: str, data: bytes) -> None: ...
    def delete(self, names: list[str]) -> None: ...


class NotKept(Exception):
    """The bucket could not be reached, or another server has a newer copy. Nothing in the bucket was changed."""


class Keeper:
    """`bucket` opens the storage with the host's own headers. `after` runs once everything has been fetched."""

    def __init__(self, conn: sqlite3.Connection, data_dir: Path, bucket: Callable[[Mapping[str, str]], Bucket],
                 after: Callable[[], None] = lambda: None, clock: Callable[[], float] = time.monotonic):
        self._conn, self._sounds, self._open, self._after, self._clock = conn, data_dir / "audio", bucket, after, clock
        self._me = secrets.token_hex(16).encode()
        self._turn = asyncio.Lock()
        self._ready = False
        self._copy = 0  # goes up whenever this server's copy is replaced or found to be old
        self._checked = 0.0
        self._writing, self._idle = 0, asyncio.Event()
        self._idle.set()
        self._saved = -1  # how many changes the database had counted when it was last kept
        self._kept: set[str] = set()
        self._signed: dict[str, str] = {}  # only the host's own headers, never a visitor's
        self._later: asyncio.Task | None = None

    @property
    def changed(self) -> bool:
        return self._ready and self._conn.total_changes != self._saved

    async def ready(self, headers: Mapping[str, str], *, writing: bool = False) -> int:
        """Returns once this server has everything, and looks for another server's newer copy: always before a change, now and then otherwise.

        Call done() after each change, then save() with the number returned here.
        """
        signed = {name.lower(): value for name, value in headers.items() if name.lower().startswith("x-zc-")}
        self._signed = signed or self._signed
        if self._ready and not writing and self._clock() - self._checked < FRESH:
            return self._copy
        async with self._turn:
            with _plainly("fetching"):
                bucket = self._open(self._signed)
                if self._ready and not await self._ours(bucket):
                    self._lose()
                if not self._ready:
                    await self._fetch(bucket)
            if writing:
                self._writing += 1
                self._idle.clear()
            return self._copy

    def done(self) -> None:
        self._writing -= 1
        if not self._writing:
            self._idle.set()

    async def save(self, copy: int | None = None) -> None:
        """Raises NotKept if the change was made to a copy that has been replaced since, because then it is gone."""
        async with self._turn:
            if copy is not None and copy != self._copy:
                raise NotKept
            if not self.changed:
                return
            with _plainly("saving"):
                bucket = self._open(self._signed)
                await self._still_ours(bucket)
                counted, database, here = self._conn.total_changes, self._conn.serialize(), self._here()
                new = {name: (self._sounds / name).read_bytes() for name in here - self._kept}
                # Recordings go first and leave last, so the kept database never names one that isn't there.
                await _all(lambda name: bucket.write(SOUNDS + name, new[name]), new)
                await self._still_ours(bucket)
                await asyncio.to_thread(bucket.write, DATABASE, database)
                # The storage can't write only if nothing changed, so a server that took over meanwhile is noticed here.
                await self._still_ours(bucket)
                if gone := self._kept - here:
                    await asyncio.to_thread(bucket.delete, [SOUNDS + name for name in sorted(gone)])
                self._saved, self._kept = counted, here

    def save_soon(self) -> None:
        """For changes nobody is waiting for, such as one more listener."""
        if self._later is None or self._later.done():
            self._later = asyncio.create_task(self._save_quietly())

    async def close(self) -> None:
        if self._later:
            self._later.cancel()
        try:
            await asyncio.wait_for(self.save(), 5)
        except (NotKept, TimeoutError):
            pass  # already logged

    async def _save_quietly(self) -> None:
        await asyncio.sleep(SOON)
        try:
            await self.save()
        except NotKept:
            pass  # already logged, and tried again after the next change

    async def _ours(self, bucket: Bucket) -> bool:
        ours = await asyncio.to_thread(bucket.read, HOLDER) == self._me
        self._checked = self._clock()
        return ours

    async def _still_ours(self, bucket: Bucket) -> None:
        if not await self._ours(bucket):
            self._lose()  # so the next request fetches the newer copy
            raise NotKept

    def _lose(self) -> None:
        self._ready = False
        self._copy += 1

    async def _fetch(self, bucket: Bucket) -> None:
        # Nothing is replaced in the middle of a change, and no new change can start while this has its turn.
        # A server that is stuck gives up here, before it takes the bucket from one that works.
        await asyncio.wait_for(self._idle.wait(), PATIENCE)
        # Said before looking, so that the server before us can no longer save over what we are about to read.
        await asyncio.to_thread(bucket.write, HOLDER, self._me)
        names = await asyncio.to_thread(bucket.names)
        kept = {name.removeprefix(SOUNDS) for name in names if name.startswith(SOUNDS)}
        if DATABASE in names:
            database = await asyncio.to_thread(bucket.read, DATABASE)
            found = {}
            await _all(lambda name: found.__setitem__(name, bucket.read(SOUNDS + name)), kept - self._here())
            _replace(self._conn, database)
            for name, sound in found.items():
                (self._sounds / name).write_bytes(sound)
            self._saved = self._conn.total_changes
        # A save that was cut short can leave a recording that no story has any more, perhaps one somebody removed.
        for name in self._here() - self._named():
            (self._sounds / name).unlink()
        self._kept = kept
        if kept - self._here():
            self._saved = -1  # so the next save deletes them from the bucket as well
        self._copy += 1
        self._ready, self._checked = True, self._clock()
        self._after()

    def _named(self) -> set[str]:
        return {row[0] for row in self._conn.execute("SELECT audio FROM clip UNION SELECT audio FROM reply")}

    def _here(self) -> set[str]:
        return {path.name for path in self._sounds.iterdir()}


def _replace(conn: sqlite3.Connection, database: bytes) -> None:
    kept = sqlite3.connect(":memory:")
    try:
        kept.deserialize(database)
        kept.backup(conn)
    finally:
        kept.close()
    prepare(conn)


async def _all(work: Callable[[str], None], names) -> None:
    free = asyncio.Semaphore(AT_ONCE)

    async def one(name: str) -> None:
        async with free:
            await asyncio.to_thread(work, name)

    await asyncio.gather(*(one(name) for name in names))


class _plainly:
    """Turns whatever went wrong with the storage into NotKept. Its messages can hold keys, so only their kind is logged."""

    def __init__(self, doing: str):
        self._doing = doing

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if error is None or not isinstance(error, Exception):
            return False
        log.error("%s everything did not work: %s", self._doing.capitalize(), kind.__name__)
        raise NotKept from None
