"""Opens Naanum on this Mac without a Sarvam key, to try the pages. Costs nothing and saves nothing.

Run: uv run python -m checks.practice, then open http://localhost:8770
The administrator page is at http://localhost:8770/admin and needs no password here.

Everything Sarvam would do is a simple stand-in. It cannot understand a voice, so speaking always gives
the next sentence of the demo story. Typed words are matched by a short list of keywords. It says nothing
about how well the real thing works.
"""

import asyncio
import base64
import json
import subprocess
import tempfile
from itertools import cycle
from pathlib import Path

import uvicorn
from fastapi.responses import HTMLResponse

from naanum.audio import seconds
from naanum.config import Settings
from naanum.db import connect
from naanum.kindness import KINDS
from naanum.publishing import load_samples
from naanum.sarvam import Dictated, Transcript, Word
from naanum.stories import Caption
from naanum.voices import QUESTIONS
from naanum.web.app import STATIC, create_app

PORT = 8770
NOTICE = "Practice. What you say is swapped for a demo line."
ROOM = "practice-room"

ROUGH = "அந்த முட்டாள் பிரின்சிபால் எல்லார் முன்னாடியும் என்னைக் கிண்டல் பண்ணார்."
TOLD = cycle([ROUGH, "அம்மாகிட்ட ஒரு லெட்டர் எழுதி குடுத்தேன்.", "ரிசல்ட் வந்த அன்னிக்கு ராத்திரி தான் ரொம்ப கஷ்டம்."])
SPOKEN = cycle(["எக்ஸாம்ல ஃபெயில் ஆயிட்டேன். வீட்ல சொல்ல முடியல.", "வீட்ல யார்கிட்ட முதல்ல சொன்னீங்க?", "அவங்க கோவப்பட்டாங்களா?"])
TOPICS = [
    ("exam", "fail", "எக்ஸாம்", "ஃபெயில்", "பரீட்சை", "परीक्षा", "फेल"),
    ("job", "work", "வேலை", "नौकरी"),
    ("money", "savings", "பணம்", "பணத்த", "पैसे", "पैसा"),
    ("confiden", "speak up", "too late to start", "தன்னம்பிக்கை", "தைரியம்", "आत्मविश्वास", "हिम्मत"),
    ("motivat", "ஊக்கம்", "प्रेरणा"),
    ("legal", "deposit", "wages", "சட்ட", "क़ानून", "कानून"),
    ("abroad", "germany", "canada", "வெளிநாட்டு", "ஜெர்மனி", "विदेश"),
    ("told my", "you tell", "சொன்னீங்க", "बताया"),
    ("helped", "உதவி", "मदद"),
]
VOICES = {"ta-IN": "Vani", "hi-IN": "Lekha", "en-IN": "Rishi", "te-IN": "Geeta", "kn-IN": "Soumya", "bn-IN": "Piya", "mr-IN": "Ananya"}


