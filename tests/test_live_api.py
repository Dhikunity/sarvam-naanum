import asyncio

import pytest
from fastapi.testclient import TestClient

from naanum.config import Settings
from naanum.sarvam import Word
from naanum.web import live
from naanum.web.app import create_app, production
from naanum.web.lines import Lines
from tests.helpers import FINE, add, rough_if, rough_word, wav

CODE = "tea-and-letter"
PASSWORD = "a long test password"


@pytest.fixture
def make(settings, fake, conn, monkeypatch):
    monkeypatch.setattr(live, "HOLD", 0.2)
    fake.scores, fake.transcript, fake.language = FINE, "नमस्ते दोस्त", "hi-IN"
    fake.words = (Word("नमस्ते", 0.1, 0.5), Word("दोस्त", 0.6, 1.0))
    opened = []

    def build(**changes):
        given = Settings(**{"data_dir": settings.data_dir, "room_codes": frozenset({CODE}), "admin_password": PASSWORD} | changes)
        client = TestClient(create_app(given, fake, conn), base_url="https://testserver")
        client.__enter__()
        opened.append(client)
        return client

    yield build
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def web(make):
    return make()


def both(web):
    return web.post("/api/live/both", json={"language": "ta-IN", "other": "hi-IN"}).json()


def seat(token):
    return {"X-Naanum-Seat": token}


class Page:
    """One open page: it joins with its first message, then keeps asking for what is new."""

    def __init__(self, web):
        self._web, self.line, self._got, self._after = web, None, [], 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.line:
            self.send_json({"type": "bye"})

    def _take(self, body):
        for one in body["messages"]:
            self._after = one["n"]
            self._got.append(one["message"])

    def send_json(self, message):
        if self.line is None:
            body = self._web.post("/api/live/join", json=message).json()
            self.line = body["line"]
            return self._take(body)
        assert self._web.post("/api/live/say", headers={"X-Naanum-Line": self.line}, json=message).status_code in (204, 409)

    def ask(self, after=None):
        return self._web.get("/api/live/next", params={"after": self._after if after is None else after}, headers={"X-Naanum-Line": self.line or ""})

    def receive_json(self):
        while not self._got:
            reply = self.ask()
            assert reply.status_code == 200, reply.text
            self._take(reply.json())
        return self._got.pop(0)


def read(socket, kind):
    """The next message of this kind."""
    while (message := socket.receive_json())["type"] != kind:
        pass
    return message


def spent(conn, who="%"):
    return conn.execute("SELECT COALESCE(SUM(paise), 0) FROM spending WHERE browser_id LIKE ?", (who,)).fetchone()[0]


def meet(web, story):
    """Seats for two people who have found each other."""
    with Page(web) as teller:
        teller.send_json({"as": "teller", "key": story.token})
        read(teller, "available")
        assert web.post("/api/live/available", json={"code": CODE, "story": story.id}).json() == {"available": True}
        with Page(web) as seeker:
            seeker.send_json({"as": "seeker", "code": CODE, "story": story.id, "language": "ta-IN", "adult": True})
            read(teller, "request")
            teller.send_json({"type": "accept"})
            return {"seeker": read(seeker, "seat")["seat"], "teller": read(teller, "seat")["seat"]}


def test_two_people_meet_and_talk(web, conn, story):
    seats = meet(web, story)
    with Page(web) as seeker:
        seeker.send_json({"as": "seat", "seat": seats["seeker"]})
        read(seeker, "state")
        sent = web.post("/api/live/turn", headers=seat(seats["teller"]), files={"audio": ("a.wav", wav(), "audio/wav")})
        assert sent.json() == {"result": "delivered"}
        while not (state := read(seeker, "state"))["turns"]:
            pass
        [turn] = state["turns"]
        assert turn["caption"] == "[ta-IN] नमस्ते दोस्त"
        heard = web.get(f"/api/live/audio/{turn['id']}", headers=seat(seats["seeker"]))
        assert heard.headers["content-type"] == "audio/mpeg" and "no-store" in heard.headers["cache-control"]
        assert web.post(f"/api/live/voice/{turn['id']}", headers=seat(seats["seeker"])).content.startswith(b"mp3:")
    assert spent(conn, "live") == spent(conn) > 0  # talks with a room code don't use the public's money


def test_talks_with_a_room_code_have_their_own_limit(make, fake, story):
    web = make(live_limit_paise=10)
    seats = meet(web, story)
    before = len(fake.calls)
    reply = web.post("/api/live/turn", headers=seat(seats["teller"]), files={"audio": ("a.wav", wav(), "audio/wav")})
    assert reply.json()["code"] == "daily_limit" and len(fake.calls) == before


