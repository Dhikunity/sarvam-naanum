import base64
import json
from email.parser import BytesParser

import httpx
import pytest

from naanum.sarvam import Dictated, Sarvam, SarvamError, Word


def client_for(replies, sent):
    """A client whose network returns `replies` in order and records requests."""
    queue = list(replies)

    def handle(request):
        sent.append(request)
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, body, *headers = reply
        return httpx.Response(status, json=body, headers=dict(*headers))

    return Sarvam("secret-key", transport=httpx.MockTransport(handle), retry_waits=(0, 0))


def form(request):
    head = b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n"
    parts = BytesParser().parsebytes(head + request.content).get_payload()
    return {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in parts}


CHOICE = {"answers": {"q": {"type": "choice", "choice": "a", "confidence": 0.7, "probabilities": {"a": 0.8, "none": 0.2}}}}


async def test_choose_reads_probabilities():
    sent = []
    client = client_for([(200, CHOICE)], sent)
    assert await client.choose("text", "Which?", {"a": "x", "none": "y"}) == {"a": 0.8, "none": 0.2}
    body = json.loads(sent[0].content)
    assert sent[0].url == "https://api.sarvam.ai/v2/systemone"
    assert sent[0].headers["api-subscription-key"] == "secret-key"
    assert body["model"] == "sarvam-prism" and body["state"] == "text"
    assert body["questions"]["q"] == {"type": "choice", "instructions": "Which?", "criteria": {"a": "x", "none": "y"}}


async def test_choose_refuses_an_answer_with_missing_options():
    client = client_for([(200, CHOICE)], [])
    with pytest.raises(SarvamError):
        await client.choose("text", "Which?", {"a": "x", "b": "z", "none": "y"})


async def test_yes_probability_reads_noul():
    client = client_for([(200, {"answers": {"q": {"type": "noul", "noul": 0.86}}})], [])
    assert await client.yes_probability("text", "Danger?") == 0.86


async def test_words_are_requested_with_times():
    sent = []
    reply = {"transcript": "नमस्ते", "language_code": "hi-IN", "words": [{"text": "नमस्ते", "start": 0.1, "end": 0.5}]}
    t = await client_for([(200, reply)], sent).transcribe(b"wav", words=True)
    fields = form(sent[0])
    assert fields["mode"] == b"transcribe" and fields["timestamp_granularity"] == b"word"
    assert fields["language_code"] == b"unknown" and fields["model"] == b"saaras:v4"
    assert t.words[0] == Word("नमस्ते", 0.1, 0.5) and t.language == "hi-IN"


async def test_plain_transcription_does_not_ask_for_times():
    sent = []
    t = await client_for([(200, {"transcript": " hi ", "language_code": None})], sent).transcribe(b"wav")
    assert "timestamp_granularity" not in form(sent[0]) and t.text == "hi" and t.words == ()


async def test_translate_uses_everyday_language():
    sent = []
    client = client_for([(200, {"translated_text": "me too"})], sent)
    assert await client.translate("நானும்", "ta-IN", "en-IN") == "me too"
    body = json.loads(sent[0].content)
    assert body["model"] == "mayura:v1" and body["mode"] == "modern-colloquial"


async def test_same_language_is_not_translated():
    sent = []
    assert await client_for([], sent).translate("hi", "en-IN", "en-IN") == "hi" and sent == []


async def test_speak_returns_mp3_bytes():
    sent = []
    client = client_for([(200, {"audios": [base64.b64encode(b"sound").decode()]})], sent)
    assert await client.speak("hi", "ta-IN") == b"sound"
    body = json.loads(sent[0].content)
    assert body["output_audio_codec"] == "mp3" and body["language_code"] == "ta-IN" and body["speaker"]


