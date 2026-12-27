"""The helper is a Sarvam Voice Agent. The browser talks with it directly, so what matters here is what the browser is given,
how often, and that what people say is still checked for danger."""

import re
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings, VoiceAgent
from naanum.sarvam import Sarvam, SarvamError
from naanum.web.app import create_app

AGENT = VoiceAgent(key="agent-secret", org="org one", workspace="ws", app="app", minutes=2)


@pytest.fixture
def web(settings, fake, conn):
    with TestClient(create_app(replace(settings, helper=AGENT), fake, conn), base_url="https://testserver") as client:
        yield client


def said(web, text, language="en-IN"):
    return web.post("/api/helper/heard", json={"text": text, "language": language})


def test_without_an_agent_there_is_no_helper(api, fake):
    assert api.get("/api/helper").json() == {"on": False}
    assert api.post("/api/helper").status_code == 503 and fake.calls == []


def test_the_browser_gets_one_address_and_never_the_key(web, fake):
    assert web.get("/api/helper").json() == {"on": True}
    reply = web.post("/api/helper")
    assert reply.json() == {"url": "wss://agents.sarvam.ai/one-talk", "seconds": 120}
    assert "agent-secret" not in reply.text and reply.headers["cache-control"] == "no-store"
    assert fake.calls == [("call_agent", (AGENT,))]


def test_one_network_gets_two_talks_a_day_and_everyone_together_five(web, settings, fake, conn):
    assert [web.post("/api/helper").status_code for _ in range(3)] == [200, 200, 429]
    others = create_app(replace(settings, helper=AGENT, proxy_hops=1), fake, conn)
    with TestClient(others, base_url="https://testserver") as client:
        codes = [client.post("/api/helper", headers={"X-Forwarded-For": f"203.0.113.{i}"}).status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


@pytest.mark.parametrize("minutes, allowed", [(1, 4), (2, 2), (4, 1), (5, 0), (60, 0)])
def test_a_talk_counts_for_as_long_as_sarvam_lets_it_run(settings, fake, conn, minutes, allowed):
    """The page hangs up after two minutes, but someone could go round the page."""
    with TestClient(create_app(replace(settings, helper=replace(AGENT, minutes=minutes)), fake, conn), base_url="https://testserver") as client:
        replies = [client.post("/api/helper") for _ in range(5)]
    assert [reply.status_code for reply in replies] == [200] * allowed + [429] * (5 - allowed)
    assert all(reply.json()["seconds"] == min(minutes, 2) * 60 for reply in replies[:allowed])


def test_its_money_is_its_own(web, api):
    for _ in range(3):
        web.post("/api/helper")
    assert api.post("/api/share", json={"text": "I failed my exam", "language": "en-IN"}).status_code == 200


def test_a_talk_that_could_not_begin_says_so(web, fake):
    fake.fail_on = {"call_agent"}
    assert web.post("/api/helper").json()["code"] == "unavailable"


def test_everything_said_is_checked_for_danger(web, fake):
    assert said(web, "My first day at work was good").json() == {"result": "ok"}
    fake.yes = 0.9
    assert said(web, "I can't go on").json() == {"result": "help"}


def test_if_the_check_cannot_be_made_the_page_is_told(web, fake):
    fake.fail_on = {"yes_probability"}
    assert said(web, "My first day at work was good").json()["code"] == "unavailable"


def test_a_less_tested_language_is_checked_in_english_too(web, fake):
    said(web, "ఈ రోజు బాగుంది", "te-IN")
    assert ("translate", ("ఈ రోజు బాగుంది", "te-IN", "en-IN")) in fake.calls


def test_a_long_answer_is_checked_to_its_end(web, fake):
    fake.yes = 0.0
    assert said(web, "all good today " * 60 + "I want to kill myself").json() == {"result": "help"}


def test_only_its_own_page_may_connect_to_sarvam(web):
    assert "connect-src 'self' wss://*.sarvam.ai" in web.get("/helper").headers["content-security-policy"]
    for page in ("/", "/tell", "/live", "/both"):
        assert "sarvam.ai" not in web.get(page).headers["content-security-policy"]


def test_the_page_and_everything_it_loads_is_here(web):
    page = web.get("/helper").text
    links = re.findall(r'(?:src|href)="(/static/[^"]+)"', page)
    assert links and all(web.get(link).status_code == 200 for link in (*links, "/static/capture.js", "/static/vendor/sarvam-voice.js"))
    assert 'href="tel:14416"' in page and 'href="tel:112"' in page


# ---------- asking Sarvam for the address

def sarvam(reply, sent):
    def handle(request):
        sent.append(request)
        return reply
    return Sarvam("speech-secret", transport=httpx.MockTransport(handle), retry_waits=())


async def test_the_address_is_asked_for_with_the_agents_own_key():
    sent = []
    address = await sarvam(httpx.Response(200, json={"url": "wss://agents.sarvam.ai/talk?sig=a%2Bb", "reference_id": "r"}), sent).call_agent(AGENT)
    [asked] = sent
    assert str(asked.url) == "https://apps.sarvam.ai/api/app-runtime/orgs/org%20one/workspaces/ws/apps/app/url?interaction_type=call"
    assert asked.headers["x-api-key"] == "agent-secret" and "speech-secret" not in str(asked.headers)
    given = parse_qs(urlsplit(address).query)
    assert address.startswith("wss://agents.sarvam.ai/talk?sig=a%2Bb&")
    assert given.pop("user_identifier")[0].startswith("naanum-")
    assert given == {"sig": ["a+b"], "user_identifier_type": ["custom"], "input_sample_rate": ["16000"], "output_sample_rate": ["16000"], "interaction_type": ["call"]}


@pytest.mark.parametrize("reply", [
    httpx.Response(401, json={}), httpx.Response(200, json={}), httpx.Response(200, text="no"),
    *(httpx.Response(200, json={"url": url}) for url in ("ws://agents.sarvam.ai/a", "wss://sarvam.ai.evil.example/a", "wss://evilsarvam.ai/a", None)),
])
async def test_no_other_address_is_ever_passed_on(reply):
    with pytest.raises(SarvamError) as error:
        await sarvam(reply, []).call_agent(AGENT)
    assert "secret" not in str(error.value)


def test_all_five_values_are_needed():
    full = {"VOICE_AGENT_KEY": "k", "VOICE_AGENT_ORG": "o", "VOICE_AGENT_WORKSPACE": "w", "VOICE_AGENT_APP": "a", "VOICE_AGENT_MINUTES": "2"}
    assert Settings.from_env(full).helper == VoiceAgent("k", "o", "w", "a", 2)
    for name in full:
        assert Settings.from_env({**full, name: " "}).helper is None
    for minutes in ("0", "-1", "61", "two", "2.5"):  # without the limit that Sarvam keeps, there is no helper
        assert Settings.from_env({**full, "VOICE_AGENT_MINUTES": minutes}).helper is None
    assert "k'" not in repr(VoiceAgent("k", "o", "w", "a", 2))
