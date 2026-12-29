import re
from pathlib import Path
from typing import get_args

import pytest

from naanum.stories import Theme
from tests.helpers import add


def test_home_page_and_everything_it_loads(api):
    page = api.get("/")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    links = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
    assert links and all(api.get(link).status_code == 200 for link in links)


def test_pages_load_nothing_from_other_companies(api):
    page = api.get("/")
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["referrer-policy"] == "no-referrer"
    static = Path("naanum/static")
    ours = [f for f in static.iterdir() if f.is_file() and f.suffix not in (".bin", ".webp", ".mp3")]  # numbers, pictures and the sound of the tour
    assert not [f.name for f in ours if re.search(r"https?://(?!www\.w3\.org)", f.read_text())]
    # GSAP is served from here too. The only addresses in it are the ones in its licence note and its help messages.
    assert set(re.findall(r"https?://([\w.]+)", (static / "vendor" / "gsap.min.js").read_text())) <= {"gsap.com", "www.w3.org"}


def test_help_is_in_the_page_without_any_script(api):
    assert 'href="tel:14416"' in api.get("/").text


def test_example_prompt_is_free_and_puts_real_people_first(api, fake, store):
    sample = add(store, is_sample=True, consent_at=None)
    real = add(store)
    add(store, theme="job")
    body = api.get("/api/themes/exam?lang=ta-IN").json()
    assert (body["result"], [voice["id"] for voice in body["voices"]]) == ("found", [real.id, sample.id])
    assert body["voices"][0]["clip"]["caption"]["text"] == "அந்த ஆள்" and fake.calls == []


def test_example_prompt_without_a_story(api, story):
    assert api.get("/api/themes/money?lang=ta-IN").json() == {"result": "none"}
    assert api.get("/api/themes/secret?lang=ta-IN").status_code == 422


def test_captions_can_be_read_in_another_language(api, store, story):
    clip = store.clips(story.id)[1]
    assert api.get(f"/api/clips/{clip.id}?lang=en-IN").json()["caption"]["text"] == "That man"
    store.remove(story.id)
    assert api.get(f"/api/clips/{clip.id}?lang=en-IN").json()["code"] == "gone"


@pytest.mark.parametrize("theme", ["legal", "motivation", "abroad"])
def test_every_new_example_finds_its_own_story_and_names_its_theme(api, store, theme):
    told = add(store, theme=theme)
    body = api.get(f"/api/themes/{theme}?lang=en-IN").json()
    assert (body["voices"][0]["id"], body["voices"][0]["theme"]) == (told.id, theme)


def test_the_three_pages_and_the_server_know_the_same_themes():
    static = Path("naanum/static")


    def offered(page):
        lists = [part.split("</select>")[0] for part in (static / page).read_text().split('name="theme"')[1:]]
        [found] = {frozenset(re.findall(r'<option value="(\w+)"', part)) for part in lists}
        return found
    chips = set(re.findall(r'data-theme="(\w+)"', (static / "index.html").read_text()))
    assert chips | {"other"} == offered("teller.html") == offered("admin.html") == set(get_args(Theme))


def test_an_example_brings_in_someone_who_speaks_another_language(api, store):
    tamil, hindi = (add(store, theme="abroad", language=language) for language in ("ta-IN", "hi-IN"))
    chosen = lambda lang: api.get(f"/api/themes/abroad?lang={lang}").json()["voices"][0]["id"]
    assert (chosen("ta-IN"), chosen("hi-IN")) == (hindi.id, tamil.id)


def test_a_real_person_still_comes_before_a_sample_in_another_language(api, store):
    add(store, theme="abroad", language="hi-IN", is_sample=True)
    real = add(store, theme="abroad", language="ta-IN", is_sample=False)
    assert api.get("/api/themes/abroad?lang=ta-IN").json()["voices"][0]["id"] == real.id


def test_a_wrong_address_gets_a_page_with_a_way_home(api):
    lost = api.get("/nothing-here")
    assert lost.status_code == 404 and "text/html" in lost.headers["content-type"] and 'href="/"' in lost.text
    assert "text/html" not in api.get("/api/nothing-here").headers["content-type"]
