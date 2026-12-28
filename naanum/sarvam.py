"""The only file that talks to Sarvam."""

import asyncio
import base64
import html
import json
import re
import secrets
from dataclasses import dataclass
from urllib.parse import quote, urlencode, urlsplit

import httpx

from naanum.config import LANGUAGES, VOICES, VoiceAgent


NAMES = ["Sarvam", "Sarvam Hackathon"]  # said here often, and once written down as "Serum"
PAGE_SECONDS = 25  # how long someone may wait for a page to be read. It usually takes two.


class SarvamError(Exception):
    """Sarvam could not give a usable answer. Never contains what a person said."""


@dataclass(frozen=True)
class Word:
    text: str
    start: float | None
    end: float | None


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None
    words: tuple[Word, ...] = ()


@dataclass(frozen=True)
class Dictated:
    said: str  # the exact words
    text: str  # the same without "um", repeats and corrected slips
    language: str | None


class Sarvam:
    def __init__(self, api_key: str, *, transport=None, retry_waits=(0.5, 1.5), poll_wait=0.7):
        self._retry_waits, self._poll_wait = retry_waits, poll_wait
        self._http = httpx.AsyncClient(
            base_url="https://api.sarvam.ai",
            headers={"api-subscription-key": api_key},
            timeout=20,
            transport=transport,
        )
        # Voice Agents live elsewhere and have another key, so the one above is never sent there.
        self._agents = httpx.AsyncClient(base_url="https://apps.sarvam.ai/api/app-runtime", timeout=20, transport=transport)

    async def close(self) -> None:
        await self._http.aclose()
        await self._agents.aclose()

    async def transcribe(self, wav: bytes, *, words: bool = False, expected: str | None = None) -> Transcript:
        """Saaras works out the language itself, unless the speaker chose one it tends to take for a bigger neighbour.

        Left to itself it wrote Konkani as Marathi, Dogri as Punjabi and Bodo as English.
        """
        told = expected in LANGUAGES and expected not in VOICES
        fields = {"model": "saaras:v4", "language_code": expected if told else "unknown", "mode": "transcribe",
                  "keyterms": json.dumps(NAMES)}
        if words:
            fields |= {"timestamp_granularity": "word"}  # this mode keeps rough words, and unlike "verbatim" it keeps full stops
        body = await self._post("/speech-to-text", data=fields, files={"file": ("speech.wav", wav, "audio/wav")})
        with _reading("speech-to-text"):
            found = tuple(Word(w["text"], w.get("start"), w.get("end")) for w in body.get("words") or ())
            return Transcript(body["transcript"].strip(), body.get("language_code"), found)

    async def dictate(self, wav: bytes) -> Dictated:
        """Writes a clip down and tidies it. Tidying can drop a whole sentence, so whatever has to be checked is in `said`."""
        body = await self._post("/v2/dictate", data={"mode": "transcribe"}, files={"file": ("speech.wav", wav, "audio/wav")})
        with _reading("dictate"):
            language = body.get("language_code")
            return Dictated(body["transcript"].strip(), body["text"].strip(), "od-IN" if language == "or-IN" else language)

    async def translate(self, text: str, source: str, target: str) -> str:
        if source == target:
            return text
        # Mayura sounds the way people talk, in eleven languages. Sarvam-Translate knows them all, but only formally.
        everyday = source in VOICES and target in VOICES
        body = await self._post("/translate", json={
            "input": text, "source_language_code": source, "target_language_code": target,
            "model": "mayura:v1" if everyday else "sarvam-translate:v1", "mode": "modern-colloquial" if everyday else "formal",
        })
        with _reading("translate"):
            return body["translated_text"].strip()

    async def speak(self, text: str, language: str) -> bytes:
        body = await self._post("/text-to-speech", json={
            "text": text, "language_code": language, "model": "bulbul:v4-flash",
            "speaker": VOICES[language], "output_audio_codec": "mp3",
        })
        with _reading("text-to-speech"):
            return base64.b64decode(body["audios"][0], validate=True)

    async def speak_as(self, voice: bytes, text: str, language: str) -> bytes:
        """Reads the text in a copy of the voice in this recording. The copy is made for this one request, so Sarvam saves no
        voice under our account. Sarvam also listens to the result and checks the words."""
        body = await self._post("/voices/clone", files={"ref_audio": ("voice.mp3", voice, "audio/mpeg")}, data={
            "text": text, "language_code": language, "output_audio_codec": "mp3", "enable_qc": "true"})
        with _reading("voice"):
            return base64.b64decode(body["audio_b64"], validate=True)

    async def call_agent(self, agent: VoiceAgent) -> str:
        """The address for one talk with a voice agent. A browser can use it once, and never needs the key."""
        path = "/".join(f"{kind}/{quote(name, safe='')}" for kind, name in (("orgs", agent.org), ("workspaces", agent.workspace), ("apps", agent.app)))
        try:
            reply = await self._agents.get(f"/{path}/url", params={"interaction_type": "call"}, headers={"X-API-Key": agent.key})
        except httpx.HTTPError as error:
            raise SarvamError(f"voice agent: {type(error).__name__}") from None
        if reply.status_code != 200:
            raise SarvamError(f"voice agent: HTTP {reply.status_code}")
        with _reading("voice agent"):
            address = reply.json()["url"]
            parts = urlsplit(address)
            if parts.scheme != "wss" or not (parts.hostname or "").endswith(".sarvam.ai"):
                raise ValueError
        return address + ("&" if parts.query else "?") + urlencode({
            "user_identifier": f"naanum-{secrets.token_hex(8)}", "user_identifier_type": "custom",  # a new name each time, so talks can't be joined up
            "input_sample_rate": 16000, "output_sample_rate": 16000, "interaction_type": "call"})

    async def language_of(self, text: str) -> str | None:
        """The language of a written text, or None. Sarvam names eleven here, and takes some others for a bigger neighbour."""
        body = await self._post("/text-lid", json={"input": text[:1000]})
        return body.get("language_code")

    async def read_page(self, photo: bytes, kind: str) -> str:
        """The words on one photographed page, in any language, so nobody has to say which. Sarvam keeps the photo and the words for 45 days, so people are told that first."""
        started = await self._post("/doc-ai/v1/job/parse", data={"output_format": "md"},
                                   files={"file": ("letter", photo, kind)})
        with _reading("page"):
            job = started["job_id"]
            if not re.fullmatch(r"[\w-]+", job):
                raise ValueError
        try:
            async with asyncio.timeout(PAGE_SECONDS):
                while (status := (await self._get(f"/doc-ai/v1/job/{job}/status")).get("status")) not in ("completed", "partially_completed"):
                    if status in ("failed", "rejected"):
                        raise SarvamError(f"page: {status}")
                    await asyncio.sleep(self._poll_wait)
                read = await self._get(f"/doc-ai/v1/job/{job}/results")
        except TimeoutError:
            raise SarvamError("page: took too long") from None
        with _reading("page"):
            blocks = [block for document in read["documents"] for page in document["pages"]
                      for block in sorted(page.get("blocks") or (), key=lambda one: one["reading_order"])]
            return "\n".join(_plain(block["text"]) for block in blocks if block.get("text"))

    async def choose(self, state: str, instructions: str, options: dict[str, str]) -> dict[str, float]:
        answer = await self._decide(state, {"type": "choice", "instructions": instructions, "criteria": options})
        with _reading("decision"):
            return {option: _probability(answer["probabilities"][option]) for option in options}

    async def yes_probability(self, state: str, instructions: str) -> float:
        answer = await self._decide(state, {"type": "noul", "instructions": instructions})
        with _reading("decision"):
            return _probability(answer["noul"])

    async def complete_json(self, system: str, user: str, name: str, schema: dict, *, max_tokens: int = 2048,
                            model: str = "sarvam-105b") -> dict:
        """105B, or another model from Sarvam's Token Factory. Those think before they answer, so they are asked to be brief."""
        brief = {} if model == "sarvam-105b" else {"reasoning_effort": "low"}
        body = await self._post("/v2/chat/completions", json={
            "model": model, **brief,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0, "max_tokens": max_tokens,
            "response_format": {"type": "json_schema", "json_schema": {"name": name, "schema": schema, "strict": True}},
        })
        with _reading("chat"):
            answer = json.loads(body["choices"][0]["message"]["content"])
            if not isinstance(answer, dict):
                raise TypeError
            return answer

    async def _decide(self, state: str, question: dict) -> dict:
        body = await self._post("/v2/systemone", json={"model": "sarvam-prism", "state": state, "questions": {"q": question}})
        with _reading("decision"):
            return body["answers"]["q"]

    async def _post(self, path: str, **request) -> dict:
        return await self._send("POST", path, **request)

    async def _get(self, path: str) -> dict:
        return await self._send("GET", path)

    async def _send(self, method: str, path: str, **request) -> dict:
        for wait in (*self._retry_waits, None):
            try:
                reply = await self._http.request(method, path, **request)
            except httpx.HTTPError as error:
                raise SarvamError(f"{path}: {type(error).__name__}") from None
            if reply.status_code in (429, 503) and wait is not None:
                await asyncio.sleep(_asked_to_wait(reply) or wait)
                continue
            break
        if reply.status_code not in (200, 201):  # 201 when a job has been started
            raise SarvamError(f"{path}: HTTP {reply.status_code}")
        with _reading(path):
            return reply.json()


def _asked_to_wait(reply: httpx.Response) -> float:
    """Seconds Sarvam asked for, at most 5. Someone is looking at the screen."""
    try:
        return max(0, min(float(reply.headers.get("retry-after", 0)), 5))
    except ValueError:
        return 0


def _probability(value) -> float:
    number = float(value)
    if not 0 <= number <= 1:  # also refuses NaN
        raise ValueError
    return number


class _reading:
    """Turns any surprise in a reply into a SarvamError without quoting the reply."""

    def __init__(self, what: str):
        self._what = what

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        if kind and issubclass(kind, (KeyError, IndexError, TypeError, ValueError, AttributeError)):
            raise SarvamError(f"{self._what}: unexpected reply") from None
        return False


def _plain(text: str) -> str:
    """Tables come as HTML. This keeps their words, with one line for each row."""
    if "</table>" in text:
        text = " ".join(text.split()).replace("</tr>", "\n")
        text = html.unescape(re.sub(r"</?[a-z][^<>]*>", " ", text))
        text = "\n".join(line for row in text.split("\n") if (line := " ".join(row.split())))
    return text.strip()
