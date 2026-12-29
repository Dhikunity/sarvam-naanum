"""Sends a short message to someone's phone through its browser's push service (RFC 8030, 8291 and 8292).

The message is sealed for that one phone, so Google, Apple, Mozilla and Microsoft carry it without being able to read it.
The address of a phone is as good as a key, so it is never logged.
"""

from __future__ import annotations  # the names of the keys, when their library is missing

import base64
import json
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import urlsplit

import httpx

try:
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
except ImportError:  # a host may refuse this library. Then nobody can turn notifications on, and everything else works
    READY = False
else:
    READY, CURVE = True, ec.SECP256R1()

KEEP_TRYING = 24 * 3600  # seconds a push service holds a message for a phone that is off
SIGNED_FOR = 12 * 3600
# A page chooses the address, so without this list anyone could make the server call any address, even inside its own network.
SERVICES = re.compile(r"fcm\.googleapis\.com|web\.push\.apple\.com|([\w-]+\.)?push\.services\.mozilla\.com|[\w-]+\.notify\.windows\.com")

Result = Literal["sent", "gone", "failed"]
log = logging.getLogger("naanum")
logging.getLogger("httpx").setLevel(logging.WARNING)  # it would name every address it writes to


@dataclass(frozen=True)
class Address:
    endpoint: str = field(repr=False)
    p256dh: str = field(repr=False)
    auth: str = field(repr=False)


def is_address(address: Address) -> bool:
    """A real push service, with keys a message can be sealed with."""
    if not READY or len(address.endpoint) > 1000 or not re.fullmatch(r"https://[\w.-]+/[\x21-\x5b\x5d-\x7e]*", address.endpoint, re.ASCII):
        return False
    if not SERVICES.fullmatch(urlsplit(address.endpoint).netloc):
        return False
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(CURVE, _bytes(address.p256dh))
        return len(_bytes(address.p256dh)) == 65 and len(_bytes(address.auth)) == 16
    except ValueError:
        return False


def new_key() -> str:
    """The key that proves messages come from this Naanum. Phones remember it, so it must be kept."""
    return _text(ec.generate_private_key(CURVE).private_numbers().private_value.to_bytes(32))


def public_key(key: str) -> str:
    return _text(_point(_private(key)))


def seal(message: bytes, to: Address, *, once: ec.EllipticCurvePrivateKey | None = None, salt: bytes | None = None) -> bytes:
    """`once` and `salt` are new for every message. Only a test gives them."""
    once, salt = once or ec.generate_private_key(CURVE), salt or secrets.token_bytes(16)
    theirs, ours = _bytes(to.p256dh), _point(once)
    shared = once.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(CURVE, theirs))
    secret = _derive(shared, _bytes(to.auth), b"WebPush: info\0" + theirs + ours, 32)
    key, nonce = _derive(secret, salt, b"Content-Encoding: aes128gcm\0", 16), _derive(secret, salt, b"Content-Encoding: nonce\0", 12)
    return salt + (4096).to_bytes(4) + bytes([len(ours)]) + ours + AESGCM(key).encrypt(nonce, message + b"\x02", None)


def signature(key: str, endpoint: str, site: str, now: float | None = None) -> str:
    """Tells the push service who is sending, and where to complain."""
    service = urlsplit(endpoint)
    claims = {"aud": f"{service.scheme}://{service.netloc}", "exp": int(time.time() if now is None else now) + SIGNED_FOR, "sub": site}
    said = ".".join(_text(json.dumps(part, separators=(",", ":")).encode()) for part in ({"typ": "JWT", "alg": "ES256"}, claims))
    r, s = decode_dss_signature(_private(key).sign(said.encode(), ec.ECDSA(SHA256())))
    return f"vapid t={said}.{_text(r.to_bytes(32) + s.to_bytes(32))}, k={public_key(key)}"


class Post:
    """Carries messages. It never raises, and never follows a redirect to somewhere else."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self._http = httpx.AsyncClient(timeout=10, follow_redirects=False, transport=transport)

    async def __call__(self, to: Address, message: bytes, key: str, site: str) -> Result:
        try:
            answer = await self._http.post(to.endpoint, content=seal(message, to), headers={
                "Authorization": signature(key, to.endpoint, site), "Content-Encoding": "aes128gcm",
                "Content-Type": "application/octet-stream", "TTL": str(KEEP_TRYING), "Urgency": "normal"})
        except httpx.HTTPError as error:
            log.warning("A notification could not be sent: %s", type(error).__name__)
            return "failed"
        if answer.status_code in (404, 410):
            return "gone"
        if not answer.is_success:
            log.warning("A push service refused a notification: %s", answer.status_code)
            return "failed"
        return "sent"

    async def close(self) -> None:
        await self._http.aclose()


def _derive(secret: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=SHA256(), length=length, salt=salt, info=info).derive(secret)


def _private(key: str) -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(_bytes(key)), CURVE)


def _point(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)


def _bytes(text: str) -> bytes:
    return base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)


def _text(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
