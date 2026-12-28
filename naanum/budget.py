"""Keeps public use of Sarvam within a daily amount, counted by the day in India.

There are three limits on ordinary use: everyone together, one browser, and one network. A browser can
drop its cookie, so the network limit is the one that holds. It is higher than the browser limit because
a college or a mobile company can put many people behind one address.

Safety checks have a separate allowance, so running out of ordinary money never switches them off.
Invited storytellers have one too, because a full story costs more than one visitor may spend in a day,
and so do live talks between people who were given a room code.
"""

import hashlib
import ipaddress
import secrets
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from naanum.config import CAPTIONED, Settings

HELPER_PAISE = 350  # Sarvam's price for each started minute with the helper
STARTS_PER_NETWORK = 30  # stories, and talks on the Try both sides page, that one network may start in a day

IST = timezone(timedelta(hours=5, minutes=30))

_SAFETY, _SECOND_LOOK, _INVITED, _LIVE, _HELPER = _OWN = ("safety", "second look", "invited", "live", "helper")  # browser ids are 22 characters, so these can never be one


def speech_paise(seconds: float) -> float:
    return seconds / 60 * 49


def text_paise(chars: int) -> float:
    """The price to translate, or to read aloud, this many characters."""
    return chars * 0.2


def judge_paise(chars: int) -> float:
    """A generous estimate for one Prism decision: two tokens a character, plus the question."""
    return (chars * 2 + 200) * 400 / 1_000_000


def weigh_paise(chars: int) -> float:
    """At most, for the second judge, GLM: its instructions, two tokens a character, and a short thought and answer."""
    return (600 + chars * 2) * 0.00135 + 400 * 0.0045


def _checks_paise(chars: int, language: str) -> float:
    return (judge_paise(chars) + weigh_paise(chars)) * (3 if language in CAPTIONED else 5)  # the English is checked too


def answer_paise(chars: int, language: str, *, typed: bool) -> float:
    """One storyteller's answer: checks (what would replace a rough word is checked too), a summary, and a computer voice if
    it was typed. It has two translations. Outside our first three languages it has three, one more for the danger check, and two for
    what would replace a rough word."""
    return text_paise(chars) * ((2 if language in CAPTIONED else 6) + typed) + _checks_paise(chars, language) + 10


def turn_paise(chars: int, language: str) -> float:
    """One turn of a live talk: checks, finding rough words, and one translation, or two when the danger check needs its own."""
    return text_paise(chars) * (1 if language in CAPTIONED else 2) + _checks_paise(chars, language) + 5


def letter_paise() -> float:
    """One photographed page: reading it, naming its language, one short explanation from GLM, and translating that sentence."""
    return 50 + 35 + (400 + 4000 * 2) * 0.00135 + 800 * 0.0045 + text_paise(300)


def signs_paise(instructions: int, chars: int, answer: int, *, second_judge: bool) -> float:
    """At most, for putting one text into signs: two letters a token for the instructions, two tokens a letter for the text, and
    the longest answer we allow, in tokens."""
    into, out = (0.00135, 0.0045) if second_judge else (0.001, 0.0025)
    return (instructions / 2 + chars * 2) * into + answer * out


def network_of(address: str | None) -> str:
    """One visitor's connection. One IPv6 customer can own a whole /56, so that counts as one."""
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return "unknown"
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return str(ipaddress.ip_network((ip, 56), strict=False)) if ip.version == 6 else str(ip)


