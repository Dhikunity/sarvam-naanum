"""Settings that come from the environment, and the product's fixed rules."""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, get_args

# Every language Sarvam's Saaras writes down and Sarvam-Translate translates. Sarvam writes Odia as od-IN.
Language = Literal[
    "en-IN", "ta-IN", "hi-IN", "bn-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "te-IN",
    "as-IN", "brx-IN", "doi-IN", "kok-IN", "ks-IN", "mai-IN", "mni-IN", "ne-IN", "sa-IN", "sat-IN", "sd-IN", "ur-IN",
]
LANGUAGES: tuple[str, ...] = get_args(Language)

# Every new clip is translated into these at once, for the people who check it. The rest are made when a listener needs them.
CAPTIONED = ("ta-IN", "hi-IN", "en-IN")

# The languages Sarvam can also speak. Bulbul and Mayura know the same eleven.
# Sarvam names voices <name>_<language>_<style>. Chosen by style, and still to be listened to.
VOICES = {
    "ta-IN": "meenakshi_ta_narration", "hi-IN": "shilpa_hi_narration", "en-IN": "shubh_en_narration_gentle",
    "bn-IN": "roopa_bn_conversational", "gu-IN": "pooja_gu_conversational", "kn-IN": "chaitra_kn_narration",
    "ml-IN": "anagha_ml_companion", "mr-IN": "neha_mr_narration", "od-IN": "barsha_or_stories",
    "pa-IN": "harpreet_pa_narration", "te-IN": "kavitha_te_narration",
}

# The languages Sarvam can speak in a copy of someone's own voice.
OWN_VOICE = (*VOICES, "as-IN")

DANGER_THRESHOLD = 0.3
KINDNESS_CONFIDENCE = 0.6
MAX_SECONDS = 30
MAX_TYPED_CHARS = 500


def _codes(value: str) -> frozenset[str]:
    return frozenset(code.strip() for code in value.split(",") if code.strip())


@dataclass(frozen=True)
class VoiceAgent:
    """Where the helper is on Sarvam's Voice Agents platform. It is made there, and has a key of its own."""

    key: str = field(repr=False)
    org: str
    workspace: str
    app: str
    minutes: int  # "Max call length" there. Only Sarvam can end a talk for certain, so without it the helper stays off.

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "VoiceAgent | None":
        found = [env.get(f"VOICE_AGENT_{name}", "").strip() for name in ("KEY", "ORG", "WORKSPACE", "APP")]
        minutes = env.get("VOICE_AGENT_MINUTES", "").strip()
        return cls(*found, int(minutes)) if all(found) and re.fullmatch(r"[1-9]|[1-5]\d|60", minutes) else None


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str = field(default="", repr=False)
    # None means nobody can use the admin page. It is never compared as an empty password.
    admin_password: str | None = field(default=None, repr=False)
    data_dir: Path = Path("data")
    # On a host that empties the disk, such as Zoho Catalyst: the bucket everything is kept in.
    bucket: str = ""
    room_codes: frozenset[str] = field(default=frozenset(), repr=False)
    daily_limit_paise: int = 5000
    browser_limit_paise: int = 1000
    network_limit_paise: int = 2500
    safety_limit_paise: int = 1000
    invited_limit_paise: int = 10000
    live_limit_paise: int = 5000
    # The helper costs 350 for each started minute, and one talk is at most two.
    helper_limit_paise: int = 3500
    helper: VoiceAgent | None = None
    judge_in_english: bool = False
    # Turns off every live talk, including Try both sides. Without room codes, real people can't meet either.
    live_talk: bool = True
    # A voice the checks find nothing wrong with goes to everyone's feed as soon as it is posted. A doubt still waits for the administrator.
    publish_at_once: bool = False
    # How many proxies the host puts in front of the app. None means nobody has said, so it won't start.
    proxy_hops: int | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        return cls(
            sarvam_api_key=env.get("SARVAM_API_KEY", ""),
            admin_password=env.get("ADMIN_PASSWORD", "").strip() or None,
            data_dir=Path(env.get("DATA_DIR") or "data"),
            bucket=env.get("BUCKET", "").strip(),
            room_codes=_codes(env.get("ROOM_CODES", "")),
            daily_limit_paise=int(env.get("DAILY_LIMIT_PAISE") or 5000),
            browser_limit_paise=int(env.get("BROWSER_LIMIT_PAISE") or 1000),
            network_limit_paise=int(env.get("NETWORK_LIMIT_PAISE") or 2500),
            safety_limit_paise=int(env.get("SAFETY_LIMIT_PAISE") or 1000),
            invited_limit_paise=int(env.get("INVITED_LIMIT_PAISE") or 10000),
            live_limit_paise=int(env.get("LIVE_LIMIT_PAISE") or 5000),
            helper_limit_paise=int(env.get("HELPER_LIMIT_PAISE") or 3500),
            helper=VoiceAgent.from_env(env),
            judge_in_english=env.get("JUDGE_IN_ENGLISH", "").lower() == "true",
            live_talk=env.get("LIVE_TALK", "").lower() != "false",
            publish_at_once=env.get("PUBLISH_AT_ONCE", "").lower() != "false",
            proxy_hops=int(env["PROXY_HOPS"]) if env.get("PROXY_HOPS") else None,
        )
