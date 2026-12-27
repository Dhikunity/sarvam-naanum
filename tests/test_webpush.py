"""Messages to phones: sealed so that only the phone can read them, and sent only to real push services."""

import base64
import json

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.hashes import SHA256

from naanum import webpush
from naanum.webpush import Address, Post, new_key, public_key, seal, signature

# The worked example in RFC 8291, section 5.
WORDS = b"When I grow up, I want to be a watermelon"
PHONE = Address("https://fcm.googleapis.com/fcm/send/abc", "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", "BTBZMqHH6r4Tts7J_aSIgg")
SEALED = ("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95b"
          "Qpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def raw(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def test_a_message_is_sealed_exactly_as_the_standard_says():
    once = ec.derive_private_key(int.from_bytes(raw("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw")), ec.SECP256R1())
    assert seal(WORDS, PHONE, once=once, salt=raw("DGv6ra1nlYgDCS1FRnbzlw")) == raw(SEALED)


def test_the_same_message_never_looks_the_same_twice():
    assert seal(WORDS, PHONE) != seal(WORDS, PHONE)


def test_the_signature_names_the_push_service_and_proves_the_key():
    key = new_key()
    scheme, rest = signature(key, PHONE.endpoint, "https://naanum.example", now=1_000).split(" ", 1)
    fields = dict(part.split("=", 1) for part in rest.split(", "))
    head, body, proof = fields["t"].split(".")
    assert scheme == "vapid" and fields["k"] == public_key(key)
    assert json.loads(raw(head)) == {"typ": "JWT", "alg": "ES256"}
    assert json.loads(raw(body)) == {"aud": "https://fcm.googleapis.com", "exp": 1_000 + 12 * 3600, "sub": "https://naanum.example"}
    proof, public = raw(proof), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw(fields["k"]))
    public.verify(encode_dss_signature(int.from_bytes(proof[:32]), int.from_bytes(proof[32:])), f"{head}.{body}".encode(), ec.ECDSA(SHA256()))


@pytest.mark.parametrize("endpoint", [
    "https://fcm.googleapis.com/fcm/send/a", "https://web.push.apple.com/QGuQ", "https://updates.push.services.mozilla.com/wpush/v2/g",
    "https://wns2-sg2p.notify.windows.com/w/?token=B"])
def test_real_push_services_are_accepted(endpoint):
    assert webpush.is_address(Address(endpoint, PHONE.p256dh, PHONE.auth))


@pytest.mark.parametrize("endpoint", [
    "http://fcm.googleapis.com/a", "https://localhost/a", "https://169.254.169.254/latest", "https://evil.example/a",
    "https://fcm.googleapis.com.evil.example/a", "https://evilpush.apple.com/a", "https://fcm.googleapis.com:8080/a",
    "https://me@fcm.googleapis.com/a", "https://fcm.googleapis.com\\@evil.example/a", "https://fcm.googleapis.com/a b", "https://[bad/a", "",
    "https://fcm.googleapis.com/" + "a" * 2000])
def test_the_server_can_never_be_sent_anywhere_else(endpoint):
    assert not webpush.is_address(Address(endpoint, PHONE.p256dh, PHONE.auth))


@pytest.mark.parametrize(("p256dh", "auth"), [("AAAA", PHONE.auth), ("B" + "A" * 86, PHONE.auth), ("!!", PHONE.auth), (PHONE.p256dh, "AAAA"), (PHONE.p256dh, "é")])
def test_broken_keys_are_refused(p256dh, auth):
    assert not webpush.is_address(Address(PHONE.endpoint, p256dh, auth))


async def sent(status, key=None):
    seen = []

    def answer(request):
        seen.append(request)
        return httpx.Response(status, headers={"Location": "https://evil.example/"})
    post = Post(httpx.MockTransport(answer))
    result = await post(PHONE, b"hello", key or new_key(), "https://naanum.example")
    await post.close()
    return result, seen


async def test_sending():
    result, [request] = await sent(201)
    assert result == "sent" and str(request.url) == PHONE.endpoint
    assert request.headers["content-encoding"] == "aes128gcm" and request.headers["ttl"] == "86400"
    assert request.headers["authorization"].startswith("vapid t=") and b"hello" not in request.content


@pytest.mark.parametrize(("status", "result"), [(404, "gone"), (410, "gone"), (429, "failed"), (500, "failed"), (307, "failed")])
async def test_a_phone_that_has_gone_is_told_apart_from_trouble(status, result, caplog):
    caplog.set_level("INFO")
    found, seen = await sent(status)
    assert found == result and len(seen) == 1  # it never follows a redirect
    assert "fcm/send/abc" not in caplog.text  # the address is as good as a key


async def test_no_connection_is_only_trouble():
    def answer(request):
        raise httpx.ConnectError("https://fcm.googleapis.com/fcm/send/abc is down")
    post = Post(httpx.MockTransport(answer))
    assert await post(PHONE, b"hello", new_key(), "https://naanum.example") == "failed"
