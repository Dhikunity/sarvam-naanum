"""The rules of one live talk: who may speak, how long it lasts and why it ends. No network code."""

from collections import Counter
from typing import Literal

Role = Literal["seeker", "teller"]
Ending = Literal["left", "time", "help", "hate", "report", "lost"]

REMIND_AFTER = 8 * 60
END_AFTER = 10 * 60
COME_BACK_WITHIN = 30
HOLD_FOR = 35  # 30 seconds of speaking, and 5 to send it


class Room:
    def __init__(self, now: float):
        self.started = now
        self.ended: Ending | None = None
        self.turn: Role | None = None
        self.checking = False
        self._turn_since = now
        self._away: dict[Role, float] = {}
        self._reminded = False
        self._dangers = 0
        self._hates: Counter[Role] = Counter()

    def take_turn(self, role: Role, now: float) -> bool:
        if self.ended or self.checking or self.turn not in (None, role):
            return False
        if self.turn is None:
            self.turn, self._turn_since = role, now
        return True

    def start_check(self, role: Role) -> None:
        """The turn has been sent. From here it no longer expires, and it can't be used for a second one."""
        if self.turn == role:
            self.checking = True

    def release_turn(self, role: Role) -> None:
        if self.turn == role:
            self.turn, self.checking = None, False

    def flag_danger(self) -> None:
        self._dangers += 1
        if self._dangers == 2:
            self.end("help")

    def flag_hate(self, role: Role) -> None:
        self._hates[role] += 1
        if self._hates[role] == 2:
            self.end("hate")

    def here(self, role: Role) -> bool:
        return role not in self._away

    def disconnect(self, role: Role, now: float) -> None:
        self._away.setdefault(role, now)
        if self.turn == role and not self.checking:
            self.turn = None

    def reconnect(self, role: Role) -> None:
        self._away.pop(role, None)

    def tick(self, now: float) -> Literal["reminder", "ended"] | None:
        if self.ended:
            return None
        if now - self.started >= END_AFTER:
            self.end("time")
        elif any(now - since >= COME_BACK_WITHIN for since in self._away.values()):
            self.end("lost")
        if self.ended:
            return "ended"
        if self.turn and not self.checking and now - self._turn_since >= HOLD_FOR:
            self.turn = None
        if not self._reminded and now - self.started >= REMIND_AFTER:
            self._reminded = True
            return "reminder"
        return None

    def end(self, reason: Ending) -> None:
        if self.ended is None:
            self.ended, self.turn, self.checking = reason, None, False
