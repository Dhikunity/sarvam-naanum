"""Brings a storyteller and a seeker together, and runs their talks. No network code.

Everything said in a live talk exists only here, in memory, and is dropped when the talk ends. Each person
holds a "seat": a secret that proves which of the two they are.
"""

import asyncio
import hmac
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from naanum.config import LANGUAGES, VOICES, Settings
from naanum.kindness import Choice
from naanum.live import END_AFTER, Role, Room
from naanum.publishing import Prepared
from naanum.sarvam import Sarvam, SarvamError
from naanum.stories import Story, StoryStore
from naanum.turns import Delivered, Stopped, check_turn, deliver_turn

AVAILABLE_FOR = 60 * 60
ANSWER_WITHIN = 60
SILENT_AFTER = 15  # pages say they are there every few seconds
TYPING_FOR = 4
FORGET_AFTER = 5 * 60  # so that someone who was away can still be told why the talk ended
MAX_BOTH = 20  # each talk holds sound in memory
REPORTS = ("unkind", "unsafe", "personal", "other")
SAMPLE_NAME = "Raahi"  # the invented storyteller on the Try both sides page

Send = Callable[[dict], None]


class Refused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Session:
    """One connected page."""

    def __init__(self, lobby: "Lobby", send: Send):
        self._lobby = lobby
        self.send = send
        self.seen = lobby.clock()
        self.on_message: Callable[[str, dict], None] = lambda kind, message: None
        self.on_close: Callable[[], None] = lambda: None
        self.open = True

    def message(self, message: dict, *, there: bool = True) -> None:
        kind = message.get("type")
        if not self.open or not isinstance(kind, str):
            return
        if there:
            self.seen = self._lobby.clock()
        self.on_message(kind, message)

    def close(self) -> None:
        if self.open:
            self.open = False
            self._lobby.sessions.discard(self)
            self.on_close()

    def tell_and_close(self, message: dict) -> None:
        self.send(message)
        self.close()


@dataclass
class _Asking:
    session: Session
    language: str
    since: float


@dataclass
class _Available:
    story_id: int
    session: Session
    since: float
    asking: _Asking | None = None


@dataclass
class _Person:
    language: str
    name: str | None = None
    session: Session | None = None
    typing_until: float = 0
    other_voice: bool = False  # their recordings are written down, then dropped


@dataclass
class _Turn:
    id: int
    role: Role
    said: Delivered
    voice: bytes | None = field(default=None, repr=False)
    making: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)


@dataclass
class Talk:
    room: Room
    people: dict[Role, _Person]
    both: bool  # one visitor playing both people
    id: str = field(default_factory=lambda: secrets.token_hex(4))
    started: str = field(default_factory=lambda: _today())
    turns: list[_Turn] = field(default_factory=list, repr=False)
    returned: dict[Role, tuple[Prepared, bytes]] = field(default_factory=dict, repr=False)
    ended_at: float | None = None
    count: int = 0
    shown: tuple = ()  # what the pages were last told, to notice what time alone has changed


