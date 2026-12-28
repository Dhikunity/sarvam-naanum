"""A photo of a letter: read, checked for danger, and put in one plain sentence. Naanum keeps none of it."""

import httpx
import pytest

from naanum.letters import pieces
from naanum.sarvam import Sarvam, SarvamError

JPEG = b"\xff\xd8\xff\xe0 a photo"
NOTICE = "LEGAL NOTICE\nTo: Mr. A. Kumar, 12 Lake Road\nVacate the house on or before 25 January 2027. The deposit of Rs. 50,000 will be returned."
ABOUT = "I got a notice asking me to leave my rented home."


@pytest.fixture(autouse=True)
def letter(fake):
    fake.page, fake.json = NOTICE, {"readable": True, "about": ABOUT, "facts": ["25 January 2027", "Rs. 50,000"]}


def show(api, photo=JPEG, **changes):
    return api.post("/api/letter", files={"photo": ("letter.jpg", photo, "image/jpeg")}, data={"lang": "en-IN"} | changes)


def test_a_letter_becomes_one_plain_sentence_with_its_dates_and_amounts(api):
    assert show(api).json() == {"result": "letter", "about": ABOUT, "facts": ["25 January 2027", "Rs. 50,000"],
                                "words": NOTICE, "written": "en-IN"}


def test_it_is_explained_in_the_readers_language(api, fake):
    assert show(api, lang="ta-IN").json()["about"] == f"[ta-IN] {ABOUT}"
    assert ("read_page", (JPEG, "image/jpeg")) in fake.calls


@pytest.mark.parametrize("page,named,reader,language", [
    (NOTICE, "en-IN", "ta-IN", "en-IN"), (NOTICE, None, "ta-IN", "en-IN"), (NOTICE, "en-IN", "ne-IN", "en-IN"),
    ("घर रिकामे करावे ही विनंती", "mr-IN", "ta-IN", "mr-IN"), ("मकान खाली कर दें", "hi-IN", "mr-IN", "hi-IN"),
    ("مکان خالی کر دیں", None, "en-IN", "ur-IN"),  # Sarvam names eleven languages. The script tells the rest
    ("घर खाली गर्नुपर्नेछ", "hi-IN", "ne-IN", "ne-IN"),  # and a language it can't name is taken from the reader
    ("ఇది ఒక నోటీసు", "xx", "en-IN", "te-IN"),
])
def test_nobody_has_to_say_which_language_the_letter_is_in(api, fake, page, named, reader, language):
    fake.page, fake.named = page, named
    assert show(api, lang=reader).json()["written"] == language


def test_a_letter_whose_language_cannot_be_checked_goes_no_further(api, fake):
    fake.fail_on = {"language_of"}
    assert show(api).json()["code"] == "unavailable" and "complete_json" not in fake.called()


def test_only_dates_and_amounts_that_are_really_in_the_letter_are_shown(api, fake):
    fake.json["facts"] = ["25  January\n2027", "26 January 2027", "Rs. 5,00,000", "", 7, "50,000", "x" * 81]
    assert show(api).json()["facts"] == ["25 January 2027", "50,000"]


@pytest.mark.parametrize("about,shown", [("I must pay Rs. 50,000 by 25 January 2027.", True), ("I must pay Rs. 5,00,000.", False),
                                         ("I must call 99999.", False), ("I must leave by २५ January.", True)])
def test_a_number_that_is_not_in_the_letter_is_never_shown(api, fake, about, shown):
    fake.json["about"] = about
    assert (show(api).json().get("about") == about) is shown


def test_danger_in_the_letter_shows_help_and_goes_no_further(api, fake):
    fake.yes = 0.9
    assert show(api).json() == {"result": "help"} and "complete_json" not in fake.called()
    assert show(api, safe_once="true").json()["result"] == "letter"


def test_in_the_languages_tested_least_the_whole_letter_is_also_checked_in_english(api, fake):
    """The original words alone can hide danger there, and the translator takes only 1,000 letters at once."""
    fake.page = "ఇది ఒక నోటీసు. " * 100 + "చివరి మాట"

    async def judge(text, _):
        return 0.9 if text.startswith("[en-IN]") and "చివరి మాట" in text else 0.0
    fake.yes_probability = judge
    assert show(api).json() == {"result": "help"} and "complete_json" not in fake.called()
    sent = [args[0] for name, args in fake.calls if name == "translate"]
    assert len(sent) == 2 and max(map(len, sent)) <= 1000 and " ".join(sent).split() == fake.page.split()
    assert show(api, safe_once="true").json()["result"] == "letter"


def test_when_the_english_cannot_be_made_the_letter_goes_no_further(api, fake):
    fake.page, fake.fail_on = "ఇది ఒక నోటీసు", {"translate"}
    assert show(api).json()["code"] == "unavailable" and "complete_json" not in fake.called()


@pytest.mark.parametrize("words", ["a" * 2500, "word " * 500, "line\n" * 500, "short", "అ" * 1001])
def test_pieces_are_short_enough_and_lose_nothing(words):
    cut = pieces(words)
    assert all(0 < len(piece) <= 1000 for piece in cut)
    assert "".join("".join(cut).split()) == "".join(words.split())


def test_when_danger_cannot_be_checked_nothing_is_shown(api, fake):
    fake.fail_on = {"yes_probability"}
    reply = show(api)
    assert reply.json()["code"] == "unavailable" and NOTICE not in reply.text


@pytest.mark.parametrize("answer", [{}, {"readable": False, "about": "x", "facts": []}, {"readable": True, "about": " ", "facts": []},
                                    {"readable": True, "about": None, "facts": []}])