def test_someone_can_report_after_the_other_person_left(web, conn, story):
    seats = meet(web, story)
    with Page(web) as teller:
        teller.send_json({"as": "seat", "seat": seats["teller"]})
        read(teller, "state")
        teller.send_json({"type": "leave"})
        while not read(teller, "state")["ended"]:
            pass
    assert web.post("/api/live/report", headers=seat(seats["seeker"]), json={"reason": "unkind"}).status_code == 204
    assert web.post("/api/live/report", headers=seat("wrong"), json={"reason": "unkind"}).status_code == 409
    assert tuple(conn.execute("SELECT reason, seeker_report FROM talk").fetchone()) == ("left", "unkind")


@pytest.mark.parametrize("hello", [{}, {"as": "seat", "seat": "wrong"}, {"as": "seat", "seat": ["x"]},
                                   {"as": "seeker", "code": "wrong", "story": 1, "language": "ta-IN", "adult": True}])
def test_a_stranger_is_refused_and_given_no_line(web, story, hello):
    body = web.post("/api/live/join", json=hello).json()
    assert body["line"] is None and [one["message"]["type"] for one in body["messages"]] == ["refused"]
    for line in ("", "wrong"):
        assert web.get("/api/live/next", headers={"X-Naanum-Line": line}).status_code == 409
        assert web.post("/api/live/say", headers={"X-Naanum-Line": line}, json={"type": "leave"}).status_code == 409


@pytest.mark.parametrize("sent", [b"not json", b"[]", b'"x"', b'{"as": "' + b"x" * 5000 + b'"}'])
def test_nonsense_is_refused_plainly(web, sent):
    assert web.post("/api/live/join", content=sent, headers={"Content-Type": "application/json"}).status_code in (413, 422)


def test_a_lost_answer_can_be_asked_for_again(web):
    with Page(web) as page:
        page.send_json({"as": "seat", "seat": both(web)["seeker"]})
        web.post("/api/live/turn", headers=seat("wrong"), data={"text": "x"})
        page.send_json({"type": "hold"})
        first, again = page.ask(after=1).json(), page.ask(after=1).json()
        assert first == again and first["messages"][0]["n"] == 2
        assert page.ask(after=first["messages"][-1]["n"]).json() == {"messages": []}


def test_a_page_that_says_goodbye_is_gone_at_once(web):
    seats = both(web)
    with Page(web) as teller, Page(web) as seeker:
        teller.send_json({"as": "seat", "seat": seats["teller"]})
        seeker.send_json({"as": "seat", "seat": seats["seeker"]})
        assert not read(seeker, "state")["ended"]
        teller.send_json({"type": "bye"})
        while read(seeker, "state")["other"]["here"]:
            pass


def test_words_nobody_came_back_for_are_forgotten():
    now = [0.0]
    lines = Lines(clock=lambda: now[0])
    token, line = lines.open()
    line.send({"type": "state", "turns": ["something private"]})
    line.session = type("Closed", (), {"open": False})
    lines.tidy()
    now[0] = 61
    lines.tidy()
    assert lines.find(token) is None


def test_a_wrong_code_learns_nothing(web, story):
    assert web.post("/api/live/available", json={"code": "wrong", "story": story.id}).json() == {"available": False}


@pytest.mark.parametrize("headers", [{}, seat("wrong")])
def test_a_third_person_gets_nothing(web, fake, headers):
    seats = both(web)
    web.post("/api/live/turn", headers=seat(seats["teller"]), files={"audio": ("a.wav", wav(), "audio/wav")})
    before = len(fake.calls)
    for reply in (web.get("/api/live/audio/1", headers=headers), web.post("/api/live/voice/1", headers=headers),
                  web.post("/api/live/turn", headers=headers, data={"text": "x"}),
                  web.post("/api/live/choice", headers=headers, json={"choice": "beep"})):
        assert reply.status_code == 409 and reply.json()["code"] == "over"
    assert len(fake.calls) == before


def test_both_sides_uses_the_public_limit_for_everything(make, fake, conn):
    web = make(room_codes=frozenset())
    seats = both(web)
    start = spent(conn)
    assert start == 0  # opening one uses nobody's allowance
    web.post("/api/live/turn", headers=seat(seats["teller"]), data={"text": "ठीक है"})
    after_turn = spent(conn)
    web.post("/api/live/voice/1", headers=seat(seats["seeker"]))
    after_voice = spent(conn)
    assert start < after_turn < after_voice
    web.post("/api/live/voice/1", headers=seat(seats["seeker"]))
    assert spent(conn) == after_voice  # it was already made


def test_nothing_is_sent_to_sarvam_once_the_limit_is_reached(make, fake):
    web = make(daily_limit_paise=1)
    seats = both(web)
    for sent in ({"data": {"text": "ठीक है"}}, {"files": {"audio": ("a.wav", wav(), "audio/wav")}}):
        reply = web.post("/api/live/turn", headers=seat(seats["teller"]), **sent)
        assert reply.json()["code"] == "daily_limit" and reply.json()["show_help"]
    assert fake.calls == []


