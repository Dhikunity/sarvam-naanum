import asyncio

import pytest

from naanum.config import Settings
from naanum.lobby import MAX_BOTH, Lobby, Refused
from naanum.sarvam import Word
from tests.helpers import FINE, add, rough_if, wav

CODE = "tea-and-letter"


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


class Inbox(list):
    """What one browser was sent."""
    def __call__(self, message):
        self.append(message)

    @property
    def last(self):
        return self[-1]

    def types(self):
        return [m["type"] for m in self]


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def lobby(fake, store, settings, clock):
    fake.scores, fake.transcript, fake.language = FINE, "नमस्ते दोस्त", "hi-IN"
    fake.words = (Word("नमस्ते", 0.1, 0.5), Word("दोस्त", 0.6, 1.0))
    return Lobby(fake, store, Settings(data_dir=settings.data_dir, room_codes=frozenset({CODE})), clock=clock)


def pass_time(lobby, clock, seconds, *here):
    """Lets time go by. The sessions in `here` keep saying they are there."""
    for _ in range(int(seconds)):
        clock.now += 1
        for session in here:
            session.message({"type": "here"})
        lobby.tick()


def available(lobby, story):
    inbox = Inbox()
    return lobby.join({"as": "teller", "key": story.token}, inbox), inbox


def ask(lobby, who, **changes):
    inbox = Inbox()
    hello = {"as": "seeker", "code": CODE, "story": who.id, "language": "ta-IN", "adult": True}
    return lobby.join(hello | changes, inbox), inbox


@pytest.fixture
def talk(lobby, story):
    """Two people who have just started talking: (sessions, inboxes, seats) by role."""
    teller, teller_inbox = available(lobby, story)
    seeker, seeker_inbox = ask(lobby, story)
    teller.message({"type": "accept"})
    seats = {"seeker": seeker_inbox.last["seat"], "teller": teller_inbox.last["seat"]}
    seeker.close(), teller.close()
    inboxes = {role: Inbox() for role in seats}
    sessions = {role: lobby.join({"as": "seat", "seat": seats[role]}, inboxes[role]) for role in seats}
    return sessions, inboxes, seats


# ---------- finding each other

def test_only_the_right_code_shows_who_is_available(lobby, story):
    assert not lobby.is_available(CODE, story.id)
    available(lobby, story)
    assert lobby.is_available(CODE, story.id)
    for wrong in ("", "wrong", None, "பிழை"):
        assert not lobby.is_available(wrong, story.id)


def test_no_codes_means_no_live_talk(fake, store, settings, story):
    closed = Lobby(fake, store, settings)
    with pytest.raises(Refused):
        closed.join({"as": "teller", "key": story.token}, Inbox())
    assert not closed.is_available("", story.id)


@pytest.mark.parametrize("change,code", [({"code": "wrong"}, "not_available"), ({"adult": False}, "invalid"), ({"adult": "yes"}, "invalid"),
                                         ({"language": "fr-FR"}, "invalid"), ({"story": 999}, "not_available"), ({"story": "x"}, "not_available")])
def test_asking_needs_a_code_an_adult_and_someone_there(lobby, story, change, code):
    _, teller = available(lobby, story)
    with pytest.raises(Refused) as refused:
        ask(lobby, story, **change)
    assert refused.value.code == code and teller.types() == ["available"]


def test_only_published_real_storytellers_can_be_available(lobby, store):
    for story in (add(store, published=False), add(store, is_sample=True)):
        with pytest.raises(Refused):
            available(lobby, story)
    for hello in ({"as": "teller", "key": "wrong"}, {"as": "teller"}, {"as": "nobody"}, {}):
        with pytest.raises(Refused):
            lobby.join(hello, Inbox())


def test_availability_ends_after_an_hour_or_when_the_page_closes(lobby, clock, story):
    session, inbox = available(lobby, story)
    pass_time(lobby, clock, 3599, session)
    assert lobby.is_available(CODE, story.id)
    pass_time(lobby, clock, 1, session)
    assert not lobby.is_available(CODE, story.id) and inbox.last["type"] == "unavailable"
    session, _ = available(lobby, story)
    session.close()
    assert not lobby.is_available(CODE, story.id)


def test_a_silent_page_is_treated_as_closed(lobby, clock, story):
    available(lobby, story)
    pass_time(lobby, clock, 16)
    assert not lobby.is_available(CODE, story.id)


