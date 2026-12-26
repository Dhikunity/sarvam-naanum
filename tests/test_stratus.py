"""Our use of Catalyst's own library, against a stand-in for its servers. No request leaves this computer."""

import json
from urllib.parse import parse_qs, unquote, urlparse

import pytest
import requests

from naanum.stratus import Stratus

HEADERS = {"x-zc-projectid": "1", "x-zc-project-domain": "naanum.example", "x-zc-project-key": "9", "x-zc-environment": "Development",
           "x-zc-admin-cred-type": "token", "x-zc-admin-cred-token": "admin", "x-zc-user-cred-type": "token", "x-zc-user-cred-token": "admin",
           "x-zc-user-type": "admin"}


@pytest.fixture
def files(monkeypatch):
    files = {}

    def answer(self, method, url, params=None, data=None, headers=None, **more):
        where, asked = urlparse(url), {name: value for name, value in (params or {}).items() if value is not None}
        reply = requests.Response()
        reply.status_code, body = 200, {}
        name = unquote(where.path).removeprefix("/_signed/")
        if where.path.endswith("/bucket/signature"):
            body = {"data": {"signature": "sign=yes", "expiry_time": 9999999999999}}
        elif where.path.endswith("/bucket/objects"):
            left = [key for key in sorted(files) if key > asked.get("continuation_token", "")]
            body = {"data": {"contents": [{"key": key} for key in left[:2]], "truncated": len(left) > 2}}
            if len(left) > 2:
                body["data"]["next_continuation_token"] = left[1]
        elif where.path.endswith("/bucket/object") and method == "PUT":
            for item in more["json"]["objects"]:
                files.pop(item["key"], None)
            body = {"data": {"message": "done"}}
        elif where.netloc.startswith("voices-development.") and method == "PUT":
            if name in files and headers["overwrite"] != "true":
                reply.status_code = 409
            files[name] = data
        elif where.netloc.startswith("voices-development.") and name in files:
            reply._content = files[name]
            return reply
        else:
            reply.status_code = 404
        reply._content = json.dumps(body).encode()
        return reply

    monkeypatch.setattr(requests.Session, "request", answer)
    return files


def test_files_are_written_replaced_listed_read_and_deleted(files):
    bucket = Stratus("voices", HEADERS)
    for name in ("audio/a.mp3", "audio/b.mp3", "holder", "naanum.db"):
        bucket.write(name, name.encode())
    bucket.write("holder", b"someone else")
    assert bucket.names() == {"audio/a.mp3", "audio/b.mp3", "holder", "naanum.db"}, "every page of the list is read"
    assert bucket.read("holder") == b"someone else"
    bucket.delete(["audio/a.mp3"])
    assert "audio/a.mp3" not in bucket.names()


def test_a_missing_file_is_an_error_and_never_an_empty_one(files):
    with pytest.raises(Exception):
        Stratus("voices", HEADERS).read("naanum.db")
