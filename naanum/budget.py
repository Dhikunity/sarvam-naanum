"""Keeps public use of Sarvam within a daily amount, counted by the day in India."""

import sqlite3
from datetime import datetime, timedelta, timezone

from naanum.config import Settings

IST = timezone(timedelta(hours=5, minutes=30))


def speech_paise(seconds: float) -> float:
    return seconds / 60 * 49


def text_paise(chars: int) -> float:
    """The price to translate, or to read aloud, this many characters."""
    return chars * 0.2


class Budget:
    def __init__(self, conn: sqlite3.Connection, settings: Settings):
        self._conn = conn
        self._settings = settings

    def allow(self, browser_id: str, paise: float, now: datetime) -> bool:
        """Records the cost and returns True, or returns False and records nothing."""
        day = now.astimezone(IST).date().isoformat()
        with self._conn:
            self._conn.execute("DELETE FROM spending WHERE day <> ?", (day,))
            total, own = self._conn.execute(
                "SELECT COALESCE(SUM(paise), 0), COALESCE(SUM(paise) FILTER (WHERE browser_id = ?), 0) FROM spending",
                (browser_id,),
            ).fetchone()
            if total + paise > self._settings.daily_limit_paise or own + paise > self._settings.browser_limit_paise:
                return False
            self._conn.execute(
                "INSERT INTO spending VALUES (?, ?, ?)"
                " ON CONFLICT (day, browser_id) DO UPDATE SET paise = paise + excluded.paise",
                (day, browser_id, paise),
            )
        return True