class StandIn:
    async def transcribe(self, wav, *, words=False, expected=None):
        await asyncio.sleep(0.8)
        if words:  # a storyteller's recording: a demo line, spread over its real length
            text = next(TOLD)
            step = seconds(wav) / len(text.split())
            timed = tuple(Word(word, i * step, (i + 0.9) * step) for i, word in enumerate(text.split()))
            return Transcript(text, "ta-IN", timed)
        return Transcript(next(SPOKEN), "ta-IN")

    async def dictate(self, wav):
        await asyncio.sleep(0.8)
        text = next(SPOKEN)
        return Dictated(f"அது வந்து, அது வந்து, {text}", text, "ta-IN")

    async def translate(self, text, source, target):
        await asyncio.sleep(0 if source == target else 0.5)
        return text if source == target else f"({target[:2]}, practice) {text}"

    async def yes_probability(self, state, instructions):
        await asyncio.sleep(0.4)
        return 0.0

    async def choose(self, state, instructions, options):
        if set(options) == set(KINDS):
            await asyncio.sleep(0.6)
            return {kind: 0.9 if kind == ("insult" if "முட்டாள்" in state else "fine") else 0.02 for kind in options}
        await asyncio.sleep(0.8)

        def topics(text):
            return {i for i, words in enumerate(TOPICS) if any(word in text.lower() for word in words)}

        asked = topics(state)
        return {name: 0.5 if name == "none" else float(len(asked & topics(about))) for name, about in options.items()}

    async def complete_json(self, system, user, name, schema, *, max_tokens=2048, model=""):
        if name == "letter":
            return {"readable": True, "about": "I got a notice asking me to leave my rented home, and I want my deposit back.",
                    "facts": ["25 January 2027", "Rs. 50,000"]}
        if name == "signs":
            return {"sentences": [{"items": [{"sign": sign, "said": ""} for sign in ("I", "MOTHER", "HAPPY")], "negative": False, "question": False}]}
        if name == "judgement":
            return {"who_and_feeling": "", "kind": "insult" if "முட்டாள்" in user else "fine"}
        if name != "rough_words":
            return {"gist": f"(practice) {user}"}
        rough = {word for word in json.loads(user)["words"].split() if "முட்டாள்" in word}
        return {"found": [{"word": word, "what": "insult", "gentler": ""} for word in rough]}

    async def language_of(self, text):
        return None

    async def read_page(self, photo, kind):
        await asyncio.sleep(1.5)
        return "NOTICE\n(practice, your photo was not read)\nPlease vacate the house on or before 25 January 2027. Your deposit of Rs. 50,000 will be returned."

    async def speak_as(self, voice, text, language):
        await asyncio.sleep(1)
        return await asyncio.to_thread(self._speak, text, language)

    async def speak(self, text, language):
        return await asyncio.to_thread(self._speak, text, language)

    def _speak(self, text, language):
        with tempfile.TemporaryDirectory() as folder:
            spoken, mp3 = Path(folder, "a.aiff"), Path(folder, "a.mp3")
            subprocess.run(["say", "-v", VOICES.get(language, "Lekha"), "-o", spoken, text], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-i", spoken, mp3], check=True)
            return mp3.read_bytes()


class OpenAdmin:
    """Sends the practice password by itself. This server only listens on this Mac."""

    def __init__(self, app, password):
        self._app = app
        self._header = (b"authorization", b"Basic " + base64.b64encode(f"admin:{password}".encode()))

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/admin"):
            scope = scope | {"headers": [*scope["headers"], self._header]}
        await self._app(scope, receive, send)


async def add_own_voice(store):
    """One story that isn't a sample, to try hearing someone in their own voice. It is still nobody's real story."""
    words = {"ta-IN": "நான் பரீட்சையில தோத்தேன். இன்னைக்கு நான் ஒரு டீச்சர்.", "en-IN": "I failed my exam. Today I am a teacher.",
             "hi-IN": "मैं परीक्षा में फ़ेल हुआ था। आज मैं टीचर हूँ।"}
    story = store.add_story(nickname="Practice", language="ta-IN", theme="other", title_en="Failed an exam, now a teacher",
                            summary_en="A practice story", consent_at="2026-12-26", own_voice="2026-12-26")
    store.add_clip(story.id, 1, await StandIn().speak(words["ta-IN"], "ta-IN"), words["ta-IN"], "practice",
                   {language: Caption(text, False, language == "ta-IN") for language, text in words.items()})
    store.teller_approves(story.id, revision=1)
    store.publish(story.id, revision=1)
    print(f"A story with its own voice: http://localhost:{PORT}/tell#{story.token}")


async def add_quick_voices(store):
    """Three answers to every other shared question, so the first screen has something to hear. They are samples, said by a computer."""
    said = [("Kaveri", "ta-IN", {"ta-IN": "ஒரு நண்பர்கிட்ட அஞ்சு நிமிஷம் பேசினேன். அது போதும்னு தோணுச்சு.", "en-IN": "I talked to a friend for five minutes. That was enough.", "hi-IN": "मैंने एक दोस्त से पाँच मिनट बात की। उतना काफ़ी था।"}),
            ("Sagar", "hi-IN", {"hi-IN": "मैंने फ़ोन बंद किया और टहलने निकल गया।", "en-IN": "I switched off my phone and went for a walk.", "ta-IN": "போன அணைச்சிட்டு ஒரு நடை போனேன்."}),
            ("Asha", "te-IN", {"te-IN": "ఒక చిన్న పని పూర్తి చేశాను.", "en-IN": "I finished one small thing.", "hi-IN": "मैंने एक छोटा काम पूरा किया।", "ta-IN": "ஒரு சின்ன வேலைய முடிச்சேன்."})]
    sounds = await asyncio.gather(*(StandIn().speak(words[language], language) for _, language, words in said))
    for name, question in QUESTIONS.items():
        if name == "hackathon":
            continue  # its samples are real app ones, in samples/stories.json
        for (nickname, language, words), sound in zip(said, sounds, strict=True):
            story = store.add_story(nickname=nickname, language=language, theme=question.theme, title_en=question.text_en,
                                    summary_en=words["en-IN"], is_sample=True, answers=name)
            store.add_clip(story.id, 1, sound, words[language], "practice",
                           {lang: Caption(text, False, lang == language) for lang, text in words.items()}, computer_voice=True)
            store.teller_approves(story.id, revision=1)
            store.publish(story.id, revision=1)


def serve(page):
    async def reply(_):
        return HTMLResponse(page)
    return reply


def main():
    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(data_dir=Path(folder), proxy_hops=0, admin_password="practice only", publish_at_once=True, room_codes=frozenset({ROOM}))
        app = create_app(settings, StandIn(), connect(settings.data_dir))
        asyncio.run(load_samples(StandIn(), app.state.stories, Path("samples/stories.json")))
        asyncio.run(add_own_voice(app.state.stories))
        asyncio.run(add_quick_voices(app.state.stories))
        for path, file in (("/", "index.html"), ("/tell", "teller.html"), ("/both", "both.html")):
            page = (STATIC / file).read_text().replace("<header", f'<p class="practice">{NOTICE}</p>\n<header', 1)
            app.router.add_route(path, serve(page))
            app.router.routes.insert(0, app.router.routes.pop())  # before the real page
        print(f"Live talk link: http://localhost:{PORT}/#room={ROOM}")
        uvicorn.run(OpenAdmin(app, settings.admin_password), host="127.0.0.1", port=PORT, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
