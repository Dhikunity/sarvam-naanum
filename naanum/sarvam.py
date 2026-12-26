"""The only file that talks to Sarvam."""

import asyncio
import base64
import json
from dataclasses import dataclass

import httpx

from naanum.config import LANGUAGES, VOICES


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
    def __init__(self, api_key: str, *, transport=None, retry_waits=(0.5, 1.5)):
        self._retry_waits = retry_waits
        self._http = httpx.AsyncClient(
            base_url="https://api.sarvam.ai",
            headers={"api-subscription-key": api_key},
            timeout=20,
            transport=transport,
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def transcribe(self, wav: bytes, *, words: bool = False, expected: str | None = None) -> Transcript:
        """Saaras works out the language itself, unless the speaker chose one it tends to take for a bigger neighbour.

        Left to itself it wrote Konkani as Marathi, Dogri as Punjabi and Bodo as English.
        """
        told = expected in LANGUAGES and expected not in VOICES
        fields = {"model": "saaras:v4", "language_code": expected if told else "unknown", "mode": "transcribe"}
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
        for wait in (*self._retry_waits, None):
            try:
                reply = await self._http.post(path, **request)
            except httpx.HTTPError as error:
                raise SarvamError(f"{path}: {type(error).__name__}") from None
            if reply.status_code in (429, 503) and wait is not None:
                await asyncio.sleep(_asked_to_wait(reply) or wait)
                continue
            break
        if reply.status_code != 200:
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