class Budget:
    def __init__(self, conn: sqlite3.Connection, settings: Settings):
        self._conn = conn
        self._settings = settings
        # Addresses are personal, so only salted hashes are kept, in memory, for one day.
        self._salt = secrets.token_bytes(16)
        self._network_day = ""
        self._networks: dict[tuple[str, str], float] = defaultdict(float)
        self._questions: dict[tuple[int, str], int] = defaultdict(int)
        self._starts: dict[tuple[str, str], int] = defaultdict(int)

    def allow(self, browser_id: str, network: str, paise: float, now: datetime) -> bool:
        """Records the cost and returns True, or returns False and records nothing."""
        s = self._settings
        return self._take(browser_id, network, paise, now, own=s.browser_limit_paise,
                          network_limit=s.network_limit_paise, total=s.daily_limit_paise)

    def allow_safety(self, network: str, paise: float, now: datetime) -> bool:
        limit, share = self._settings.safety_limit_paise, 0.1
        if self._settings.judge_in_english:  # each check then pays for a translation, about a hundred times the judging
            limit, share = limit * 5, 0.2
        return self._take(_SAFETY, network, paise, now, own=limit, network_limit=limit * share, total=None)

    def allow_second_look(self, network: str, paise: float, now: datetime) -> bool:
        """Translations for the danger check, once someone's ordinary allowance is gone. They cost far more than the check
        itself, so they have their own purse and can never use up the check's."""
        limit = self._settings.safety_limit_paise
        return self._take(_SECOND_LOOK, network, paise, now, own=limit, network_limit=limit * 0.1, total=None)

    def allow_invited(self, paise: float, now: datetime) -> bool:
        limit = self._settings.invited_limit_paise
        return self._take(_INVITED, "", paise, now, own=limit, network_limit=limit, total=None)

    def allow_live(self, talk: str, paise: float, now: datetime) -> bool:
        """One talk may use at most 40% of the day's allowance, so it can't stop everyone else's."""
        limit = self._settings.live_limit_paise
        return self._take(_LIVE, talk, paise, now, own=limit, network_limit=limit * 0.4, total=None)

    def allow_helper(self, network: str, minutes: int, now: datetime) -> bool:
        """One talk with the helper, paid for as if it runs until Sarvam ends it: our page hangs up earlier, but nobody has to use
        our page. One network may use at most 40% of the day's allowance."""
        limit = self._settings.helper_limit_paise
        return self._take(_HELPER, network, HELPER_PAISE * minutes, now, own=limit, network_limit=limit * 0.4, total=None)

    def allow_start(self, network: str, what: str, now: datetime) -> bool:
        """Starting costs us nothing, so it never uses up anyone's money. This stops one network from doing it all day."""
        self._new_day(now)
        purse = (what, self._hashed(network))
        if self._starts[purse] >= STARTS_PER_NETWORK:
            return False
        self._starts[purse] += 1
        return True

    def questions_today(self, network: str, story_id: int, now: datetime) -> int:
        """How many questions one network has sent this storyteller today."""
        self._new_day(now)
        return self._questions.get((story_id, self._hashed(network)), 0)

    def count_question(self, network: str, story_id: int, now: datetime) -> None:
        self._new_day(now)
        self._questions[story_id, self._hashed(network)] += 1

    def _hashed(self, network: str) -> str:
        return hashlib.sha256(self._salt + network.encode()).hexdigest()

    def _new_day(self, now: datetime) -> str:
        """Today in India. The first call of a day forgets every network from the day before."""
        day = now.astimezone(IST).date().isoformat()
        if day != self._network_day:
            self._network_day = day
            self._networks.clear()
            self._questions.clear()
            self._starts.clear()
        return day

    def _take(self, account: str, network: str, paise: float, now: datetime, *,
              own: float, network_limit: float, total: float | None) -> bool:
        day = self._new_day(now)
        purse = (account if account in _OWN else "public", self._hashed(network))
        with self._conn:
            self._conn.execute("DELETE FROM spending WHERE day <> ?", (day,))
            spent, spent_by_all = self._conn.execute(
                "SELECT COALESCE(SUM(paise) FILTER (WHERE browser_id = ?), 0),"
                " COALESCE(SUM(paise) FILTER (WHERE browser_id NOT IN (?, ?, ?, ?, ?)), 0) FROM spending",
                (account, *_OWN),
            ).fetchone()
            if (spent + paise > own or self._networks[purse] + paise > network_limit
                    or (total is not None and spent_by_all + paise > total)):
                return False
            self._conn.execute(
                "INSERT INTO spending VALUES (?, ?, ?)"
                " ON CONFLICT (day, browser_id) DO UPDATE SET paise = paise + excluded.paise",
                (day, account, paise),
            )
        self._networks[purse] += paise
        return True