def test_a_story_that_was_removed_is_not_available(lobby, store, story):
    available(lobby, story)
    store.remove(story.id)
    assert not lobby.is_available(CODE, story.id)


def test_a_request_shows_only_a_language(lobby, story):
    _, teller = available(lobby, story)
    _, seeker = ask(lobby, story)
    assert teller.last == {"type": "request", "language": "ta-IN", "left": 60} and seeker.last["type"] == "waiting"


def test_a_request_expires_after_60_seconds(lobby, clock, story):
    teller, teller_inbox = available(lobby, story)
    seeker, seeker_inbox = ask(lobby, story)
    pass_time(lobby, clock, 59, teller, seeker)
    assert seeker_inbox.last["type"] == "waiting"
    pass_time(lobby, clock, 1, teller, seeker)
    assert seeker_inbox.last == {"type": "declined"} and teller_inbox.last["type"] == "request_gone"
    teller.message({"type": "accept"})
    assert "seat" not in teller_inbox.types()


def test_declining_and_giving_up(lobby, story):
    teller, teller_inbox = available(lobby, story)
    _, seeker_inbox = ask(lobby, story)
    teller.message({"type": "decline"})
    assert seeker_inbox.last == {"type": "declined"} and lobby.is_available(CODE, story.id)
    seeker, _ = ask(lobby, story)
    seeker.close()
    assert teller_inbox.last["type"] == "request_gone"


def test_one_request_at_a_time(lobby, story):
    available(lobby, story)
    ask(lobby, story)
    assert not lobby.is_available(CODE, story.id)
    with pytest.raises(Refused):
        ask(lobby, story)


def test_a_storyteller_who_leaves_ends_the_request(lobby, story):
    teller, _ = available(lobby, story)
    _, seeker_inbox = ask(lobby, story)
    teller.close()
    assert seeker_inbox.last == {"type": "declined"}


def test_accepting_seats_both_and_ends_availability(lobby, story, talk):
    _, inboxes, seats = talk
    assert seats["seeker"] != seats["teller"] and not lobby.is_available(CODE, story.id)
    seeker, teller = inboxes["seeker"].last, inboxes["teller"].last
    assert (seeker["role"], seeker["other"]["name"], seeker["other"]["language"]) == ("seeker", "Kavin", "hi-IN")
    assert (teller["role"], teller["other"]["name"], teller["other"]["language"]) == ("teller", None, "ta-IN")
    assert seeker["left"] == 600


# ---------- talking

async def say(lobby, seats, role, **what):
    return await lobby.speak(seats[role], **({"wav": wav()} if not what else what))


async def test_a_turn_reaches_the_other_person_translated(lobby, talk):
    _, inboxes, seats = talk
    assert await say(lobby, seats, "teller") == {"result": "delivered"}
    [seen] = inboxes["seeker"].last["turns"]
    assert (seen["mine"], seen["text"], seen["caption"], seen["audio"]) == (False, "नमस्ते दोस्त", "[ta-IN] नमस्ते दोस्त", True)
    [own] = inboxes["teller"].last["turns"]
    assert own["mine"] and inboxes["seeker"].last["turn"] is None
    assert lobby.audio(seats["seeker"], seen["id"]) == lobby.audio(seats["teller"], seen["id"]) != b""


def test_holding_shows_the_other_person_who_is_speaking(lobby, talk):
    sessions, inboxes, _ = talk
    sessions["teller"].message({"type": "hold"})
    assert (inboxes["teller"].last["turn"], inboxes["seeker"].last["turn"]) == ("mine", "theirs")
    sessions["seeker"].message({"type": "hold"})
    assert inboxes["seeker"].last["turn"] == "theirs"
    sessions["teller"].message({"type": "release"})
    assert inboxes["seeker"].last["turn"] is None


async def test_nobody_can_speak_over_the_other(lobby, fake, talk):
    sessions, _, seats = talk
    sessions["teller"].message({"type": "hold"})
    assert await say(lobby, seats, "seeker", typed="x") == {"result": "their_turn"} and fake.calls == []


def test_typing_is_shown_and_fades(lobby, clock, talk):
    sessions, inboxes, _ = talk
    sessions["seeker"].message({"type": "typing"})
    assert inboxes["teller"].last["other"]["typing"]
    pass_time(lobby, clock, 5, *sessions.values())
    assert not inboxes["teller"].last["other"]["typing"]


