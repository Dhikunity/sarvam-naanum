from naanum.web.lines import MOST, Line


def test_only_the_newest_state_waits_because_it_says_everything():
    line = Line()
    for message in ({"type": "state", "left": 9}, {"type": "reminder"}, {"type": "state", "left": 8}):
        line.send(message)
    assert [(one["n"], one["message"]) for one in line.waiting()] == [(2, {"type": "reminder"}), (3, {"type": "state", "left": 8})]


def test_a_page_that_never_reads_cannot_fill_the_memory():
    line = Line()
    for _ in range(MOST * 3):
        line.send({"type": "request"})
    assert len(line.waiting()) <= MOST
    assert line.waiting()[0]["message"] == {"type": "dropped"}, "so a page that comes back starts again"
