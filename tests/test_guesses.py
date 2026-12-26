from naanum.web.limits import Guesses


def test_ten_wrong_guesses_stop_one_network_for_a_quarter_of_an_hour():
    now = [0.0]
    guesses = Guesses(clock=lambda: now[0])
    for _ in range(10):
        assert guesses.allowed("a")
        guesses.wrong("a")
    assert not guesses.allowed("a") and guesses.allowed("b")
    now[0] = 15 * 60 + 1
    assert guesses.allowed("a")


def test_guesses_from_everywhere_do_not_fill_the_memory():
    now = [0.0]
    guesses = Guesses(clock=lambda: now[0])
    for n in range(500):
        guesses.wrong(str(n))
    now[0] = 15 * 60 + 1
    guesses.wrong("new")
    assert len(guesses._wrong) == 1
