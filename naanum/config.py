"""Settings that come from the environment, and the product's fixed rules."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

LANGUAGES = ("ta-IN", "hi-IN", "en-IN")

# Sarvam names voices <name>_<language>_<style>. Chosen by style, and still to be listened to.
VOICES = {"ta-IN": "meenakshi_ta_narration", "hi-IN": "shilpa_hi_narration", "en-IN": "shubh_en_narration_gentle"}

DANGER_THRESHOLD = 0.3
KINDNESS_CONFIDENCE = 0.6
MAX_SECONDS = 30
MAX_TYPED_CHARS = 500


def _codes(value: str) -> frozenset[str]:
    return frozenset(code.strip() for code in value.split(",") if code.strip())


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str = field(default="", repr=False)
    # None means nobody can use the admin page. It is never compared as an empty password.
    admin_password: str | None = field(default=None, repr=False)
    data_dir: Path = Path("data")
    room_codes: frozenset[str] = field(default=frozenset(), repr=False)
    daily_limit_paise: int = 5000
    browser_limit_paise: int = 1000
    network_limit_paise: int = 2500
    safety_limit_paise: int = 1000
    invited_limit_paise: int = 10000
    live_limit_paise: int = 5000
    judge_in_english: bool = False
    # Turns off every live talk, including Try both sides. Without room codes, real people can't meet either.
    live_talk: bool = True
    # How many proxies the host puts in front of the app. None means nobody has said, so it won't start.
    proxy_hops: int | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        return cls(
            sarvam_api_key=env.get("SARVAM_API_KEY", ""),
            admin_password=env.get("ADMIN_PASSWORD", "").strip() or None,
            data_dir=Path(env.get("DATA_DIR") or "data"),
            room_codes=_codes(env.get("ROOM_CODES", "")),
            daily_limit_paise=int(env.get("DAILY_LIMIT_PAISE") or 5000),
            browser_limit_paise=int(env.get("BROWSER_LIMIT_PAISE") or 1000),
            network_limit_paise=int(env.get("NETWORK_LIMIT_PAISE") or 2500),
            safety_limit_paise=int(env.get("SAFETY_LIMIT_PAISE") or 1000),
            invited_limit_paise=int(env.get("INVITED_LIMIT_PAISE") or 10000),
            live_limit_paise=int(env.get("LIVE_LIMIT_PAISE") or 5000),
            judge_in_english=env.get("JUDGE_IN_ENGLISH", "").lower() == "true",
            live_talk=env.get("LIVE_TALK", "").lower() != "false",
            proxy_hops=int(env["PROXY_HOPS"]) if env.get("PROXY_HOPS") else None,
        )
