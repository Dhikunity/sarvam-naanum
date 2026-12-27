"""Translates the listener's and live pages into eight more languages with Sarvam 105B. This spends credits (about ₹5).

Run: uv run --env-file .env python -m checks.screens            for every language
     uv run --env-file .env python -m checks.screens te-IN      for one

Texts that are already there are kept, so running it again only fills the gaps. The results go to naanum/static/screens and are marked on the page as automatic. Nobody who speaks these languages has
checked them. Safety, consent, privacy and legal texts are left out on purpose, so those stay in English.
"""

import asyncio
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from naanum.config import Settings
from naanum.sarvam import Sarvam, SarvamError

STATIC = Path(__file__).parent.parent / "naanum" / "static"
NAMES = {"bn-IN": "Bengali", "gu-IN": "Gujarati", "kn-IN": "Kannada", "ml-IN": "Malayalam", "mr-IN": "Marathi",
         "od-IN": "Odia", "pa-IN": "Punjabi", "te-IN": "Telugu"}
SCRIPTS = {"bn-IN": "BENGALI", "gu-IN": "GUJARATI", "kn-IN": "KANNADA", "ml-IN": "MALAYALAM", "mr-IN": "DEVANAGARI",
           "od-IN": "ORIYA", "pa-IN": "GURMUKHI", "te-IN": "TELUGU"}
PAGES = ("beside.js", "flow.js", "feed.js", "index.html", "live.html", "both.html", "app.js", "notices.js", "photo.js", "speakout.js", "live.js", "both.js", "page.js")
IN_ENGLISH = {  # a wrong word here could cost someone their safety, privacy or rights
    "help", "legal_help", "legal_note", "abroad_note", "not_advice", "im_safe", "agree_adult", "meet_checked", "live_not_kept",
    "live_help_note", "live_note", "live_open", "live_closed", "live_on", "live_off", "error_saved_today", "to_start", "report_note", "report_note_after", "send_note", "end_note", "their_voice_note", "timeline_send_note", "feed_note", "respond_note", "side_yes", "side_yes_more", "timeline_saved_note", "notices_note", "agree_again", "letter_privacy", "letter_check", "choose_details", "choose_details_why",
}
ELSEWHERE = {"count", "checking", "removed", "theme_other", "wants_other", "screen_english"}  # only on the storyteller's page, or shown in English
TASK = (
    "Translate the texts of a warm, friendly phone app into {language}. In the app, people speak about their life, hear a real "
    "person's recorded story, and talk with them in turns. The user message lists English texts by number. For each one give its "
    "number, the English, and then the same text in {language}. Write everyday spoken {language} in its own script, as you "
    "would say it kindly to an adult, and keep buttons short. Copy anything in curly brackets, such as {{name}}, and every number "
    "exactly. Write the names Naanum and Raahi the way they sound. Use words for people of any gender."
)


def texts() -> dict[str, dict[str, str]]:
    script = f"const {{STRINGS}} = await import('{(STATIC / 'i18n.js').as_uri()}'); console.log(JSON.stringify(STRINGS))"
    every = json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, check=True, text=True).stdout)
    code = "\n".join((STATIC / page).read_text("utf-8") for page in PAGES)
    mentioned = set(re.findall(r"\b\w+\b", code)) | {key for key in every if re.match(r"(error|question|live|end|report|q|t|side|step)_|\w+_other$", key)} - ELSEWHERE - ELSEWHERE
    return {key: every[key] for key in every if key in mentioned and key not in IN_ENGLISH and not key.startswith("help_")}


def sound(english: str, made: object, language: str) -> bool:
    """Really in that language's script, with nothing lost that the page or the reader needs. It sometimes copies the English back."""
    def fixed(text):
        return sorted(re.findall(r"\{\w+\}|\d+", text))
    if not isinstance(made, str) or fixed(made) != fixed(english) or len(made) > 40 + len(english) * 2.5:
        return False
    letters = [c for c in re.sub(r"\{\w+\}|Naanum|Raahi|Sarvam|AI", "", made) if c.isalpha()]
    return bool(letters) and all(unicodedata.name(c).startswith(SCRIPTS[language]) for c in letters)


def already(language: str, wanted: dict) -> dict[str, str]:
    path = STATIC / "screens" / f"{language}.js"
    kept = re.findall(r"^  (\w+): (\".*\"),$", path.read_text("utf-8"), re.M) if path.exists() else []
    return {key: json.loads(text) for key, text in kept if key in wanted and sound(wanted[key]["en-IN"], json.loads(text), language)}


class Pace:
    """Sarvam answers 60 of these requests a minute. Starting them evenly avoids being turned away."""
    def __init__(self, gap: float):
        self._gap, self._next = gap, 0.0

    async def wait(self) -> None:
        now = asyncio.get_running_loop().time()
        self._next = max(now, self._next + self._gap)
        await asyncio.sleep(self._next - now)


async def translate(client: Sarvam, pace: Pace, language: str, wanted: dict) -> dict[str, str]:
    done = already(language, wanted)

    async def part(keys: list[str]) -> None:
        # With one field for each text it often just copied the English. Writing the English out first stops that.
        name = NAMES[language].lower()
        shape = {"type": "object", "properties": {"texts": {"type": "array", "items": {
            "type": "object", "properties": {"number": {"type": "integer"}, "english": {"type": "string"}, name: {"type": "string"}},
            "required": ["number", "english", name], "additionalProperties": False}}}, "required": ["texts"], "additionalProperties": False}
        given = "\n".join(f"{number}. {wanted[key]['en-IN']}" for number, key in enumerate(keys))
        await pace.wait()
        try:
            made = await client.complete_json(TASK.format(language=NAMES[language]), given, "texts", shape, max_tokens=3000)
        except SarvamError as error:
            return print(language, error, flush=True)
        for item in made.get("texts") or ():
            key = keys[item["number"]] if 0 <= item["number"] < len(keys) else None
            if key and item["english"].strip() == wanted[key]["en-IN"] and sound(wanted[key]["en-IN"], item[name], language):
                done[key] = item[name].strip()

    for size in (10, 4, 1):  # whatever didn't come back whole is asked for again, a few at a time
        left = [key for key in wanted if key not in done]
        await asyncio.gather(*(part(left[i:i + size]) for i in range(0, len(left), size)))
    print(f"{language}: {len(done)} of {len(wanted)}. In English: {', '.join(key for key in wanted if key not in done) or 'none'}")
    return {key: done[key] for key in wanted if key in done}


async def main(languages: list[str]) -> None:
    client, pace, wanted = Sarvam(Settings.from_env().sarvam_api_key, retry_waits=(8, 16)), Pace(1.1), texts()
    client._http.timeout = 60
    print(f"{len(wanted)} texts, {sum(len(text['en-IN']) for text in wanted.values())} letters", flush=True)
    (STATIC / "screens").mkdir(exist_ok=True)

    async def one(language: str) -> None:
        made = await translate(client, pace, language, wanted)
        lines = "".join(f"  {key}: {json.dumps(text, ensure_ascii=False)},\n" for key, text in made.items())
        (STATIC / "screens" / f"{language}.js").write_text(
            f"// {NAMES[language]}, translated by Sarvam 105B with checks/screens.py. Not yet checked by a speaker.\nexport default {{\n{lines}}};\n", "utf-8")
    await asyncio.gather(*(one(language) for language in languages))
    await client.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or list(NAMES)))
