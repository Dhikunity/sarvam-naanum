import pytest

from naanum.live import Room


@pytest.fixture
def room():
    return Room(0)


def test_only_the_first_person_gets_the_turn(room):
    assert room.take_turn("teller", 0) and not room.take_turn("seeker", 0)
    assert room.take_turn("teller", 1)  # still theirs
    room.release_turn("seeker")  # not theirs to give up
    assert room.turn == "teller"
    room.release_turn("teller")
    assert room.take_turn("seeker", 2)


def test_a_turn_being_checked_cannot_be_used_twice(room):
    room.take_turn("teller", 0)
    room.start_check("teller")
    assert not room.take_turn("teller", 1)


def test_reminder_at_8_and_end_at_10(room):
    assert room.tick(479) is None
    assert room.tick(480) == "reminder" and room.tick(481) is None
    assert room.tick(600) == "ended" and room.ended == "time" and room.tick(601) is None


def test_lost_connection_ends_after_30s(room):
    room.disconnect("seeker", 0)
    room.tick(29)
    assert room.ended is None
    room.tick(30)
    assert room.ended == "lost"


def test_reconnecting_in_time_continues(room):
    room.disconnect("seeker", 0)
    room.reconnect("seeker")
    room.tick(60)
    assert room.ended is None and room.here("seeker")


def test_a_lost_speaker_gives_up_the_turn(room):
    room.take_turn("seeker", 0)
    room.disconnect("seeker", 1)
    assert room.turn is None and not room.here("seeker")


def test_a_turn_that_was_already_sent_survives_a_lost_connection(room):
    room.take_turn("seeker", 0)
    room.start_check("seeker")
    room.disconnect("seeker", 1)
    assert room.turn == "seeker"


def test_a_turn_expires_after_30s_of_holding_and_5s_of_upload(room):
    room.take_turn("seeker", 0)
    room.tick(34)
    assert room.turn == "seeker"
    room.tick(35)
    assert room.turn is None


def test_checking_does_not_expire(room):
    room.take_turn("seeker", 0)
    room.start_check("seeker")
    room.tick(59)
    assert room.turn == "seeker"


def test_second_danger_in_the_room_ends_it(room):
    room.flag_danger()
    assert room.ended is None
    room.flag_danger()
    assert room.ended == "help"


def test_second_hate_from_the_same_person_ends_it(room):
    room.flag_hate("seeker"), room.flag_hate("teller")
    assert room.ended is None
    room.flag_hate("seeker")
    assert room.ended == "hate"


def test_nothing_happens_after_the_end(room):
    room.take_turn("seeker", 0)
    room.end("left")
    room.end("time")
    assert room.ended == "left" and room.turn is None and not room.take_turn("teller", 1)


def test_an_upload_that_arrives_late_still_counts_if_nobody_else_spoke(room):
    room.take_turn("seeker", 0)
    room.tick(35)
    assert room.take_turn("seeker", 36)
    room.release_turn("seeker")
    room.take_turn("seeker", 40), room.tick(75), room.take_turn("teller", 76)
    assert not room.take_turn("seeker", 77)
