"""What a page can show while someone waits: which step their words are at, and never the words."""

import asyncio

import pytest


from naanum.kindness import KINDS
from naanum.progress import KEEP_SECONDS, MOST, Progress, Watched

TOKEN = "a" * 22
HEADERS = {"X-Naanum-Steps": TOKEN}
SAID = {"text": "I failed my exam", "language": "en-IN"}


def steps(web, token=TOKEN):
    return web.get(f"/api/steps/{token}").json()["steps"]


@pytest.fixture(autouse=True)
def matching(fake, story):
    fake.scores = {f"s{story.id}": 0.9, "none": 0.1}


def test_each_step_is_told_in_order_with_its_time_and_who_did_it(api, story):
    api.post("/api/share", json=SAID | {"text": "பரீட்சை போச்சு", "language": "ta-IN"}, headers=HEADERS)
    shown = steps(api)
    assert [step["name"] for step in shown] == ["safety", "translating", "matching"]
    assert all(step["done"] and step["ms"] >= 0 for step in shown)
    assert [step["by"] for step in shown] == [["Prism"], ["Mayura"], ["Prism"]]


def test_nobody_is_followed_unless_the_page_asked(api, story):
    api.post("/api/share", json=SAID)
    assert steps(api) == []


def test_the_words_are_never_in_it(api, story):
    api.post("/api/share", json=SAID, headers=HEADERS)
    assert "exam" not in api.get(f"/api/steps/{TOKEN}").text


def test_a_name_that_is_too_short_or_already_used_is_not_followed(api, story):
    api.post("/api/share", json=SAID, headers={"X-Naanum-Steps": "guess"})
    assert api.get("/api/steps/guess").json() == {"steps": []}
    api.post("/api/share", json=SAID, headers=HEADERS)
    before = steps(api)
    api.post("/api/share", json=SAID, headers=HEADERS)
    assert steps(api) == before


def test_a_step_that_fails_is_over_too(api, fake, story):
    fake.fail_on = {"translate"}
    api.post("/api/share", json=SAID | {"text": "பரீட்சை", "language": "ta-IN"}, headers=HEADERS)
    assert steps(api)[-1]["name"] == "translating" and steps(api)[-1]["done"]


def test_old_ones_are_forgotten_and_there_are_never_too_many():
    clock = [0.0]
    progress = Progress(lambda: clock[0])
    for number in range(MOST + 5):
        progress.begin(f"{number:022}")
    assert len(progress) == MOST
    clock[0] = KEEP_SECONDS + 1
    progress.begin(TOKEN)
    assert len(progress) == 1


class Slow:
    def __init__(self):
        self.go = asyncio.Event()

    async def choose(self, state, instructions, options):
        await self.go.wait()

    async def complete_json(self, system, user, name, schema, **more):
        await self.go.wait()

    async def transcribe(self, wav, **more):
        await self.go.wait()


def test_a_step_shows_while_it_is_happening_and_two_judges_are_one_step():
    async def run():
        slow, progress = Slow(), Progress()
        client = Watched(slow)
        with progress.follow(TOKEN):
            both = asyncio.gather(client.choose("x", "q", KINDS), client.complete_json("s", "u", "judgement", {}, model="glm5.3-flash"))
        await asyncio.sleep(0)
        during = progress.steps(TOKEN)
        slow.go.set()
        await both
        return during, progress.steps(TOKEN)
    during, after = asyncio.run(run())
    assert [(step["name"], step["done"], step["by"]) for step in during] == [("kindness", False, ["Prism", "GLM"])]
    assert after[0]["done"]


def test_working_outside_a_request_is_not_followed():
    async def run():
        slow = Slow()
        slow.go.set()
        await Watched(slow).transcribe(b"")
    asyncio.run(run())
