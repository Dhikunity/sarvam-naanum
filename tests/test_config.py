from pathlib import Path

from naanum.config import LANGUAGES, VOICES, Settings


def test_defaults():
    s = Settings.from_env({"SARVAM_API_KEY": "k"})
    assert (s.daily_limit_paise, s.browser_limit_paise, s.judge_in_english) == (5000, 1000, False)
    assert s.data_dir == Path("data") and s.room_codes == frozenset()


def test_codes_are_split_and_blanks_ignored():
    s = Settings.from_env({"ROOM_CODES": "tea, letter,,", "INVITE_CODES": ""})
    assert s.room_codes == {"tea", "letter"} and s.invite_codes == frozenset()


def test_secrets_are_not_shown_when_printed():
    s = Settings.from_env({"SARVAM_API_KEY": "secret-key", "ADMIN_PASSWORD": "secret-pw", "INVITE_CODES": "secret-code"})
    assert "secret" not in repr(s)


def test_every_language_has_a_voice():
    assert set(VOICES) == set(LANGUAGES)


def test_blank_admin_password_means_no_admin_access():
    for env in ({}, {"ADMIN_PASSWORD": ""}, {"ADMIN_PASSWORD": "   "}):
        assert Settings.from_env(env).admin_password is None
    assert Settings.from_env({"ADMIN_PASSWORD": "pw"}).admin_password == "pw"


def test_proxy_hops_must_be_chosen_not_assumed():
    assert Settings.from_env({}).proxy_hops is None and Settings.from_env({"PROXY_HOPS": "0"}).proxy_hops == 0