def test_one_network_cannot_open_talks_all_day(web):
    from naanum.budget import STARTS_PER_NETWORK
    lobby = web.app.state.lobby
    for _ in range(STARTS_PER_NETWORK):
        both(web)
        lobby._seats.clear()  # that one is over
    assert web.post("/api/live/both", json={"language": "ta-IN", "other": "hi-IN"}).status_code == 429


def test_a_turn_has_the_same_size_limits_as_everything_else(web, fake):
    seats = both(web)
    for sent, code in (({"data": {"text": "x" * 501}}, "too_long"), ({"data": {"text": "  "}}, "silent"),
                       ({"files": {"audio": ("a.wav", wav(31), "audio/wav")}}, "too_long")):
        assert web.post("/api/live/turn", headers=seat(seats["teller"]), **sent).json()["code"] == code
    assert fake.calls == []


def test_a_rough_turn_can_be_beeped(web, fake):
    seats = both(web)
    fake.scores, fake.json = rough_if("दोस्त"), rough_word("दोस्त")
    headers = seat(seats["teller"])
    assert web.post("/api/live/turn", headers=headers, files={"audio": ("a.wav", wav(), "audio/wav")}).json() == {"result": "returned"}
    assert web.post("/api/live/choice", headers=headers, json={"choice": "keep"}).json()["code"] == "changed"
    assert web.post("/api/live/choice", headers=headers, json={"choice": "beep"}).json() == {"result": "delivered"}


def test_the_pages_open_and_say_what_is_on(make):
    web = make()
    assert web.get("/live").status_code == web.get("/both").status_code == 200
    assert web.get("/api/live").json() == {"both": True}
    off = make(live_talk=False)
    assert off.get("/api/live").json() == {"both": False}
    assert off.post("/api/live/both", json={"language": "ta-IN", "other": "hi-IN"}).status_code == 404


def test_the_storyteller_is_told_whether_they_can_be_available(make, store, story):
    draft = add(store, published=False)
    for web, one, expected in ((make(), story, True), (make(), draft, False), (make(room_codes=frozenset()), story, False)):
        assert web.get("/api/teller", headers={"X-Naanum-Story": one.token}).json()["live"] is expected


def test_the_administrator_sees_reports_and_room_links_but_no_words(web, story, conn):
    conn.execute("INSERT INTO talk VALUES ('ab12', '2026-12-25T10:00:00+00:00', '2026-12-25T10:04:00+00:00', 'report', 'unkind', NULL)")
    conn.commit()
    assert web.get("/admin/api/talks").status_code == 401
    body = web.get("/admin/api/talks", auth=("admin", PASSWORD)).json()
    assert body["talks"] == [{"room": "ab12", "started": "2026-12-25T10:00:00+00:00", "ended": "2026-12-25T10:04:00+00:00",
                              "reason": "report", "seeker_report": "unkind", "teller_report": None}]
    assert body["links"] == [f"/#room={CODE}"]


def test_a_page_is_disconnected_after_its_last_message(web, story):
    with Page(web) as first:
        first.send_json({"as": "teller", "key": story.token})
        read(first, "available")
        with Page(web) as second:
            second.send_json({"as": "teller", "key": story.token})
            read(second, "available")
            read(first, "moved")
            first.send_json({"type": "accept"})  # it has no say any more
            assert web.post("/api/live/available", json={"code": CODE, "story": story.id}).json() == {"available": True}


def test_short_room_codes_are_refused_at_the_start(monkeypatch, tmp_path):
    for name, value in {"PROXY_HOPS": "0", "ROOM_CODES": "short", "DATA_DIR": str(tmp_path)}.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match="ROOM_CODES"):
        production()


def test_one_talk_cannot_use_up_every_other_talk(make, conn, story):
    web = make(live_limit_paise=100)
    seats = meet(web, story)
    replies = [web.post("/api/live/turn", headers=seat(seats["teller"]), data={"text": "ठीक है"}).json() for _ in range(12)]
    assert replies[0] == {"result": "delivered"} and replies[-1]["code"] == "daily_limit" and spent(conn, "live") <= 40


async def test_time_keeps_running_after_an_error(monkeypatch):
    class Broken:
        ticks = 0

        def tick(self):
            self.ticks += 1
            raise OSError("disk full")

    lobby = Broken()
    real = asyncio.sleep
    monkeypatch.setattr(live.asyncio, "sleep", lambda _: real(0))
    task = asyncio.create_task(live.keep_time(lobby))
    for _ in range(20):
        await real(0)
    task.cancel()
    assert lobby.ticks > 2


def test_only_reading_shows_that_a_page_is_there(web):
    with Page(web) as page:
        page.send_json({"as": "seat", "seat": both(web)["seeker"]})
        [session] = web.app.state.lobby.sessions
        session.seen = 5.0
        page.send_json({"type": "typing"})
        assert session.seen == 5.0
        page.ask(after=0)
        assert session.seen > 5.0