async def test_json_answer_is_parsed():
    sent = []
    reply = {"choices": [{"message": {"content": '{"kinder": "that man"}'}}]}
    client = client_for([(200, reply)], sent)
    assert await client.complete_json("sys", "user", "kinder", {"type": "object"}) == {"kinder": "that man"}
    fmt = json.loads(sent[0].content)["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True


@pytest.mark.parametrize("content", ["not json", "[1]", None])
async def test_bad_json_answer_is_an_error(content):
    client = client_for([(200, {"choices": [{"message": {"content": content}}]})], [])
    with pytest.raises(SarvamError):
        await client.complete_json("s", "u", "n", {})


async def test_rate_limit_is_retried_then_raises():
    sent = []
    client = client_for([(429, {})] * 3, sent)
    with pytest.raises(SarvamError):
        await client.translate("a", "ta-IN", "en-IN")
    assert len(sent) == 3


async def test_overload_recovers_on_retry():
    client = client_for([(503, {}), (200, {"translated_text": "ok"})], [])
    assert await client.translate("a", "ta-IN", "en-IN") == "ok"


async def test_wrong_key_is_not_retried():
    sent = []
    with pytest.raises(SarvamError):
        await client_for([(403, {"error": {"message": "bad"}})], sent).translate("a", "ta-IN", "en-IN")
    assert len(sent) == 1


@pytest.mark.parametrize("reply", [(200, {}), (200, ["x"]), httpx.ReadTimeout("slow")])
async def test_unusable_replies_are_sarvam_errors(reply):
    with pytest.raises(SarvamError):
        await client_for([reply], []).translate("a", "ta-IN", "en-IN")


async def test_errors_show_neither_the_key_nor_what_was_said():
    with pytest.raises(SarvamError) as error:
        await client_for([(400, {"error": {"message": "secret-key private words"}})], []).translate("private words", "ta-IN", "en-IN")
    assert "secret-key" not in str(error.value) and "private" not in str(error.value)


@pytest.mark.parametrize("value", ["NaN", -0.1, 1.5])
async def test_impossible_probabilities_are_errors(value):
    # A NaN would compare as "not dangerous", so it must never get through.
    reply = {"answers": {"q": {"noul": value, "probabilities": {"a": value, "none": 0.1}}}}
    with pytest.raises(SarvamError):
        await client_for([(200, reply)], []).yes_probability("t", "q")
    with pytest.raises(SarvamError):
        await client_for([(200, reply)], []).choose("t", "q", {"a": "x", "none": "y"})


@pytest.mark.parametrize("asked,waited", [("1", 1), ("60", 5), ("soon", 0), ("-3", 0)])
async def test_it_waits_as_long_as_sarvam_asks_but_never_long(monkeypatch, asked, waited):
    slept = []

    async def sleep(seconds):
        slept.append(seconds)

    monkeypatch.setattr("naanum.sarvam.asyncio.sleep", sleep)
    client = client_for([(429, {}, {"Retry-After": asked}), (200, {"answers": {"q": {"noul": 0.2}}})], [])
    assert await client.yes_probability("text", "Danger?") == 0.2 and slept == [waited]


async def test_json_answers_are_steady_and_can_be_kept_short():
    sent = []
    reply = {"choices": [{"message": {"content": "{}"}}]}
    await client_for([(200, reply)], sent).complete_json("s", "u", "n", {}, max_tokens=300)
    body = json.loads(sent[0].content)
    assert body["temperature"] == 0 and body["max_tokens"] == 300


async def test_another_model_from_token_factory_can_answer_and_is_asked_to_think_briefly():
    sent = []
    reply = {"choices": [{"message": {"content": "{}"}}]}
    await client_for([(200, reply)], sent).complete_json("s", "u", "n", {}, model="glm5.3-flash")
    body = json.loads(sent[0].content)
    assert (body["model"], body["reasoning_effort"]) == ("glm5.3-flash", "low")


async def test_105b_is_the_usual_model():
    sent = []
    await client_for([(200, {"choices": [{"message": {"content": "{}"}}]})], sent).complete_json("s", "u", "n", {})
    body = json.loads(sent[0].content)
    assert body["model"] == "sarvam-105b" and "reasoning_effort" not in body


async def test_dictate_gives_the_exact_words_and_the_tidy_ones():
    sent, reply = [], {"transcript": "um, I moved. I moved here.", "text": "I moved here.", "language_code": "en-IN", "degraded": None}
    assert await client_for([(200, reply)], sent).dictate(b"RIFF") == Dictated("um, I moved. I moved here.", "I moved here.", "en-IN")
    assert sent[0].url.path == "/v2/dictate" and b'name="file"' in sent[0].content


async def test_dictate_spells_odia_another_way():
    reply = {"transcript": "ମୁଁ", "text": "ମୁଁ", "language_code": "or-IN", "degraded": None}
    assert (await client_for([(200, reply)], []).dictate(b"RIFF")).language == "od-IN"


@pytest.mark.parametrize("reply", [{}, {"transcript": "a", "text": None, "language_code": "en-IN"}, {"transcript": None, "text": "a", "language_code": None}])
async def test_a_strange_dictate_answer_is_an_error(reply):
    with pytest.raises(SarvamError):
        await client_for([(200, reply)], []).dictate(b"RIFF")


async def test_a_voice_is_copied_for_one_request_and_never_saved():
    sent, reply = [], {"audio_b64": base64.b64encode(b"sound").decode(), "request_id": "x"}
    assert await client_for([(200, reply)], sent).speak_as(b"ID3", "नमस्ते", "hi-IN") == b"sound"
    assert sent[0].url.path == "/voices/clone" and b'name="ref_audio"' in sent[0].content
    assert b"voice_id" not in sent[0].content and "नमस्ते".encode() in sent[0].content


async def test_saaras_is_told_the_names_people_say_here():
    sent = []
    await client_for([(200, {"transcript": "hi", "language_code": "en-IN"})], sent).transcribe(b"wav")
    assert b'name="keyterms"\r\n\r\n["Sarvam", "Sarvam Hackathon"]' in sent[0].content
