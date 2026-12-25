from datetime import datetime, timezone

import pytest

from naanum.budget import Budget, speech_paise, text_paise
from naanum.config import Settings
from naanum.db import connect

NOON = datetime(2026, 12, 26, 6, 30, tzinfo=timezone.utc)  # 12:00 IST


@pytest.fixture
def budget(tmp_path):
    return Budget(connect(tmp_path), Settings(daily_limit_paise=100, browser_limit_paise=40))


def test_prices_match_sarvams_list():
    assert speech_paise(60) == pytest.approx(49) and text_paise(1000) == pytest.approx(200)


def test_one_browser_stops_at_its_own_limit(budget):
    assert budget.allow("a", 40, NOON) and not budget.allow("a", 1, NOON)
    assert budget.allow("b", 40, NOON)


def test_everyone_stops_at_the_daily_limit(budget):
    assert budget.allow("a", 40, NOON) and budget.allow("b", 40, NOON)
    assert not budget.allow("c", 21, NOON) and budget.allow("c", 20, NOON)


def test_refused_requests_are_not_charged(budget):
    assert not budget.allow("a", 41, NOON) and budget.allow("a", 40, NOON)


def test_limit_resets_at_midnight_in_india_not_utc(budget):
    before = datetime(2026, 12, 26, 18, 29, tzinfo=timezone.utc)  # 23:59 IST
    after = datetime(2026, 12, 26, 18, 30, tzinfo=timezone.utc)  # 00:00 IST
    assert budget.allow("a", 40, before) and not budget.allow("a", 1, before)
    assert budget.allow("a", 40, after)
