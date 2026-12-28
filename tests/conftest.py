import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.db import connect
from naanum.sarvam import Dictated, SarvamError, Transcript
from naanum.stories import StoryStore
from naanum.web.app import create_app
from tests.helpers import add


class FakeSarvam:
    """Stands in for Sarvam. Set the answers, then read `calls`."""

    def __init__(self):
        self.calls: list[tuple[str, tuple]] = []
        self.fail_on: set[str] = set()
        self.yes = 0.0
        self.scores = {}  # or a function of the text
        self.transcript = "I failed my exam"
        self.language = "en-IN"
        self.tidied = None  # what Dictate makes of the transcript, or None when it changes nothing
        self.words = ()
        self.json: dict = {}
        self.page = ""  # what Document AI reads in a photo
        self.named = "en-IN"  # the language Sarvam finds in it
        self.second: dict = {}  # the second judge's answer

    def called(self) -> list[str]:
        return [name for name, _ in self.calls]

    def _record(self, name, *args):
        self.calls.append((name, args))
        if name in self.fail_on:
            raise SarvamError(f"{name} failed")

    async def transcribe(self, wav, *, words=False, expected=None):
        self._record("transcribe", wav, words)
        self.expected = expected
        return Transcript(self.transcript, self.language, self.words)

    async def dictate(self, wav):
        self._record("dictate", wav)
        return Dictated(self.transcript, self.tidied or self.transcript, self.language)

    async def translate(self, text, source, target):
        if source == target:
            return text  # as the real one does, without asking anyone
        self._record("translate", text, source, target)
        return f"[{target}] {text}"

    async def speak(self, text, language):
        self._record("speak", text, language)
        return b"mp3:" + text.encode()

    async def speak_as(self, voice, text, language):
        self._record("speak_as", voice, text, language)
        return b"as them: " + text.encode()

    async def call_agent(self, agent):
        self._record("call_agent", agent)
        return "wss://agents.sarvam.ai/one-talk"

    async def language_of(self, text):
        self._record("language_of", text)
        return self.named

    async def read_page(self, photo, kind):
        self._record("read_page", photo, kind)
        return self.page

    async def choose(self, state, instructions, options):
        self._record("choose", state, instructions, options)
        return self.scores(state) if callable(self.scores) else self.scores

    async def yes_probability(self, state, instructions):
        self._record("yes_probability", state, instructions)
        return self.yes

    async def complete_json(self, system, user, name, schema, *, max_tokens=2048, model="sarvam-105b"):
        if model != "sarvam-105b" and name != "letter":
            self._record("second_judge", system, user)
            return self.second
        self._record("complete_json", system, user, name, schema)
        return self.json


@pytest.fixture
def fake():
    return FakeSarvam()


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def conn(settings):
    return connect(settings.data_dir)


@pytest.fixture
def store(conn, settings):
    return StoryStore(conn, settings.data_dir)


@pytest.fixture
def api(settings, fake, conn):
    with TestClient(create_app(settings, fake, conn), base_url="https://testserver") as client:
        yield client


@pytest.fixture
def story(store):
    return add(store)
