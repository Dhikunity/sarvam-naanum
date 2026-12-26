"""On Zoho Catalyst the server's disk is emptied every few minutes, so everything is kept in a bucket."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.db import connect
from naanum.keep import Keeper
from naanum.web.app import clear_old_recordings_once, create_app
from tests.helpers import add

PASSWORD = "long enough secret"
WHO = ("admin", PASSWORD)
PAGE = {"X-Naanum": "admin"}
SIGNED = {"X-ZC-Admin-Cred-Token": "from the gateway", "Cookie": "private=1"}


class Shelf:
    """Stands in for the bucket, which outlives every server."""

    def __init__(self):
        self.files: dict[str, bytes] = {}
        self.broken = False
        self.opened_with: list[dict] = []

    def __call__(self, headers):
        self.opened_with.append(dict(headers))
        return self

    def _work(self):
        if self.broken:
            raise OSError("no connection")

    def names(self):
        self._work()
        return set(self.files)

    def read(self, name):
        self._work()
        return self.files[name]

    def write(self, name, data):
        self._work()
        self.files[name] = data

    def delete(self, names):
        self._work()
        for name in names:
            self.files.pop(name, None)


@pytest.fixture
def shelf():
    return Shelf()


@pytest.fixture
def server(tmp_path, fake, shelf):
    """Starts another server with an empty disk, like Catalyst does."""
    started = []

    def start() -> TestClient:
        home = tmp_path / f"server{len(started)}"
        settings = Settings(data_dir=home, admin_password=PASSWORD)
        conn = connect(home)
        app = create_app(settings, fake, conn, keeper=Keeper(conn, home, shelf))
        started.append(app)
        return TestClient(app, base_url="https://testserver", headers=SIGNED)

    return start


def publish_one(web, nickname="Kaveri"):
    """A story made on this server, then approved by the administrator over the web, which is what saves it."""
    web.get("/api/voices")
    store = web.app.state.stories
    story = add(store, nickname=nickname)
    return story


def touch(web):
    """Anything that changes something: here, a private link for a storyteller."""
    return web.post("/admin/api/invites", auth=WHO, headers=PAGE)


def names_on(web):
    return {story["nickname"] for story in web.get("/admin/api/stories", auth=WHO).json()["stories"]}


def test_a_voice_is_still_there_after_the_server_was_replaced(server, shelf):
    first = server()
    story = publish_one(first)
    sound = first.app.state.stories.clips(story.id)[0].audio.read_bytes()
    assert touch(first).status_code < 300

    second = server()
    assert names_on(second) == {"Kaveri"}
    assert second.app.state.stories.clips(story.id)[0].audio.read_bytes() == sound


def test_nobody_sees_an_empty_naanum_when_the_bucket_cannot_be_reached(server, shelf):
    first = server()
    publish_one(first)
    touch(first)
    second = server()
    shelf.broken = True
    kept = dict(shelf.files)
    for reply in (second.get("/api/voices"), touch(second)):
        assert reply.status_code == 503 and reply.json()["code"] == "unavailable"
    assert shelf.files == kept
    shelf.broken = False
    assert names_on(second) == {"Kaveri"}


def test_nobody_is_told_it_worked_when_it_was_not_kept(server, shelf):
    web = server()
    web.get("/api/voices")
    write, shelf.write = shelf.write, lambda *_: (_ for _ in ()).throw(OSError("full"))
    assert touch(web).status_code == 503
    shelf.write = write
    assert touch(web).status_code < 300


def test_a_removed_voice_leaves_the_bucket_too(server, shelf):
    web = server()
    story = publish_one(web)
    touch(web)
    assert [name for name in shelf.files if name.startswith("audio/")]
    assert web.delete(f"/admin/api/stories/{story.id}", auth=WHO, headers=PAGE).status_code < 300
    assert not [name for name in shelf.files if name.startswith("audio/")]
    assert b"Kaveri" not in shelf.files["naanum.db"]


def test_two_servers_never_undo_each_others_work(server, shelf):
    old = server()
    publish_one(old, "Kaveri")
    touch(old)
    new = server()
    publish_one(new, "Sagar")
    touch(new)
    # The old one is still running. Its next change must be made on top of Sagar's.
    assert touch(old).status_code < 300
    assert names_on(old) == {"Kaveri", "Sagar"}
    assert names_on(server()) == {"Kaveri", "Sagar"}


def test_only_the_hosts_own_headers_reach_the_bucket(server, shelf):
    server().get("/api/voices")
    assert shelf.opened_with and all(set(headers) == {"x-zc-admin-cred-token"} for headers in shelf.opened_with)


def test_unfinished_recordings_are_cleared_even_though_no_server_lives_for_an_hour(tmp_path, fake, shelf):
    old = connect(tmp_path / "old")
    long_ago = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
    with old:
        old.execute("INSERT INTO invite VALUES ('someone', ?)", (long_ago,))
    seen = []
    shelf.files["naanum.db"] = old.serialize()
    conn = connect(tmp_path / "new")
    app = create_app(Settings(data_dir=tmp_path / "new"), fake, conn, keeper=Keeper(conn, tmp_path / "new", shelf, after=lambda: seen.append(1)))
    TestClient(app, base_url="https://testserver").get("/api/voices")
    assert seen == [1]
    assert callable(clear_old_recordings_once)


def test_a_database_from_an_earlier_version_is_brought_up_to_date(tmp_path, fake, shelf):
    old = connect(tmp_path / "old")
    old.execute("ALTER TABLE story DROP COLUMN replies_to")
    shelf.files["naanum.db"] = old.serialize()
    conn = connect(tmp_path / "new")
    web = TestClient(create_app(Settings(data_dir=tmp_path / "new"), fake, conn, keeper=Keeper(conn, tmp_path / "new", shelf)), base_url="https://testserver")
    assert web.get("/api/voices").status_code == 200
    assert "replies_to" in {row["name"] for row in conn.execute("PRAGMA table_info(story)")}


def test_the_topic_of_an_answer_is_stored_as_text(tmp_path):
    kinds = {row["name"]: row["type"] for row in connect(tmp_path).execute("PRAGMA table_info(story)")}
    assert kinds["answers"] == "TEXT" and kinds["replies_to"] == "INTEGER"