def test_a_photo_that_makes_no_sense_is_not_explained(api, fake, answer):
    fake.json = answer
    assert show(api).json()["code"] == "unreadable"


def test_a_photo_without_words_is_not_sent_on(api, fake):
    fake.page = " "
    assert show(api).json()["code"] == "unreadable" and "complete_json" not in fake.called()


@pytest.mark.parametrize("photo", [b"", b"%PDF-1.7", b"GIF89a", b"<svg>"])
def test_only_photos_are_read(api, fake, photo):
    """A PDF could have twenty pages, and each one costs."""
    assert show(api, photo).json()["code"] == "unreadable" and fake.calls == []


def test_an_unknown_language_is_refused_before_paying(api, fake):
    assert show(api, lang="xx").json()["code"] == "language" and fake.calls == []


def test_a_png_is_a_photo_too(api, fake):
    show(api, b"\x89PNG\r\n\x1a\n rest")
    assert fake.calls[0][1][1] == "image/png"


def test_a_very_long_letter_is_cut_and_the_explanation_stays_short(api, fake):
    fake.page, fake.json["about"] = "a" * 9000, "b" * 900
    shown = show(api).json()
    assert len(shown["words"]) == 4000 and len(shown["about"]) <= 300
    assert all(len(args[0]) <= 4000 for name, args in fake.calls if name == "yes_probability")


def test_a_long_explanation_ends_at_a_whole_word(api, fake):
    fake.json["about"] = "I got a notice about " + "something " * 40
    about = show(api).json()["about"]
    assert about.endswith("something…") and len(about) <= 300


def test_naanum_keeps_nothing_of_the_letter(api, settings, conn):
    before = sorted(settings.data_dir.rglob("*"))
    assert show(api).json()["result"] == "letter"
    conn.commit()
    kept = b"".join(path.read_bytes() for path in settings.data_dir.rglob("*") if path.is_file())
    assert sorted(settings.data_dir.rglob("*")) == before and b"Kumar" not in kept and b"rented" not in kept


def test_a_failed_reading_says_so(api, fake):
    fake.fail_on = {"read_page"}
    assert show(api).json()["code"] == "unavailable"


# ---------- Document AI

def pages(*texts):
    return {"documents": [{"pages": [{"blocks": [{"text": text, "reading_order": i} for i, text in enumerate(texts)]}]}]}


def document_ai(statuses, results=None, sent=None, job="job-1"):
    left = list(statuses)

    def reply(request):
        (sent if sent is not None else []).append(request)
        if request.method == "POST":
            return httpx.Response(201, json={"job_id": job, "status": "pending"})
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"status": left.pop(0) if len(left) > 1 else left[0]})
        return httpx.Response(200, json=results or pages("one", "two"))

    return Sarvam("key", transport=httpx.MockTransport(reply), retry_waits=(0, 0), poll_wait=0)


async def test_a_page_is_sent_waited_for_and_read_in_order():
    sent = []
    mixed = {"documents": [{"pages": [{"blocks": [{"text": "second", "reading_order": 2}, {"text": "first", "reading_order": 1}]}]}]}
    assert await document_ai(["pending", "running", "completed"], mixed, sent).read_page(JPEG, "image/jpeg") == "first\nsecond"
    assert [r.url.path.split("/")[-1] for r in sent] == ["parse", "status", "status", "status", "results"]
    assert b'name="language"' not in sent[0].content and {r.url.host for r in sent} == {"api.sarvam.ai"}  # the key goes nowhere else


@pytest.mark.parametrize("status", ["failed", "rejected"])
async def test_a_page_that_fails_is_an_error(status):
    with pytest.raises(SarvamError):
        await document_ai([status]).read_page(JPEG, "image/jpeg")


async def test_a_page_is_not_waited_for_for_ever(monkeypatch):
    monkeypatch.setattr("naanum.sarvam.PAGE_SECONDS", 0.05)
    with pytest.raises(SarvamError):
        await document_ai(["running"]).read_page(JPEG, "image/jpeg")


@pytest.mark.parametrize("job", ["../../voices", None, "a/b", ""])
async def test_a_strange_job_name_is_never_put_in_an_address(job):
    sent = []
    with pytest.raises(SarvamError):
        await document_ai(["completed"], sent=sent, job=job).read_page(JPEG, "image/jpeg")
    assert len(sent) == 1


async def test_a_table_is_read_as_plain_words():
    table = "<table>\n  <tr>\n    <td>Rent &amp; water</td>\n    <td>Rs. 500</td>\n  </tr>\n  <tr><td>If a < b</td></tr>\n</table>"
    assert await document_ai(["completed"], pages("Bill", table)).read_page(JPEG, "image/jpeg") == "Bill\nRent & water Rs. 500\nIf a < b"


@pytest.mark.parametrize("results", [{"documents": []}, {"documents": [{"pages": []}]}])
async def test_an_empty_page_has_no_words(results):
    assert await document_ai(["completed"], results).read_page(JPEG, "image/jpeg") == ""


@pytest.mark.parametrize("answer,language", [({"language_code": "mr-IN", "script_code": "Deva"}, "mr-IN"), ({"language_code": None}, None), ({}, None)])
async def test_sarvam_names_the_language_of_a_text(answer, language):
    sent = []

    def reply(request):
        sent.append(request)
        return httpx.Response(200, json=answer)
    client = Sarvam("key", transport=httpx.MockTransport(reply))
    assert await client.language_of("x" * 3000) == language
    assert sent[0].url.path == "/text-lid" and sent[0].content.count(b"x") == 1000  # the most it takes