async def test_danger_shows_help_to_both_and_delivers_nothing(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.yes = 0.9
    assert await say(lobby, seats, "seeker") == {"result": "danger"}
    assert all(inbox.last["help"] == 1 and inbox.last["turns"] == [] for inbox in inboxes.values())
    await say(lobby, seats, "teller")
    assert inboxes["seeker"].last["ended"] == inboxes["teller"].last["ended"] == "help"


async def test_a_failed_check_delivers_nothing(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.fail_on = {"yes_probability"}
    assert await say(lobby, seats, "seeker") == {"result": "unavailable"}
    assert inboxes["teller"].last["turns"] == [] and inboxes["teller"].last["turn"] is None


async def test_hate_is_returned_and_ends_the_talk_the_second_time(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.scores = FINE | {"fine": 0.05, "hate": 0.92}
    assert await say(lobby, seats, "seeker") == {"result": "hate"}
    assert inboxes["teller"].last["turns"] == [] and inboxes["teller"].last["ended"] is None
    await say(lobby, seats, "seeker")
    assert inboxes["teller"].last["ended"] == "hate"


async def test_a_rough_turn_goes_back_only_to_its_sender(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.scores = rough_if("दोस्त")
    fake.json = {"word_indexes": [1], "kinder": "नमस्ते"}
    assert await say(lobby, seats, "teller") == {"result": "returned"}
    assert inboxes["teller"].last["returned"]["choices"] == ("beep", "kinder")
    assert inboxes["seeker"].last["returned"] is None and "दोस्त" not in str(inboxes["seeker"])
    with pytest.raises(Refused):
        await lobby.choose(seats["seeker"], "beep")
    with pytest.raises(Refused):
        await lobby.choose(seats["teller"], "keep")
    assert await lobby.choose(seats["teller"], "beep") == {"result": "delivered"}
    assert inboxes["seeker"].last["turns"][0]["text"] == "नमस्ते ▇▇▇" and inboxes["teller"].last["returned"] is None
    assert "दोस्त" not in str(inboxes["seeker"])


async def test_a_new_turn_replaces_the_returned_one(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.scores = rough_if("दोस्त")
    fake.json = {"word_indexes": [1], "kinder": "नमस्ते"}
    await say(lobby, seats, "teller")
    fake.scores = FINE
    await say(lobby, seats, "teller", typed="ठीक है")
    assert inboxes["teller"].last["returned"] is None
    with pytest.raises(Refused):
        await lobby.choose(seats["teller"], "beep")


async def test_the_computer_voice_reads_the_translation_once(lobby, fake, talk):
    _, inboxes, seats = talk
    await say(lobby, seats, "teller", typed="ठीक है")
    [turn] = inboxes["seeker"].last["turns"]
    assert turn["typed"] and not turn["audio"]
    with pytest.raises(Refused):
        lobby.audio(seats["seeker"], turn["id"])
    first, second = [await lobby.voice(seats["seeker"], turn["id"]) for _ in range(2)]
    assert first == second and [args for name, args in fake.calls if name == "speak"] == [("[ta-IN] ठीक है", "ta-IN")]


@pytest.mark.parametrize("seat", ["", "wrong"])
async def test_a_stranger_gets_nothing(lobby, talk, seat):
    _, _, seats = talk
    await say(lobby, seats, "teller")
    for call in (lambda: lobby.audio(seat, 1), lambda: lobby.join({"as": "seat", "seat": seat}, Inbox()), lambda: lobby.may_speak(seat)):
        with pytest.raises(Refused):
            call()
    with pytest.raises(Refused):
        await lobby.speak(seat, typed="x")


# ---------- losing, leaving and ending

async def test_coming_back_in_time_shows_what_was_missed(lobby, clock, talk):
    sessions, inboxes, seats = talk
    sessions["seeker"].close()
    assert not inboxes["teller"].last["other"]["here"]
    await say(lobby, seats, "teller")
    pass_time(lobby, clock, 20, sessions["teller"])
    again = Inbox()
    lobby.join({"as": "seat", "seat": seats["seeker"]}, again)
    assert len(again.last["turns"]) == 1 and again.last["ended"] is None and inboxes["teller"].last["other"]["here"]


def test_not_coming_back_ends_the_talk(lobby, clock, talk):
    sessions, inboxes, _ = talk
    sessions["seeker"].close()
    pass_time(lobby, clock, 30, sessions["teller"])
    assert inboxes["teller"].last["ended"] == "lost"


def test_a_locked_phone_is_noticed(lobby, clock, talk):
    sessions, inboxes, _ = talk
    pass_time(lobby, clock, 16, sessions["teller"])
    assert not inboxes["teller"].last["other"]["here"]
    pass_time(lobby, clock, 30, sessions["teller"])
    assert inboxes["teller"].last["ended"] == "lost"


def test_a_second_window_takes_over_without_ending_anything(lobby, talk):
    sessions, inboxes, seats = talk
    lobby.join({"as": "seat", "seat": seats["seeker"]}, Inbox())
    assert inboxes["seeker"].last == {"type": "moved"}
    sessions["seeker"].close()
    assert inboxes["teller"].last["other"]["here"]


@pytest.mark.parametrize("message,reason", [({"type": "leave"}, "left"), ({"type": "report", "reason": "unkind"}, "report")])
async def test_after_the_end_nothing_that_was_said_remains(lobby, conn, fake, talk, message, reason):
    sessions, inboxes, seats = talk
    await say(lobby, seats, "teller")
    if message["type"] == "leave":
        sessions["seeker"].message(message)
    else:
        lobby.report(seats["seeker"], message["reason"])
    for inbox in inboxes.values():
        assert inbox.last["ended"] == reason and inbox.last["turns"] == []
    [talk_kept] = lobby.talks()
    assert talk_kept.turns == [] and talk_kept.returned == {}
    [row] = conn.execute("SELECT * FROM talk").fetchall()
    assert set(row.keys()) == {"room", "started", "ended", "reason", "seeker_report", "teller_report"}
    assert (row["reason"], row["seeker_report"], row["teller_report"]) == (reason, message.get("reason"), None)
    with pytest.raises(Refused):
        await say(lobby, seats, "seeker")


def test_an_unknown_report_reason_is_kept_as_other(lobby, conn, talk):
    lobby.report(talk[2]["seeker"], "he said नमस्ते")
    assert conn.execute("SELECT seeker_report FROM talk").fetchone()[0] == "other"


def test_leaving_first_does_not_prevent_a_report(lobby, clock, conn, talk):
    sessions, inboxes, seats = talk
    sessions["teller"].message({"type": "leave"})
    lobby.report(seats["teller"], "other")  # nor does reporting first
    lobby.report(seats["seeker"], "unkind")
    [row] = conn.execute("SELECT reason, seeker_report, teller_report FROM talk").fetchall()
    assert tuple(row) == ("left", "unkind", "other")
    pass_time(lobby, clock, 301)
    for seat in (seats["seeker"], "wrong", ""):
        with pytest.raises(Refused):
            lobby.report(seat, "unkind")


async def test_a_turn_still_being_checked_at_the_end_is_dropped(lobby, fake, talk, monkeypatch):
    sessions, inboxes, seats = talk
    choose = fake.choose

    async def leaves_meanwhile(*args):
        sessions["seeker"].message({"type": "leave"})
        return await choose(*args)

    monkeypatch.setattr(fake, "choose", leaves_meanwhile)
    assert await say(lobby, seats, "teller") == {"result": "ended"}
    assert "नमस्ते" not in str(inboxes["seeker"]) and lobby.talks()[0].turns == []


def test_reminder_and_time_limit(lobby, clock, talk):
    sessions, inboxes, _ = talk
    pass_time(lobby, clock, 480, *sessions.values())
    assert "reminder" in inboxes["seeker"].types() and "reminder" in inboxes["teller"].types()
    pass_time(lobby, clock, 120, *sessions.values())
    assert inboxes["seeker"].last["ended"] == "time"


def test_a_finished_talk_is_forgotten(lobby, clock, talk):
    talk[0]["seeker"].message({"type": "leave"})
    pass_time(lobby, clock, 301)
    assert lobby.talks() == [] and not lobby.busy()


@pytest.mark.parametrize("message", [{}, {"type": "dance"}, {"type": None}, {"type": ["x"]}])
def test_strange_messages_are_ignored(lobby, talk, message):
    talk[0]["seeker"].message(message)
    assert talk[1]["seeker"].last["ended"] is None


# ---------- trying both sides

async def test_both_sides_needs_no_code_and_is_never_a_real_person(fake, store, settings, conn, clock):
    fake.scores = FINE
    lobby = Lobby(fake, store, settings, clock=clock)  # no room codes at all
    seats = lobby.open_both("en-IN", "hi-IN")
    inbox = Inbox()
    session = lobby.join({"as": "seat", "seat": seats["seeker"]}, inbox)
    assert inbox.last["other"]["sample"] and inbox.last["other"]["name"] and lobby.whose_money(seats["teller"]) is None
    assert await lobby.speak(seats["teller"], typed="ठीक है") == {"result": "delivered"}
    session.message({"type": "leave"})
    assert conn.execute("SELECT COUNT(*) FROM talk").fetchone()[0] == 0  # nobody real met


def test_a_talk_nobody_opens_ends(lobby, clock):
    lobby.open_both("ta-IN", "hi-IN")
    pass_time(lobby, clock, 30)
    assert lobby.talks()[0].room.ended == "lost"


# ---------- two things at once

def rough(fake):
    fake.scores = rough_if("दोस्त")
    fake.json = {"word_indexes": [1], "kinder": "नमस्ते"}


async def test_an_unsure_turn_never_reaches_the_other_person(lobby, fake, talk):
    _, inboxes, seats = talk
    fake.scores = FINE | {"fine": 0.5, "insult": 0.4}
    assert await say(lobby, seats, "teller") == {"result": "returned"}
    returned = inboxes["teller"].last["returned"]
    assert (returned["kind"], returned["choices"]) == ("unsure", ()) and inboxes["seeker"].last["turns"] == []
    with pytest.raises(Refused):
        await lobby.choose(seats["teller"], "keep")


def slowly(fake, monkeypatch, name):
    real = getattr(fake, name)

    async def slow(*args, **more):
        await asyncio.sleep(0.02)
        return await real(*args, **more)

    monkeypatch.setattr(fake, name, slow)


async def test_choosing_twice_at_once_delivers_once(lobby, fake, talk, monkeypatch):
    _, inboxes, seats = talk
    rough(fake)
    await say(lobby, seats, "teller")
    slowly(fake, monkeypatch, "translate")
    first, second = await asyncio.gather(*(lobby.choose(seats["teller"], "beep") for _ in range(2)), return_exceptions=True)
    assert first == {"result": "delivered"} and isinstance(second, Refused)
    assert len(inboxes["seeker"].last["turns"]) == 1 and fake.called().count("translate") == 1


async def test_asking_for_the_voice_twice_at_once_makes_it_once(lobby, fake, talk, monkeypatch):
    _, _, seats = talk
    await say(lobby, seats, "teller", typed="ठीक है")
    slowly(fake, monkeypatch, "speak")
    first, second = await asyncio.gather(*(lobby.voice(seats["seeker"], 1) for _ in range(2)))
    assert first == second and fake.called().count("speak") == 1


async def test_sending_twice_at_once_checks_once(lobby, fake, talk, monkeypatch):
    _, inboxes, seats = talk
    slowly(fake, monkeypatch, "yes_probability")
    results = await asyncio.gather(*(say(lobby, seats, "teller", typed="ठीक है") for _ in range(2)))
    assert [r["result"] for r in results] == ["delivered", "busy"]
    assert len(inboxes["seeker"].last["turns"]) == 1 and fake.called().count("yes_probability") == 1


async def test_a_choice_that_could_not_be_translated_can_be_made_again(lobby, fake, talk):
    _, inboxes, seats = talk
    rough(fake)
    await say(lobby, seats, "teller")
    fake.fail_on = {"translate"}
    assert await lobby.choose(seats["teller"], "beep") == {"result": "unavailable"}
    assert inboxes["teller"].last["returned"]
    fake.fail_on = set()
    assert await lobby.choose(seats["teller"], "beep") == {"result": "delivered"}


async def test_nobody_hears_the_computer_voice_of_their_own_words(lobby, talk):
    _, _, seats = talk
    await say(lobby, seats, "teller", typed="ठीक है")
    with pytest.raises(Refused):
        await lobby.voice(seats["teller"], 1)


def test_live_talk_can_be_switched_off(fake, store, settings, story):
    off = Lobby(fake, store, Settings(data_dir=settings.data_dir, room_codes=frozenset({CODE}), live_talk=False))
    with pytest.raises(Refused):
        off.open_both("ta-IN", "hi-IN")
    with pytest.raises(Refused):
        available(off, story)


def test_only_so_many_practice_talks_are_open_at_once(lobby, clock):
    for _ in range(MAX_BOTH):
        lobby.open_both("ta-IN", "hi-IN")
    with pytest.raises(Refused):
        lobby.open_both("ta-IN", "hi-IN")
    pass_time(lobby, clock, 31)  # nobody opened them
    lobby.open_both("ta-IN", "hi-IN")


@pytest.mark.parametrize("languages", [("fr-FR", "hi-IN"), ("ta-IN", ""), (None, "ta-IN")])
def test_both_sides_need_languages_we_have(lobby, languages):
    with pytest.raises(Refused):
        lobby.open_both(*languages)


# ---------- paying

class Purse(list):
    def __call__(self, letters=None):
        self.append(letters)


async def test_only_work_that_really_happens_is_paid_for(lobby, fake, talk, monkeypatch):
    sessions, _, seats = talk
    paid = Purse()
    sessions["seeker"].message({"type": "hold"})
    await lobby.speak(seats["teller"], typed="ठीक है", pay=paid)
    assert paid == []  # it wasn't their turn
    sessions["seeker"].message({"type": "release"})
    await lobby.speak(seats["teller"], typed="ठीक है", pay=paid)
    assert len(paid) == 1
    with pytest.raises(Refused):
        await lobby.voice(seats["teller"], 1, pay=paid)  # their own words
    slowly(fake, monkeypatch, "speak")
    await asyncio.gather(*(lobby.voice(seats["seeker"], 1, pay=paid) for _ in range(3)))
    assert paid[1:] == [len("[ta-IN] ठीक है")]


async def test_a_turn_that_cannot_be_paid_for_is_given_up(lobby, fake, talk):
    _, inboxes, seats = talk

    def broke(letters=None):
        raise RuntimeError("limit")

    with pytest.raises(RuntimeError):
        await lobby.speak(seats["teller"], typed="ठीक है", pay=broke)
    assert fake.calls == [] and inboxes["seeker"].last["turn"] is None


def test_typing_stops_showing_once_it_arrives(lobby, talk):
    sessions, inboxes, seats = talk
    sessions["teller"].message({"type": "typing"})
    asyncio.run(say(lobby, seats, "teller", typed="ठीक है"))
    assert not inboxes["seeker"].last["other"]["typing"]


# ---------- someone who chose another voice

async def test_their_own_voice_never_reaches_the_other_person(lobby, store, fake):
    story = add(store, other_voice=True)
    teller, teller_inbox = available(lobby, story)
    _, seeker_inbox = ask(lobby, story)
    teller.message({"type": "accept"})
    seats = {"seeker": seeker_inbox.last["seat"], "teller": teller_inbox.last["seat"]}
    inbox = Inbox()
    for role, seat in seats.items():
        lobby.join({"as": "seat", "seat": seat}, inbox if role == "seeker" else Inbox())
    assert await lobby.speak(seats["teller"], wav=wav()) == {"result": "delivered"}
    [turn] = inbox.last["turns"]
    assert turn["typed"] and not turn["audio"]  # the page then offers a computer voice instead
    with pytest.raises(Refused):
        lobby.audio(seats["seeker"], turn["id"])
    assert await lobby.voice(seats["seeker"], turn["id"])

    fake.scores = rough_if("नमस्ते")
    fake.json = {"word_indexes": [0], "kinder": "दोस्त"}
    assert await lobby.speak(seats["teller"], wav=wav()) == {"result": "returned"}
    [kept] = lobby.talks()[0].returned.values()
    assert kept[1] == b""
    await lobby.choose(seats["teller"], "beep")
    assert not inbox.last["turns"][-1]["audio"]

    fake.scores = FINE
    await lobby.speak(seats["seeker"], wav=wav())  # the other person still speaks in their own voice
    assert lobby.audio(seats["teller"], inbox.last["turns"][-1]["id"])


async def test_a_phone_that_was_away_still_learns_that_help_was_needed(lobby, fake, talk):
    sessions, inboxes, seats = talk
    assert inboxes["teller"].last["help"] == 0
    sessions["teller"].close()
    fake.yes = 0.9
    await say(lobby, seats, "seeker")
    back = Inbox()
    lobby.join({"as": "seat", "seat": seats["teller"]}, back)
    assert back.last["help"] == 1
