from datetime import datetime, timedelta, timezone

import pytest

from naanum.budget import STARTS_PER_NETWORK, Budget, network_of, speech_paise, text_paise
from naanum.config import Settings
from naanum.db import connect

NOON = datetime(2026, 12, 26, 6, 30, tzinfo=timezone.utc)  # 12:00 IST


@pytest.fixture
def budget(tmp_path):
    return Budget(connect(tmp_path), Settings(daily_limit_paise=100, browser_limit_paise=40, network_limit_paise=60, safety_limit_paise=10))


def test_prices_match_sarvams_list():
    assert speech_paise(60) == pytest.approx(49) and text_paise(1000) == pytest.approx(200)


def test_one_browser_stops_at_its_own_limit(budget):
    assert budget.allow("a", "net-a", 40, NOON) and not budget.allow("a", "net-a", 1, NOON)
    assert budget.allow("b", "net-b", 40, NOON)


def test_everyone_stops_at_the_daily_limit(budget):
    assert budget.allow("a", "net-a", 40, NOON) and budget.allow("b", "net-b", 40, NOON)
    assert not budget.allow("c", "net-c", 21, NOON) and budget.allow("c", "net-c", 20, NOON)


def test_refused_requests_are_not_charged(budget):
    assert not budget.allow("a", "net-a", 41, NOON) and budget.allow("a", "net-a", 40, NOON)


def test_limit_resets_at_midnight_in_india_not_utc(budget):
    before = datetime(2026, 12, 26, 18, 29, tzinfo=timezone.utc)  # 23:59 IST
    after = datetime(2026, 12, 26, 18, 30, tzinfo=timezone.utc)  # 00:00 IST
    assert budget.allow("a", "net-a", 40, before) and not budget.allow("a", "net-a", 1, before)
    assert budget.allow("a", "net-a", 40, after)


def test_dropping_the_cookie_does_not_reset_the_limit(budget):
    assert budget.allow("a", "same", 40, NOON) and budget.allow("b", "same", 20, NOON)
    assert not budget.allow("c", "same", 1, NOON) and budget.allow("d", "other", 1, NOON)


def test_safety_checks_have_their_own_allowance(budget):
    assert budget.allow("a", "n1", 40, NOON) and budget.allow("b", "n2", 40, NOON) and budget.allow("c", "n3", 20, NOON)
    assert budget.allow_safety("n1", 1, NOON)  # public money is gone, safety still works


def test_one_network_cannot_use_up_everyones_safety_checks(budget):
    assert budget.allow_safety("n0", 1, NOON) and not budget.allow_safety("n0", 0.1, NOON)
    assert all(budget.allow_safety(f"n{i}", 1, NOON) for i in range(1, 10))
    assert not budget.allow_safety("n10", 0.1, NOON)


def test_addresses_are_not_stored(tmp_path):
    Budget(connect(tmp_path), Settings()).allow("a", "203.0.113.7", 1, NOON)
    assert not any(b"203.0.113.7" in f.read_bytes() for f in tmp_path.rglob("*") if f.is_file())


def test_ipv6_neighbours_are_one_network():
    assert network_of("2001:db8:1:201::1") == network_of("2001:db8:1:2ff:ffff::9") != network_of("2001:db8:1:301::1")
    assert network_of("203.0.113.7") == "203.0.113.7" and network_of(None) == "unknown"


def test_ipv4_written_as_ipv6_is_still_one_visitor():
    assert network_of("::ffff:203.0.113.7") == "203.0.113.7" != network_of("::ffff:203.0.113.8")


def test_live_talks_share_a_daily_limit_and_none_can_take_it_all(tmp_path):
    budget = Budget(connect(tmp_path), Settings(live_limit_paise=100))
    allowed = {talk: sum(budget.allow_live(talk, 10, NOON) for _ in range(20)) for talk in ("one", "two", "three", "four")}
    assert allowed == {"one": 4, "two": 4, "three": 2, "four": 0}


def test_starting_costs_nobody_anything_but_one_network_cannot_go_on_all_day(budget, tmp_path):
    for _ in range(STARTS_PER_NETWORK):
        assert budget.allow_start("home", "story", NOON)
    assert not budget.allow_start("home", "story", NOON)
    assert budget.allow_start("home", "talk", NOON) and budget.allow_start("elsewhere", "story", NOON)
    assert budget.allow("someone", "home", 40, NOON)  # the money for everyone is untouched
    assert budget.allow_start("home", "story", NOON + timedelta(days=1))


def test_every_place_the_filter_runs_pays_for_three_second_opinions():
    from naanum.budget import answer_paise, judge_paise, turn_paise, weigh_paise
    assert turn_paise(100, "ta-IN") >= text_paise(100) + 3 * (judge_paise(100) + weigh_paise(100))
    assert answer_paise(100, "ta-IN", typed=False) >= text_paise(200) + 3 * (judge_paise(100) + weigh_paise(100))