class Lobby:
    def __init__(self, client: Sarvam, stories: StoryStore, settings: Settings, *, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.sessions: set[Session] = set()
        self._client = client
        self._stories = stories
        self._settings = settings
        self._available: dict[int, _Available] = {}
        self._seats: dict[str, tuple[Talk, Role]] = {}

    # ---------- finding each other

    @property
    def is_on(self) -> bool:
        return self._settings.live_talk

    def can_be_available(self, story: Story | None) -> bool:
        return bool(self.is_on and self._settings.room_codes and story and story.status == "published" and not story.is_sample)

    def is_available(self, code: str | None, story_id: int) -> bool:
        there = self._available.get(story_id) if self._knows(code) else None
        return there is not None and there.asking is None and self.can_be_available(self._stories.get(story_id))

    def join(self, hello: dict, send: Send) -> Session:
        """The first message says who this is. Raises Refused."""
        session = Session(self, send)
        kind = hello.get("as")
        if kind == "seat":
            self._sit(session, hello.get("seat"))
        elif kind == "teller":
            self._wait_for_requests(session, hello.get("key"))
        elif kind == "seeker":
            self._ask(session, hello)
        else:
            raise Refused("invalid")
        self.sessions.add(session)
        return session

    def _knows(self, code: str | None) -> bool:
        if not isinstance(code, str) or not self.is_on:
            return False
        return any(hmac.compare_digest(code.encode(), known.encode()) for known in self._settings.room_codes)

    def _wait_for_requests(self, session: Session, key: str | None) -> None:
        story = self._stories.by_token(key) if isinstance(key, str) and key else None
        if not self.can_be_available(story):
            raise Refused("not_available")
        if earlier := self._available.get(story.id):
            earlier.session.tell_and_close({"type": "moved"})
        there = self._available[story.id] = _Available(story.id, session, self.clock())

        def heard(kind: str, message: dict) -> None:
            if kind == "accept" and there.asking:
                self._begin(there)
            elif kind == "decline" and there.asking:
                self._turn_down(there)

        def closed() -> None:
            if self._available.get(story.id) is there:
                del self._available[story.id]
            self._turn_down(there)

        session.on_message, session.on_close = heard, closed
        session.send({"type": "available", "left": AVAILABLE_FOR})

    def _ask(self, session: Session, hello: dict) -> None:
        story_id, language = hello.get("story"), hello.get("language")
        if type(story_id) is not int or not self.is_available(hello.get("code"), story_id):
            raise Refused("not_available")
        if hello.get("adult") is not True or language not in LANGUAGES:
            raise Refused("invalid")
        there = self._available[story_id]
        asking = there.asking = _Asking(session, language, self.clock())

        def closed() -> None:
            if there.asking is asking:
                there.asking = None
                there.session.send({"type": "request_gone"})

        session.on_close = closed
        there.session.send({"type": "request", "language": language, "left": ANSWER_WITHIN})
        session.send({"type": "waiting", "left": ANSWER_WITHIN})

    def _turn_down(self, there: _Available) -> None:
        asking, there.asking = there.asking, None
        if asking:
            asking.session.tell_and_close({"type": "declined"})

    def _begin(self, there: _Available) -> None:
        story = self._stories.get(there.story_id)
        if not self.can_be_available(story):
            return self._turn_down(there)
        asking, there.asking = there.asking, None
        seats = self._open(asking.language, story.language, story.nickname, both=False, other_voice=story.other_voice)
        asking.session.tell_and_close({"type": "seat", "seat": seats["seeker"]})
        there.session.tell_and_close({"type": "seat", "seat": seats["teller"]})

    def open_both(self, seeker_language: str, teller_language: str) -> dict[Role, str]:
        """A talk for one visitor who speaks for both people. The storyteller is always an invented character."""
        if not self.is_on:
            raise Refused("not_available")
        if seeker_language not in LANGUAGES or teller_language not in LANGUAGES:
            raise Refused("invalid")
        if sum(talk.both and not talk.room.ended for talk in self.talks()) >= MAX_BOTH:
            raise Refused("unavailable")
        return self._open(seeker_language, teller_language, SAMPLE_NAME, both=True)

    def _open(self, seeker_language: str, teller_language: str, name: str, *, both: bool, other_voice: bool = False) -> dict[Role, str]:
        now = self.clock()
        talk = Talk(Room(now), {"seeker": _Person(seeker_language), "teller": _Person(teller_language, name, other_voice=other_voice)}, both)
        seats: dict[Role, str] = {}
        for role in talk.people:
            talk.room.disconnect(role, now)  # until their page opens
            seats[role] = secrets.token_urlsafe(32)
            self._seats[seats[role]] = (talk, role)
        return seats

    # ---------- talking

    def talks(self) -> list[Talk]:
        return list({id(talk): talk for talk, _ in self._seats.values()}.values())

    def busy(self) -> bool:
        return bool(self._seats)

    def may_speak(self, seat: str) -> str:
        """The language they usually speak. Raises Refused for anyone who isn't in a talk that is still going."""
        talk, role = self._seat(seat)
        return talk.people[role].language

    def whose_money(self, seat: str) -> str | None:
        """The talk's id when it was opened with a room code, or None when one visitor is trying both sides."""
        talk, _ = self._seat(seat)
        return None if talk.both else talk.id

    async def speak(self, seat: str, *, wav: bytes = b"", typed: str = "", pay: Callable[[], None] = lambda: None,
                    pay_more: Callable[[int], None] = lambda letters: None) -> dict:
        """`pay` is called once the turn is really theirs, `pay_more` if it needs another translation. Both may raise to refuse it."""
        talk, role = self._seat(seat)
        if not talk.room.take_turn(role, self.clock()):
            return {"result": "busy" if talk.room.turn == role else "their_turn"}
        talk.room.start_check(role)
        try:
            pay()
            talk.returned.pop(role, None)
            self._update(talk)
            person = talk.people[role]
            checked = await check_turn(self._client, wav=wav, typed=typed, source=person.language, settings=self._settings,
                                       other_voice=person.other_voice, pay_more=pay_more)
            if person.other_voice:
                wav = b""
            if talk.room.ended:
                return {"result": "ended"}
            if isinstance(checked, Stopped):
                return self._stop(talk, role, checked)
            if checked.verdict.kind != "fine":
                talk.returned[role] = (checked, wav)
                return {"result": "returned"}
            return await self._deliver(talk, role, checked, wav, "keep")
        finally:
            talk.room.release_turn(role)
            self._update(talk)

    async def choose(self, seat: str, choice: Choice) -> dict:
        talk, role = self._seat(seat)
        prepared, wav = talk.returned.get(role, (None, b""))
        if prepared is None or choice not in prepared.choices:
            raise Refused("changed")
        if not talk.room.take_turn(role, self.clock()):
            return {"result": "their_turn"}
        talk.room.start_check(role)
        del talk.returned[role]  # so pressing twice sends it once
        self._update(talk)
        try:
            done = await self._deliver(talk, role, prepared, wav, choice)
            if done["result"] == "unavailable":
                talk.returned[role] = (prepared, wav)
            return done
        finally:
            talk.room.release_turn(role)
            self._update(talk)

    async def _deliver(self, talk: Talk, role: Role, prepared: Prepared, wav: bytes, choice: Choice) -> dict:
        said = await deliver_turn(self._client, prepared, wav, choice, talk.people[_other(role)].language)
        if talk.room.ended:
            return {"result": "ended"}
        if isinstance(said, Stopped):
            return self._stop(talk, role, said)
        talk.count += 1
        talk.people[role].typing_until = 0
        talk.turns.append(_Turn(talk.count, role, said))
        return {"result": "delivered"}

    def _stop(self, talk: Talk, role: Role, stopped: Stopped) -> dict:
        if stopped.reason == "danger":
            talk.room.flag_danger()  # the state tells both pages, even one that is away and comes back
        if stopped.reason == "hate":
            talk.room.flag_hate(role)
        self._close_if_ended(talk)
        return {"result": stopped.reason}

    def audio(self, seat: str, turn_id: int) -> bytes:
        turn = self._turn(seat, turn_id)
        if turn.said.audio is None:
            raise Refused("changed")
        return turn.said.audio

    async def voice(self, seat: str, turn_id: int, *, pay: Callable[[int], None] = lambda letters: None) -> bytes:
        """The translation, read by a computer voice. Made, and paid for, only when the listener asks for it."""
        talk, role = self._seat(seat)
        turn = self._turn(seat, turn_id)
        if turn.role == role:
            raise Refused("changed")
        if talk.people[role].language not in VOICES:
            raise Refused("no_voice")
        async with turn.making:
            if turn.voice is None:
                pay(len(turn.said.caption))
                try:
                    turn.voice = await self._client.speak(turn.said.caption.replace("▇", ""), talk.people[role].language)
                except SarvamError:
                    raise Refused("unavailable") from None
        return turn.voice

    def _turn(self, seat: str, turn_id: int) -> _Turn:
        talk, _ = self._seat(seat)
        found = next((turn for turn in talk.turns if turn.id == turn_id), None)
        if found is None:
            raise Refused("changed")
        return found

    def _seat(self, seat: str, *, even_after: bool = False) -> tuple[Talk, Role]:
        found = self._seats.get(seat) if isinstance(seat, str) else None
        if found is None or (found[0].room.ended and not even_after):
            raise Refused("over")
        return found

    # ---------- being there, and leaving

    def _sit(self, session: Session, seat: str | None) -> None:
        talk, role = self._seat(seat, even_after=True)  # to say why it ended
        person = talk.people[role]
        earlier, person.session = person.session, session
        if earlier:
            earlier.tell_and_close({"type": "moved"})

        def heard(kind: str, message: dict) -> None:
            if not talk.room.ended:
                self._heard(talk, role, kind)

        def closed() -> None:
            if person.session is session:
                person.session = None
                talk.room.disconnect(role, self.clock())
                self._update(talk)

        session.on_message, session.on_close = heard, closed
        talk.room.reconnect(role)
        self._update(talk)

    def _heard(self, talk: Talk, role: Role, kind: str) -> None:
        if kind == "hold":
            talk.room.take_turn(role, self.clock())
        elif kind == "release":
            if not talk.room.checking:
                talk.room.release_turn(role)
        elif kind == "typing":
            talk.people[role].typing_until = self.clock() + TYPING_FOR
        elif kind == "leave":
            talk.room.end("left")
        else:
            return
        self._close_if_ended(talk)
        if self._look(talk) != talk.shown:
            self._update(talk)

    def report(self, seat: str, reason: str) -> None:
        """Ends the talk if it is still going. It also works for a while afterwards, so nobody can avoid a report by leaving."""
        talk, role = self._seat(seat, even_after=True)
        talk.room.end("report")
        self._close_if_ended(talk)
        if not talk.both:
            self._stories.report_talk(talk.id, role, reason if reason in REPORTS else "other")
        self._update(talk)

    def tick(self) -> None:
        """Called about once a second."""
        now = self.clock()
        for session in [s for s in self.sessions if now - s.seen > SILENT_AFTER]:
            session.tell_and_close({"type": "dropped"})
        for there in list(self._available.values()):
            if there.asking and now - there.asking.since >= ANSWER_WITHIN:
                self._turn_down(there)
                there.session.send({"type": "request_gone"})
            if now - there.since >= AVAILABLE_FOR:
                there.session.tell_and_close({"type": "unavailable"})
        for talk in self.talks():
            happened = talk.room.tick(now)
            self._close_if_ended(talk)
            if happened == "reminder":
                self._tell(talk, {"type": "reminder"})
            if self._look(talk) != talk.shown:
                self._update(talk)
            if talk.ended_at is not None and now - talk.ended_at >= FORGET_AFTER:
                self._seats = {seat: found for seat, found in self._seats.items() if found[0] is not talk}

    def _close_if_ended(self, talk: Talk) -> None:
        """Drops everything that was said. Only times and reasons are kept, and only when two people really met."""
        if talk.room.ended is None or talk.ended_at is not None:
            return
        talk.ended_at = self.clock()
        talk.turns.clear()
        talk.returned.clear()
        if not talk.both:
            self._stories.record_talk(talk.id, talk.started, _today(), talk.room.ended)

    # ---------- telling the pages

    def _look(self, talk: Talk) -> tuple:
        """What can change without a turn being delivered."""
        now, room = self.clock(), talk.room
        return (room.turn, room.checking, room.ended, *((room.here(r), now < p.typing_until) for r, p in talk.people.items()))

    def _tell(self, talk: Talk, message: dict) -> None:
        for person in talk.people.values():
            if person.session:
                person.session.send(message)

    def _update(self, talk: Talk) -> None:
        talk.shown = self._look(talk)
        for role, person in talk.people.items():
            if person.session:
                person.session.send(self._state(talk, role))

    def _state(self, talk: Talk, role: Role) -> dict:
        """Everything one page needs, so a phone that was away always sees the truth."""
        now, room = self.clock(), talk.room
        other = talk.people[_other(role)]
        return {
            "type": "state", "role": role, "language": talk.people[role].language,
            "other": {"name": other.name, "language": other.language, "here": room.here(_other(role)),
                      "typing": now < other.typing_until, "sample": talk.both and role == "seeker"},
            "left": max(0, round(END_AFTER - (now - room.started))),
            "turn": None if room.turn is None else "mine" if room.turn == role else "theirs",
            "checking": room.checking,
            "turns": [{
                "id": turn.id, "mine": turn.role == role, "text": turn.said.text, "language": turn.said.language,
                "caption": turn.said.caption, "audio": turn.said.audio is not None, "typed": turn.said.typed,
                "beeped": turn.said.beeped, "softened": turn.said.softened,
            } for turn in talk.turns],
            "returned": _returned_view(talk.returned[role][0]) if role in talk.returned else None,
            "ended": room.ended,
            "help": room.dangers,  # how many times someone may have needed real help
        }


def _returned_view(prepared: Prepared) -> dict:
    """Only its sender ever sees this."""
    verdict = prepared.verdict
    return {
        "kind": verdict.kind, "choices": prepared.choices, "kinder": verdict.kinder, "typed": prepared.typed,
        "language": prepared.language, "text": prepared.transcript,
        "words": [{"text": word.text, "flagged": i in verdict.word_indexes} for i, word in enumerate(prepared.words)],
    }


def _other(role: Role) -> Role:
    return "teller" if role == "seeker" else "seeker"


def _today() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
