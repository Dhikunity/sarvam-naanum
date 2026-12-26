"""On Zoho Catalyst the server's disk is emptied every few minutes, so everything is kept in a bucket."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.db import connect
from naanum.keep import Keeper, NotKept
from naanum.stories import StoryStore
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


def keepers(tmp_path, shelf, **more):
    """Two servers' storage, without the web in between, to try what happens when they overlap."""
    made = []
    for name in ("old", "new"):
        conn = connect(tmp_path / name)
        (tmp_path / name / "audio").mkdir()
        made.append((conn, Keeper(conn, tmp_path / name, shelf, **more)))
    return made


def invite(conn, name):
    with conn:
        conn.execute("INSERT INTO invite VALUES (?, ?)", (name, datetime.now(timezone.utc).isoformat()))


def invited(conn):
    return {row[0] for row in conn.execute("SELECT * FROM invite")}


async def test_every_change_lost_to_another_server_is_reported_not_only_the_first(tmp_path, shelf):
    (a, old), (_, new) = keepers(tmp_path, shelf)
    first, second = await old.ready({}, writing=True), await old.ready({}, writing=True)
    invite(a, "one"), invite(a, "two")
    old.done(), old.done()
    await new.ready({})
    for turn in (first, second):
        with pytest.raises(NotKept):
            await old.save(turn)


async def test_a_newer_copy_is_not_fetched_in_the_middle_of_a_change(tmp_path, shelf):
    (a, old), (b, new) = keepers(tmp_path, shelf)
    turn = await old.ready({}, writing=True)
    await new.ready({}, writing=True)
    invite(b, "newer")
    new.done()
    await new.save()
    other = asyncio.create_task(old.ready({}, writing=True))
    await asyncio.sleep(0.1)
    assert not other.done() and invited(a) == set()
    invite(a, "too late")
    old.done()
    await other
    assert invited(a) == {"newer"}
    with pytest.raises(NotKept):
        await old.save(turn)


async def test_a_voice_removed_on_another_server_soon_stops_playing_here(tmp_path, shelf):
    now = [0.0]
    (a, old), (b, new) = keepers(tmp_path, shelf, clock=lambda: now[0])
    await old.ready({}, writing=True)
    invite(a, "asked to be removed")
    old.done()
    await old.save()
    await new.ready({}, writing=True)
    with b:
        b.execute("DELETE FROM invite")
    new.done()
    await new.save()
    now[0] = 60
    await old.ready({})
    assert invited(a) == set()


async def test_a_change_is_not_called_kept_when_another_server_took_over_while_it_was_sent(tmp_path, shelf):
    (a, old), _ = keepers(tmp_path, shelf)
    turn = await old.ready({}, writing=True)
    invite(a, "one")
    old.done()
    write = shelf.write

    def slowly(name, data):
        write(name, data)
        if name == "naanum.db":
            write("holder", b"another server")

    shelf.write = slowly
    with pytest.raises(NotKept):
        await old.save(turn)


async def test_a_new_server_claims_the_bucket_before_it_looks_inside(tmp_path, shelf):
    done = []
    names, write = shelf.names, shelf.write
    shelf.names = lambda: done.append("look") or names()
    shelf.write = lambda name, data: done.append(name) or write(name, data)
    await keepers(tmp_path, shelf)[0][1].ready({})
    assert done[:2] == ["holder", "look"]


async def test_a_change_that_never_ends_cannot_hold_everyone_up_or_take_the_bucket(tmp_path, shelf, monkeypatch):
    monkeypatch.setattr("naanum.keep.PATIENCE", 0.05)
    (_, old), (_, new) = keepers(tmp_path, shelf)
    await old.ready({}, writing=True)  # and never done
    await new.ready({})
    holder = shelf.files["holder"]
    with pytest.raises(NotKept):
        await asyncio.wait_for(old.ready({}, writing=True), 1)
    assert shelf.files["holder"] == holder, "the healthy server keeps its place"
    old.done()
    await old.ready({})


async def test_a_recording_removed_by_the_last_change_in_progress_is_fetched_again(tmp_path, shelf):
    (a, old), (b, new) = keepers(tmp_path, shelf)
    story = add(StoryStore(a, tmp_path / "old"))
    await old.ready({}, writing=True)
    old.done()
    await old.save()
    turn = await old.ready({}, writing=True)
    await new.ready({}, writing=True)
    invite(b, "newer")
    new.done()
    await new.save()
    other = asyncio.create_task(old.ready({}, writing=True))
    await asyncio.sleep(0.1)
    StoryStore(a, tmp_path / "old").remove(story.id)
    old.done()
    await other
    clips = StoryStore(a, tmp_path / "old").clips(story.id)
    assert clips and all(clip.audio.exists() for clip in clips)
    with pytest.raises(NotKept):
        await old.save(turn)


async def test_a_recording_nothing_refers_to_is_deleted_everywhere(tmp_path, shelf):
    (a, old), (b, new) = keepers(tmp_path, shelf)
    add(StoryStore(a, tmp_path / "old"))
    await old.ready({}, writing=True)
    old.done()
    await old.save()
    shelf.files["audio/left-behind.mp3"] = b"someone's voice"
    await new.ready({})
    assert not (tmp_path / "new" / "audio" / "left-behind.mp3").exists()
    assert new.changed
    await new.save()
    assert "audio/left-behind.mp3" not in shelf.files
    assert len([name for name in shelf.files if name.startswith("audio/")]) == 2


async def test_a_slow_upload_does_not_count_as_a_change_in_progress(tmp_path, fake, shelf, monkeypatch):
    monkeypatch.setattr("naanum.web.app.UPLOAD_SECONDS", 0.1)
    home = tmp_path / "server"
    conn = connect(home)
    keeper = Keeper(conn, home, shelf)
    app = create_app(Settings(data_dir=home, admin_password=PASSWORD), fake, conn, keeper)
    sent, said = [{"type": "http.request", "body": b"{", "more_body": True}], []

    async def receive():
        if sent:
            return sent.pop()
        assert keeper._writing == 0
        await asyncio.sleep(60)

    async def send(message):
        said.append(message)

    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "https", "path": "/api/voices",
             "raw_path": b"/api/voices", "query_string": b"", "root_path": "", "headers": [], "client": ("1.1.1.1", 1), "server": ("testserver", 443)}
    await asyncio.wait_for(app(scope, receive, send), 3)
    assert said[0]["status"] == 503 and keeper._writing == 0


def test_a_recording_that_is_too_big_is_still_refused_plainly(server):
    def parts():
        for _ in range(7):
            yield bytes(1_000_000)

    assert server().post("/admin/api/invites", auth=WHO, headers=PAGE, content=parts()).status_code == 413


def test_waiting_for_news_never_touches_the_bucket(server, shelf):
    web = server()
    seats = web.post("/api/live/both", json={"language": "ta-IN", "other": "hi-IN"}).json()
    line = {"X-Naanum-Line": web.post("/api/live/join", json={"as": "seat", "seat": seats["seeker"]}).json()["line"]}
    opened = len(shelf.opened_with)
    for _ in range(3):
        assert web.get("/api/live/next", headers=line).json()["messages"]
        assert web.post("/api/live/say", headers=line, json={"type": "typing"}).status_code == 204
    assert len(shelf.opened_with) == opened
