"""Walks through the whole app like a person with a phone, and says what doesn't work. Uses the practice server, so it costs nothing.

Run: uv run --with playwright python -m checks.walk            every walk
     uv run --with playwright python -m checks.walk back menu  only these
Needs Google Chrome.
"""

import asyncio
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

PORT = 8772
HOME = f"http://localhost:{PORT}"
PHONE = {"viewport": {"width": 390, "height": 760}, "has_touch": True, "is_mobile": True, "device_scale_factor": 2}
LOG = Path(tempfile.gettempdir()) / f"naanum-walk-{PORT}.txt"
WALKS = {}


def walk(run):
    WALKS[run.__name__] = run
    return run


class Phone:
    """One person with one phone. `see` notes what should be true."""

    def __init__(self, name, context, page):
        self.name, self.context, self.page, self.good, self.bad = name, context, page, 0, []
        page.set_default_timeout(6000)
        page.on("pageerror", lambda error: self.bad.append(f"script error: {str(error)[:200]}"))

    def see(self, true, what, found=""):
        if true:
            self.good += 1
        else:
            self.bad.append(f"{what}{f'  (found: {str(found)[:160]})' if found != '' else ''}")

    async def open(self, path="/", ready=900):
        await self.page.goto("about:blank")  # the same address again would only refresh what is there
        await self.page.goto(HOME + path)
        await self.page.wait_for_timeout(ready)

    async def tap(self, what, wait=450):
        target = self.page.locator(what).locator("visible=true").first
        await target.scroll_into_view_if_needed()
        await target.tap()
        await self.page.wait_for_timeout(wait)

    async def back(self, wait=700):
        await self.page.go_back(wait_until="commit")
        await self.page.wait_for_timeout(wait)

    async def screen(self):
        return await self.page.evaluate("document.querySelector('[data-screen]:not([hidden])')?.dataset.screen + '@' + location.pathname")

    async def on(self, screen, path, what):
        for _ in range(20):
            found = await self.screen()
            if found == f"{screen}@{path}":
                break
            await self.page.wait_for_timeout(100)
        self.see(found == f"{screen}@{path}", what, found)

    async def until(self, true, seconds=12):
        """The page allows no code from outside, so this asks again and again."""
        for _ in range(int(seconds * 10)):
            if await self.page.evaluate(true):
                await self.page.wait_for_timeout(300)
                return True
            await self.page.wait_for_timeout(100)
        return False

    async def tab(self, name):
        await self.tap(f'[data-tab="{name}"]')

    async def scrolled(self):
        return await self.page.evaluate("Math.max(scrollY, document.querySelector('main').scrollTop)")

    async def text(self, what="body"):
        return await self.page.locator(what).first.inner_text()

    async def find(self, words):
        await self.tab("find")
        await self.page.locator("#home-speaker textarea").fill(words)
        await self.tap("#home-speaker .main", 300)
        await self.until("document.querySelector('[data-screen=\"find\"]').hidden")


SCREENS = {"feed": "home", "find": "find", "timeline": "timeline", "settings": "settings"}


@walk
async def tabs(me):
    await me.open()
    for name in ("find", "timeline", "settings", "feed"):
        await me.tab(name)
        await me.on(SCREENS[name], "/", f"the {name} icon opens its screen")
        now = await me.page.locator(".tabs [aria-current]").get_attribute("data-tab")
        me.see(now == name, f"the {name} icon is marked as the one we are on", now)
    for screen in ("settings", "timeline", "find", "home"):
        await me.back()
        await me.on(screen, "/", f"back goes through the screens, to {screen}")
    await me.page.go_forward()
    await me.on("find", "/", "forward works")


@walk
async def tour(me):
    """The first visit, on a phone that has never been here."""
    context = await me.context.browser.new_context(**PHONE, permissions=["microphone"])
    new = Phone("new", context, await context.new_page())
    await new.open()
    await new.on("tour-hear", "/", "a new phone starts with the tour")
    new.see(not await new.page.locator(".tabs").is_visible(), "nothing else is in the way")
    await new.tap("#get-help")
    await new.on("help", "/", "help is one tap away in the tour")
    await new.tap("#help-back")
    await new.on("tour-hear", "/", "and leads back into it")
    await new.tap("#tour-play", 300)
    new.see(await new.page.locator("#tour-words").get_attribute("lang") == "ml", "the words begin in the language that is spoken")
    new.see(await new.until("document.querySelector('#tour-words').lang === 'en'"), "and become the reader's own while it plays")
    await new.tap('#tour-languages [lang="ta"]')
    new.see(await new.page.locator("#tour-words").get_attribute("lang") == "ta", "any of the languages can be picked")
    await new.tap('[data-tour="tour-naanum"]')
    await new.on("tour-naanum", "/", "next goes on")
    await new.tap("#tour-say")
    new.see("me too" in await new.text("#tour-said"), "saying Naanum tells what it means")
    await new.page.reload()
    await new.page.wait_for_timeout(700)
    await new.on("tour-naanum", "/", "refresh stays in the tour")
    await new.back()
    await new.on("tour-hear", "/", "back goes one screen back")
    await new.tap('[data-tour="tour-naanum"]')
    await new.tap('[data-tour="tour-name"]')
    first = await new.page.locator("#tour-nickname").input_value()
    await new.tap("#tour-another")
    second = await new.page.locator("#tour-nickname").input_value()
    new.see(first and second and first != second, "another playful name is suggested", f"{first}, {second}")
    await new.page.locator("#tour-nickname").fill("Turbo Laddu")
    await new.tap('[data-tour="tour-speak"]')
    new.see("Turbo Laddu" in await new.text("#tour-turn"), "the last screen says their name")
    await new.tap("#tour-speak", 1500)
    await new.on("answer", "/tell", "and opens the page to speak")
    new.see("smile" in await new.text("#prompt"), "with the question it asked")
    await new.tap("#answer-speaker .swap")
    await new.page.locator("#answer-speaker textarea").fill("My dog danced to my song.")
    await new.tap("#answer-speaker .main", 700)
    new.see(await new.page.locator("[name=nickname]").input_value() == "Turbo Laddu", "their name is already filled in")
    for name in ("adult", "consent"):
        await new.page.locator(f"[name={name}]").check()
    await new.tap("#agree-go", 300)
    await new.until("!document.querySelector('[data-screen=story]').hidden")
    own = await new.text("#snap-words")
    new.see("danced" in own and await new.page.locator("#snap .play").is_visible(), "one card has their words and plays them", own)
    new.see(await new.page.locator("#snap-tongues button").count() >= 3, "with a tap for each language")
    await new.tap("#snap-tongues button:nth-child(2)")
    new.see(await new.text("#snap-words") != own and await new.text("#snap-note"), "and a tap shows the translation, labelled as automatic", await new.text("#snap-words"))
    new.see(not await new.page.locator("#notices").is_visible() and not await new.page.locator("#answers").is_visible(), "nothing else to read")
    new.see(await new.page.locator("#alike-list a").count() > 0 and await new.page.locator("#alike-list .sampled").count() > 0, "others are faces, and samples say so")
    await new.back(2000)
    await new.on("home", "/", "back leads to the feed, not into the tour")
    await new.tab("timeline")
    new.see("Turbo Laddu" in await new.text(".profile"), "their name is on their own page")
    await new.open()
    await new.on("home", "/", "the tour is shown once")
    await new.tab("settings")
    new.see(await new.page.locator("#settings-name").input_value() == "Turbo Laddu", "the name can be changed in settings")
    await new.page.locator("#settings-name").fill("Cosmic Chai")
    await new.tap("#tour-again")
    await new.on("tour-hear", "/", "the tour can be watched again")
    await new.tap('[data-tour="tour-naanum"]')
    await new.tap('[data-tour="tour-name"]')
    await new.tap('[data-screen="tour-name"] .tour-leave', 900)
    await new.on("settings", "/", "skip returns to where it was opened")
    new.see(await new.page.locator("#settings-name").input_value() == "Cosmic Chai", "and the new name is kept")
    await context.close()
    for step in range(4):  # skip works on each of them
        context = await me.context.browser.new_context(**PHONE)
        one = Phone("one", context, await context.new_page())
        await one.open("/", 600)
        for name in ("tour-naanum", "tour-name", "tour-speak")[:step]:
            await one.tap(f'[data-tour="{name}"]', 250)
        await one.tap(".tour-leave", 900)
        await one.on("home", "/", f"skip on screen {step + 1} opens the feed")
        new.good += one.good
        new.bad += one.bad
        await context.close()
    context = await me.context.browser.new_context(**PHONE)
    one = Phone("one", context, await context.new_page())
    await one.open("/?q=smile")
    await one.on("home", "/", "a link someone sent comes before the tour")
    me.good += new.good + one.good
    me.bad += new.bad + one.bad
    await context.close()


@walk
async def refresh(me):
    for name in ("find", "timeline", "settings"):
        await me.open()
        await me.tab(name)
        await me.page.reload()
        await me.page.wait_for_timeout(800)
        await me.on(SCREENS[name], "/", f"pulling down to refresh stays on {name}")
    await me.open()
    await me.tap('#feed [data-do="responded"]', 900)
    name = await me.text("#story-title")
    await me.page.reload()
    await me.page.wait_for_timeout(1200)
    await me.on("story", "/", "refresh stays on the voice")
    me.see(await me.text("#story-title") == name, "refresh shows the same voice", await me.text("#story-title"))


@walk
async def places(me):
    await me.open()
    third = me.page.locator('#feed .post [data-do="responded"]').nth(3)
    await third.scroll_into_view_if_needed()
    await me.page.wait_for_timeout(300)
    before = await me.scrolled()
    await third.tap()
    await me.page.wait_for_timeout(900)
    await me.on("story", "/", "the reply icon opens the voice")
    await me.tap("#go-back", 900)
    await me.on("home", "/", "the arrow goes back to the feed")
    after = await me.scrolled()
    me.see(before > 100 and abs(after - before) < 60, "back returns to the same place in the feed", f"{before} then {after}")


@walk
async def pages(me):
    """Back from another page returns to the screen someone left."""
    for name in ("find", "timeline"):
        await me.open()
        await me.tab(name)
        await me.page.evaluate("document.querySelector('#speak-out').dispatchEvent(new Event('x')); location.assign('/tell?q=open&write=1')")
        await me.page.wait_for_timeout(1000)
        await me.on("answer", "/tell", "speaking opens the page to share")
        await me.back(1200)
        await me.on(SCREENS[name], "/", f"back from sharing returns to {name}")
    await me.open()
    await me.tap('#feed [data-do="responded"]', 900)
    name = await me.text("#story-title")
    await me.page.evaluate("location.assign('/tell?q=open&write=1')")
    await me.page.wait_for_timeout(1000)
    await me.back(1500)
    await me.on("story", "/", "back from responding returns to the voice")
    me.see(await me.text("#story-title") == name, "and it is the same voice", await me.text("#story-title"))


@walk
async def signs(me):
    await me.open()
    await me.tap(".to-signs", 1500)
    await me.on("sign", "/sign", "the hands icon opens signing")
    me.see(await me.until("document.querySelector('.sign-words .now')"), "the person signs an example without being asked")
    me.see(await me.page.locator(".tabs:visible").count() == 1, "the signing page has the icons at the bottom")
    me.see(await me.page.locator(".back:visible").count() == 1, "the signing page has a back arrow")
    button, icons = [await me.page.locator(one).bounding_box() for one in ("#speak .compose", ".tabs")]
    me.see(button["y"] + button["height"] <= icons["y"], "the bar is above the icons", f"{button} {icons}")
    await me.tap("#get-help")
    await me.on("help", "/sign", "help opens on the signing page")
    await me.back()
    await me.on("sign", "/sign", "back from help returns to signing")
    await me.tap("#get-help")
    await me.tap("#help-back")
    await me.on("sign", "/sign", "the go back button in help returns to signing")
    await me.back()
    await me.on("home", "/", "back from signing returns to the feed")
    await me.tap(".sign-strip", 1200)
    await me.on("sign", "/sign", "the strip at the top of the feed opens signing too")
    await me.back()
    await me.on("home", "/", "and back returns to the feed")


@walk
async def voices(me):
    """From a voice to the one it responds to, and back."""
    await me.open()
    outer = await me.page.evaluate("fetch('/api/voices?lang=en-IN').then(r=>r.json()).then(v=>v.voices.find(one=>one.responded>0).id)")
    await me.open(f"/?voice={outer}", 1200)
    first = await me.text("#story-title")
    me.see(await me.page.locator("#responses .post").count() > 0, "a voice shows the responses to it")
    inner = await me.page.evaluate("id=>fetch('/api/stories/'+id+'?lang=en-IN').then(r=>r.json()).then(s=>s.responses[0].id)", outer)
    await me.open(f"/?voice={inner}", 1200)
    await me.on("story", "/", "a link to a response opens it")
    second = await me.text("#story-title")
    await me.tap("#story-to", 900)
    me.see(await me.text("#story-title") == first, "it leads to the voice it responds to", await me.text("#story-title"))
    await me.back(1200)
    await me.on("story", "/", "back from there stays on a voice")
    me.see(await me.text("#story-title") == second, "back returns to the response", await me.text("#story-title"))
    await me.back(1000)
    await me.on("home", "/", "and back again to the feed")


@walk
async def menu(me):
    await me.open()
    await me.tap('#feed [data-do="responded"]', 900)
    opened = "document.querySelector('.menu').open"
    await me.tap(".menu summary")
    me.see(await me.page.evaluate(opened), "the three dots open")
    box = await me.page.locator(".menu > div").bounding_box()
    me.see(box["x"] >= 0 and box["x"] + box["width"] <= 390 and box["y"] + box["height"] <= 760, "the menu is inside the screen", box)
    await me.page.locator("#story-title").tap()
    await me.page.wait_for_timeout(200)
    me.see(not await me.page.evaluate(opened), "a tap elsewhere closes the menu")
    await me.page.evaluate("document.querySelector('.menu').open = true")
    await me.page.keyboard.press("Escape")
    me.see(not await me.page.evaluate(opened), "Escape closes the menu")
    await me.page.evaluate("document.querySelector('.menu').open = true")
    await me.tap('.menu [data-do="saved"]', 700)
    me.see(await me.page.locator('.menu [data-do="saved"]').get_attribute("aria-pressed") == "true", "save works")
    me.see(not await me.page.evaluate(opened), "choosing something closes the menu")
    await me.page.evaluate("document.querySelector('.menu').open = true")
    await me.tap('.menu [data-do="reposted"]', 700)
    await me.back()
    await me.tab("timeline")
    await me.page.wait_for_timeout(700)
    me.see(await me.page.locator("#saved .post").count() == 1, "a saved voice is in the timeline")
    me.see(await me.page.locator("#reposted .post").count() == 1, "a reposted voice is in the timeline")
    await me.page.locator("#saved .post [data-do='responded']").tap()
    await me.page.wait_for_timeout(900)
    await me.on("story", "/", "a saved voice opens")
    me.see(not await me.page.evaluate(opened), "the menu starts closed on the next voice")
    await me.back()
    await me.on("timeline", "/", "back returns to the timeline")


@walk
async def helping(me):
    await me.open()
    for name in ("find", "timeline", "settings", "feed"):
        await me.tab(name)
        await me.tap("#get-help")
        await me.on("help", "/", f"help opens from {name}")
        calls = await me.page.evaluate("[...document.querySelectorAll('[data-screen=help] a')].map(a=>a.href).join()")
        me.see("tel:14416" in calls and "tel:112" in calls, "help has both numbers", calls)
        await me.tap("#help-back")
        await me.on(SCREENS[name], "/", f"go back returns to {name}")
    await me.tab("settings")
    await me.tap("#settings-help")
    await me.on("help", "/", "help in settings opens")
    await me.page.reload()
    await me.page.wait_for_timeout(700)
    await me.on("help", "/", "refreshing help keeps it on the screen")
    await me.tap("#help-back")
    await me.on("settings", "/", "and go back still works")


@walk
async def finding(me):
    await me.open()
    await me.find("I failed my exam")
    await me.on("results", "/", "typing finds people")
    await me.tap('#results [data-do="responded"]', 900)
    await me.on("story", "/", "a result opens")
    await me.back()
    await me.on("results", "/", "back returns to the results")
    me.see(await me.page.locator("#results .post").count() > 0, "the results are still there")
    await me.page.mouse.wheel(0, 900)
    await me.page.wait_for_timeout(500)
    me.see((await me.page.locator("#go-back").bounding_box())["y"] >= 0, "the arrow stays in place on a long list")
    await me.back()
    await me.on("find", "/", "back returns to find")
    for theme in ("smile", "wins", "food", "motivation", "abroad", "legal", "confidence", "exam", "job", "money"):
        await me.tap(f'[data-theme="{theme}"]', 1200)
        found = await me.screen()
        me.see(found in ("results@/", "none@/"), f"the topic {theme} opens", found)
        await me.tap("#go-back")
        await me.on("find", "/", "and its arrow goes back")
    for name in ("feed", "find", "timeline", "settings"):
        await me.tab(name)
        me.see(not await me.page.locator("#go-back").is_visible(), f"{name} has icons and needs no arrow")
    await me.tab("find")
    me.see(await me.page.locator("#find-mic").is_visible() and not await me.page.locator("#home-speaker .main").is_visible(), "an empty bar shows the microphone")
    box = me.page.locator("#home-speaker textarea")
    low = (await box.bounding_box())["height"]
    await box.fill("One line. " * 14)
    me.see(await me.page.locator("#home-speaker .main").is_visible() and not await me.page.locator("#find-mic").is_visible(), "typing turns it into the arrow")
    me.see((await box.bounding_box())["height"] > low * 2, "the bar grows with the words")
    await box.fill("")
    me.see((await box.bounding_box())["height"] == low, "and shrinks again")
    await me.tap("#find-mic", 1200)
    me.see(await me.page.locator(".speaking").is_visible(), "the microphone gives the whole screen to the voice")
    await me.back()
    me.see(not await me.page.locator(".speaking").is_visible(), "back stops it")
    await me.on("find", "/", "and stays on Find")
    await me.tap("#find-mic", 900)
    await me.tap(".speaking .write", 500)
    me.see(await me.page.evaluate("document.activeElement.matches('#home-speaker textarea')"), "typing instead goes to the bar")
    await me.tap("#find-mic", 1500)
    await me.page.locator(".speaking .now").click()
    await me.until("!document.querySelector('[data-screen=said]').hidden", 6)
    await me.on("said", "/", "what was heard is shown first")
    me.see(await me.page.locator("#go-back").is_visible(), "with an arrow back")
    await me.tap("#said-change")
    me.see(await me.page.locator("#said-edit").is_visible(), "and can be changed")
    await me.tap("#said-again")
    await me.on("find", "/", "or said again")
    await me.find("zzz qqq")
    me.see(await me.page.locator("#go-back").is_visible(), "nothing found also has an arrow back")
    await me.on("none", "/", "nobody found says so")
    await me.tap("#none-again")
    await me.on("find", "/", "say it another way returns to find")


@walk
async def asking(me):
    await me.open()
    await me.find("I failed my exam")
    await me.tap('#results [data-do="responded"]', 900)
    await me.tap("#ask-speaker .swap")
    await me.page.locator("#ask-speaker textarea").fill("Who helped you?")
    await me.tap("#ask-speaker .main", 3500)
    me.see("Who helped you?" in await me.text("#story-question"), "a question is shown on the voice")
    await me.tap("#back-to-story")
    me.see(await me.page.locator("#story-question").is_hidden(), "back to the story hides the question")
    await me.back()
    await me.on("results", "/", "back returns to the results")


@walk
async def letters(me):
    await me.open("/?go=find")
    await me.tap("#to-letter")
    await me.on("letter", "/", "the letter screen opens")
    me.see(await me.page.locator("[data-screen=letter] select").count() == 0, "nobody has to say which language it is in")
    photo = Path("pictures").glob("*.png").__next__()
    await me.page.locator("#letter-photo").set_input_files(str(photo))
    await me.page.wait_for_selector("#letter-read:not([hidden])", timeout=12000)
    await me.page.wait_for_timeout(300)
    me.see(len(await me.text("#letter-about")) > 10, "the letter is explained")
    await me.tap("#letter-find", 300)
    await me.until("document.querySelector('[data-screen=\"letter\"]').hidden")
    await me.back()
    await me.on("letter", "/", "back returns to the letter")
    await me.tap("#letter-again")
    me.see(await me.page.locator("#letter-ask").is_visible(), "another letter can be read")
    await me.tap("#go-back")
    await me.on("find", "/", "go back returns to find")


@walk
async def listening(me):
    await me.open()
    playing = "!document.querySelector('#feed-audio').paused"
    await me.tap("#feed .flower-play", 900)
    me.see(await me.page.evaluate(playing), "a flower plays its voice")
    await me.tap("#feed .flower-play")
    me.see(not await me.page.evaluate(playing), "the same flower pauses it")
    await me.tap("#feed .flower-play", 500)
    await me.tab("find")
    me.see(not await me.page.evaluate(playing), "the sound stops on another screen")
    await me.back()
    count = me.page.locator('#feed [data-do="naanum"]').first
    await count.tap()
    await me.page.wait_for_timeout(500)
    me.see(await count.get_attribute("aria-pressed") == "true", "the Naanum icon counts")
    await me.page.reload()
    await me.page.wait_for_timeout(900)
    me.see(await count.get_attribute("aria-pressed") == "true", "and is remembered")
    await count.tap()
    await me.page.wait_for_timeout(500)
    me.see(await count.get_attribute("aria-pressed") == "false", "and can be taken back")
    names = await me.page.evaluate("[...document.querySelectorAll('#topics button')].map(o=>o.dataset.topic)")
    me.see(len(names) == 17, "every topic has its button", len(names))
    for name in names:
        await me.tap(f'#topics [data-topic="{name}"]', 350)
        me.see(await me.page.locator("#topics [aria-pressed=true]").get_attribute("data-topic") == name, f"the button {name} is the one chosen")
        me.see(await me.page.locator("#feed .post").count() > 0, f"the topic {name} has voices")
    await me.tap("#feed .in-signs", 3500)
    me.see(await me.page.locator("#feed .signing").count() == 1, "a voice is shown in signs")
    await me.tap("#feed .in-signs")
    me.see(await me.page.locator("#feed .signing").count() == 0, "a second tap puts the signs away")


@walk
async def speaking(me):
    """Records with a pretend microphone, posts, hears it back, and removes it."""
    await me.open()
    await me.tab("find")
    await me.tap("#speak-out", 1200)
    await me.on("answer", "/tell", "the round button opens the screen to speak")
    mic = me.page.locator("#answer-speaker .mic")
    me.see(await mic.get_attribute("data-phase") == "idle", "nothing is recorded before they press")
    me.see(await me.page.locator("#answer-speaker .swap").is_visible() and not (await me.text("#answer-speaker .swap")).strip(), "typing is an icon")
    await me.back(900)
    await me.on("find", "/", "back returns to the screen they came from")
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .mic", 2400)
    me.see(await mic.get_attribute("data-phase") == "recording", "one tap on the circle records")
    await me.tap("#answer-speaker .mic", 1500)
    await me.on("agree", "/tell", "a recording leads to its form")
    me.see(await me.page.locator("#held .play").is_visible(), "the recording can be heard first")
    await me.page.locator("[name=nickname]").fill("Soloist")
    await me.page.locator("[name=adult]").check()
    await me.page.locator("[name=consent]").check()
    await me.tap("#agree-go", 4500)
    if (await me.screen()).startswith("choose"):
        await me.tap("#choose-beep", 3500)
        await me.tap("#next", 3000)
    await me.on("story", "/tell", "the voice is posted")
    await me.tab("timeline")
    await me.page.wait_for_timeout(900)
    me.see("Soloist" in await me.text("#mine"), "it is in the timeline")
    await me.tap("#mine .manage", 1200)
    await me.on("story", "/tell", "and opens from there")
    await me.back(1200)
    await me.on("timeline", "/", "back returns to the timeline")
    await me.tab("feed")
    await me.page.wait_for_timeout(800)
    order = await me.page.locator("#feed .post").evaluate_all("(posts) => posts.map((post) => (post.querySelector('.sampled').textContent ? 'sample' : post.querySelector('.name').textContent))")
    me.see("Soloist" in order and order.index("Soloist") < order.index("sample"), "it is in the feed, before the samples", order[:6])
    await me.tab("timeline")
    await me.page.wait_for_timeout(700)
    await me.tap("#mine .manage", 1200)
    me.page.once("dialog", lambda box: asyncio.ensure_future(box.accept()))
    if not await me.page.evaluate("document.querySelector('#more').open"):
        await me.tap("#more summary")
    await me.tap("#remove", 1200)
    await me.on("end", "/tell", "it can be removed")
    await me.tap('[data-screen="end"] .main', 1000)
    me.see(await me.page.locator("#feed .post", has_text="Soloist").count() == 0, "and is gone from the feed")


@walk
async def blocked(me):
    """Without a microphone, the way to type stays in reach."""
    await me.open("/tell?q=open")
    await me.page.evaluate("() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('no', 'NotAllowedError')); }")
    await me.tap("#answer-speaker .mic", 900)
    me.see(await me.page.locator("#problem:visible").count() == 1, "it says that the microphone is blocked")
    me.see(await me.page.locator("#answer-speaker textarea").is_visible(), "and shows the box to type in")
    await me.tap("#answer-speaker .swap")
    icon, message = [await me.page.locator(one).bounding_box() for one in ("#answer-speaker .swap", "#problem")]
    me.see(message is None or icon["y"] + icon["height"] <= message["y"] or icon["y"] >= message["y"] + message["height"], "the message never covers the icon to type", f"{icon} {message}")
    await me.tap("#answer-speaker .swap") if not await me.page.locator("#answer-speaker textarea").is_visible() else None
    await me.page.locator("#answer-speaker textarea").fill("I spoke in front of my whole class today.")
    await me.tap("#answer-speaker .main", 700)
    await me.on("agree", "/tell", "typing works without a microphone")
    me.see(await me.page.locator("#problem:visible").count() == 0, "and the message is gone, not over the Post button")


@walk
async def responding(me):
    await me.open()
    await me.tap('#feed [data-do="responded"]', 900)
    await me.tap("#speak-out", 1500)
    await me.on("answer", "/tell", "beside a voice, the round button opens the response to it")
    me.see(await me.page.locator("#theirs").is_visible(), "with their words")
    await me.back(1200)
    await me.on("story", "/", "back returns to the voice")
    await me.tap("#respond", 2400)
    await me.page.locator(".speaking .stage").tap()
    await me.page.wait_for_timeout(1500)
    await me.on("agree", "/tell", "holding the respond button records at once")


@walk
async def typing(me):
    await me.open()
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .swap")
    await me.on("answer", "/tell", "type instead opens a box")
    await me.page.locator("#answer-speaker textarea").fill("I spoke in front of my whole class today.")
    await me.tap("#answer-speaker .main", 700)
    await me.on("agree", "/tell", "then the form")
    await me.back()
    await me.on("answer", "/tell", "back returns to the box")
    me.see("whole class" in await me.page.locator("#answer-speaker textarea").input_value(), "and the words are still there")
    await me.back(1000)
    await me.on("home", "/", "back again returns to the feed")


@walk
async def ticking(me):
    """What still has to be ticked is always in sight beside Post, in the phone frame on a computer and on phones."""
    async def look(width, height, brief):
        context = await me.context.browser.new_context(viewport={"width": width, "height": height})
        try:
            await context.add_init_script("localStorage.setItem('toured', 'yes'); localStorage.setItem('name', 'Walker');" + ("localStorage.setItem('agreed', 'keep');" if brief else ""))
            page = await context.new_page()
            await page.goto(HOME + "/tell?q=open")
            await page.locator("#answer-speaker .swap").click()
            await page.locator("#answer-speaker textarea").fill("I spoke in front of my whole class today.")
            await page.locator("#answer-speaker .main").click()
            await page.wait_for_timeout(1500)
            where = f"{width}x{height}" + (", agreed before" if brief else "")
            needed = ["#agree-go", "[name=keep]"] + ([] if brief else ["[name=adult]", "[name=consent]"])
            hidden = await page.evaluate("""names => names.filter(name => {
                const one = document.querySelector(name), at = one.getBoundingClientRect();
                return document.elementFromPoint(at.x + at.width / 2, at.y + at.height / 2)?.closest(name) !== one; })""", needed)
            me.see(not hidden, f"everything needed to post is in sight, {where}", ", ".join(hidden))
            below = await page.evaluate("Math.min(innerHeight, document.querySelector('main').getBoundingClientRect().bottom) - document.querySelector('.posting').getBoundingClientRect().bottom")
            me.see(abs(below) < 3, f"nothing slides past under Post, {where}", str(below))
        finally:
            await context.close()
    await asyncio.gather(*(look(*size, brief) for size in ((1440, 900), (1024, 760), (390, 760)) for brief in (False, True)), look(320, 568, True))


@walk
async def once(me):
    """The rules are read and agreed to once. After that it is speak, and post."""
    await me.open()
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .mic", 2400)
    await me.tap("#answer-speaker .mic", 1500)
    me.see(await me.page.locator("[name=adult]").is_visible(), "the first time it asks")
    await me.page.locator("[name=nickname]").fill("Walker")
    for name in ("adult", "consent"):
        await me.page.locator(f"[name={name}]").check()
    await me.tap("#agree-go", 300)
    await me.until("document.querySelector('[data-screen=agree]').hidden")
    await me.open()  # even when that voice never got as far as being posted
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .mic", 2400)
    await me.tap("#answer-speaker .mic", 1500)
    await me.on("agree", "/tell", "the second voice can be heard before it goes")
    asked = [name for name in ("adult", "consent", "nickname") if await me.page.locator(f"[name={name}]").is_visible()]
    me.see(not asked and not await me.page.locator("#knowing").is_visible(), "and nothing is asked again", ", ".join(asked))
    me.see(await me.page.locator("#agree-again").is_visible(), "one line says what posting means")
    me.see(await me.page.locator("[name=keep]").is_visible(), "and whether it is kept on this phone stays in view, since phones are shared")
    me.see(await me.page.evaluate("(r => r.top >= 0 && r.bottom <= innerHeight)(document.querySelector('#agree-go').getBoundingClientRect())"), "Post is in view")
    await me.tap("#extras > summary")
    me.see(await me.page.locator("[name=nickname]").input_value() == "Walker" and await me.page.locator("[name=nickname]").is_visible(), "the name and the rest are under More choices")
    await me.page.locator("[name=nickname]").fill("")
    await me.tap("#extras > summary")
    await me.tap("#agree-go", 500)
    await me.on("agree", "/tell", "without a name it isn't posted")
    me.see(await me.page.locator("[name=nickname]").is_visible(), "and the place for it opens")
    await me.page.locator("[name=nickname]").fill("Walker")
    await me.tap("#agree-go", 4500)
    me.see(not (await me.screen()).startswith("agree"), "one tap posts it")


@walk
async def links(me):
    for path, screen in (("/?voice=999999", "home@/"), ("/?timeline=nothing", "home@/"), ("/tell#nothing", "end@/tell"), ("/?q=hackathon", "home@/"), ("/?go=nothing", "home@/")):
        await me.open(path, 1300)
        found = await me.screen()
        me.see(found == screen, f"the link {path} is handled", found)
    for path in ("/live", "/both", "/helper", "/sign/check", "/tell"):
        await me.open(path, 1000)
        words = (await me.text()).strip()
        me.see(len(words) > 20 and "Internal" not in words, f"{path} says something", words)
        me.see(await me.page.locator('a[href="/"]:visible').count() > 0, f"{path} has a way home")
    reply = await me.page.goto(HOME + "/nothing-here")
    words = await me.text()
    me.see(reply.status == 404 and "{" not in words, "a wrong address gets a page, not code", words)


@walk
async def offline(me):
    await me.open()
    await me.context.set_offline(True)
    await me.tap('#feed [data-do="responded"]', 700)
    me.see(await me.page.locator("#problem:visible").count() == 1, "without internet it says so")
    await me.context.set_offline(False)
    await me.tap('#feed [data-do="responded"]', 900)
    await me.on("story", "/", "and works again when it is back")
    me.see(await me.page.locator("#problem:visible").count() == 0, "the message goes away")


async def post_typed(me, words, nickname="Walker"):
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .swap")
    await me.page.locator("#answer-speaker textarea").fill(words)
    await me.tap("#answer-speaker .main", 700)
    await me.page.locator("[name=nickname]").fill(nickname)
    for name in ("adult", "consent"):
        await me.page.locator(f"[name={name}]").check()
    await me.tap("#agree-go", 300)
    await me.until("!document.querySelector('[data-screen=story]').hidden")


@walk
async def posted(me):
    """After posting, back skips the forms and returns to where someone was."""
    await me.open()
    await me.tab("timeline")
    await post_typed(me, "I baked my first cake today.")
    await me.on("story", "/tell", "typed words are posted")
    await me.back(2000)
    await me.on("timeline", "/", "back after posting returns to the timeline, not to the form")
    me.see("Walker" in await me.text("#mine"), "which already shows the new voice")
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .swap")
    me.see(await me.page.locator("#go-back").is_visible(), "the page to share has an arrow")
    await me.tap("#get-help")
    await me.on("help", "/tell", "help opens while sharing")
    await me.tap("#help-back")
    await me.on("answer", "/tell", "and go back returns to sharing")
    await me.tap("#go-back", 1200)
    await me.on("timeline", "/", "the arrow leaves to the timeline")


@walk
async def approving(me):
    """What someone posts reaches everyone at once. One with a doubt waits for the administrator."""
    async def stranger(name):
        other = await (await me.context.browser.new_context(**PHONE)).new_page()
        await other.add_init_script("localStorage.setItem('toured', 'yes')")
        await other.goto(HOME + "/?q=open")
        await other.wait_for_timeout(1500)
        post = other.locator("#feed .post", has_text=name)
        found = await post.count(), await post.locator(".does svg").locator("visible=true").count() if await post.count() else 0
        await other.context.close()
        return found

    await me.open()
    await post_typed(me, "My grandmother taught me to swim at sixty.", "Swimmer")
    me.see(await me.text("#story-note") == "Everyone can hear it now.", "a clean voice is out at once, and says so", await me.text("#story-note"))
    me.see(await stranger("Swimmer") == (1, 4), "a stranger sees it in the feed, with its four icons", await stranger("Swimmer"))
    await me.back(1500)
    await me.tab("timeline")
    mine = me.page.locator("#mine .post").first
    me.see(await mine.locator(".does svg").locator("visible=true").count() == 5, "its owner sees the same icons there, and three dots for its own page", await mine.locator(".does svg").locator("visible=true").count())
    await me.tap("#mine .flower-play", 500)
    me.see(await me.page.evaluate("document.querySelector('#feed-audio').src.includes('/clips/')"), "and can play it")
    await me.tap("#mine .in-signs", 2500)
    me.see(await mine.locator(".signing").is_visible(), "and see it in signs")
    await me.open()
    await me.tap("#speak-out", 1200)
    await me.tap("#answer-speaker .swap")
    await me.page.locator("#answer-speaker textarea").fill("I am learning to cook.")
    await me.tap("#answer-speaker .main", 700)
    await me.tap("#extras > summary", 200)
    await me.page.locator("[name=nickname]").fill("Call 98765 43210")
    await me.tap("#agree-go", 300)
    await me.until("!document.querySelector('[data-screen=story]').hidden")
    me.see((await stranger("98765"))[0] == 0, "a name with a phone number waits")
    boss = await (await me.context.browser.new_context()).new_page()
    boss.on("pageerror", lambda error: me.bad.append(f"administrator page: {error}"))
    await boss.goto(HOME + "/admin")
    card = boss.locator("article", has_text="98765").first
    await card.wait_for(timeout=8000)
    for box in await card.locator(".steps input[type=checkbox]:visible").all():
        await box.check()
    boss.once("dialog", lambda box: asyncio.ensure_future(box.accept()))
    await card.locator(".steps button", has_text="ublish").first.click()
    await boss.wait_for_timeout(1500)
    await boss.context.close()
    me.see((await stranger("98765"))[0] == 1, "until the administrator says yes")


@walk
async def talking(me):
    """Two phones in a live talk."""
    link = next(line for line in LOG.read_text().splitlines() if "/tell#" in line).split("localhost:")[1].split("/", 1)[1]
    key = link.split("#")[1]
    context = await me.context.browser.new_context(**PHONE, permissions=["microphone"])
    them = Phone("them", context, await context.new_page())
    await them.open("/" + link, 1200)
    number = await them.page.evaluate("key => fetch('/api/teller', {headers: {'X-Naanum-Story': key}}).then(r => r.json()).then(s => s.id)", key)
    await them.tap("#live-on", 900)
    me.see(await them.page.locator("#live-off").is_visible(), "a storyteller can be free to talk")
    await me.open("/#room=practice-room")
    await me.page.goto(f"{HOME}/?voice={number}")
    await me.until("document.querySelector('#free-now')?.checkVisibility()", 5)
    await me.tap("#free-talk")
    await me.on("meet", "/", "the form to ask for a talk opens")
    await me.tap("#go-back")
    await me.on("story", "/", "and goes back")
    await me.until("document.querySelector('#free-now')?.checkVisibility()", 5)
    await me.tap("#free-talk")
    await me.page.locator("#meet [name=adult]").check()
    await me.tap("#meet .main", 900)
    await me.on("asking", "/", "asking shows the wait")
    await me.tap("#stop-asking", 900)
    await me.on("story", "/", "stopping returns to the voice")
    await me.until("document.querySelector('#free-now')?.checkVisibility()", 5)
    await me.tap("#free-talk")
    if not await me.page.locator("#meet [name=adult]").is_checked():
        await me.page.locator("#meet [name=adult]").check()
    await me.tap("#meet .main", 900)
    await them.until("document.querySelector('#talk-now')?.checkVisibility()", 5)
    await them.tap("#talk-now", 1800)
    for one in (me, them):
        await one.on("talk", "/live", "the talk opens on both phones")
    await me.tap("#talk-speaker .swap")
    await me.page.locator("#talk-speaker textarea").fill("Hello, how did you do it?")
    await me.tap("#talk-speaker .main", 300)
    await them.until("document.querySelectorAll('#turns li').length > 0", 9)
    me.see("Hello" in await them.text("#turns"), "the other person gets the words")
    await me.tap("#report")
    await me.on("report", "/live", "report opens")
    await me.back()
    await me.on("talk", "/live", "back returns to the talk")
    await me.tap("#get-help")
    await me.back()
    await me.on("talk", "/live", "back from help returns to the talk")
    await me.tap("#leave", 1200)
    for one in (me, them):
        await one.on("end", "/live", "leaving ends it for both")
    await me.tap("#to-stories", 1200)
    await me.on("home", "/", "and leads to the feed")
    await them.tap("#to-my-story", 1200)
    await them.on("story", "/tell", "the storyteller returns to their story")
    me.bad += them.bad
    me.good += them.good
    await context.close()


@walk
async def both(me):
    await me.open("/both")
    await me.tap("#start .main", 2500)
    await me.on("sides", "/both", "both sides open")
    await me.tap("#get-help")
    await me.back()
    await me.on("sides", "/both", "back from help returns to the talk")
    await me.back()
    await me.on("start", "/both", "back again returns to the start")
    me.see(await me.page.locator("#sides iframe").count() == 0, "and the talk is over")


@walk
async def settings(me):
    await me.open()
    await me.tab("settings")
    for language in ("ta-IN", "hi-IN", "mr-IN", "ur-IN", "en-IN"):
        await me.page.locator("#settings-language").select_option(language)
        await me.page.wait_for_timeout(500)
        me.see(await me.page.locator("#language").input_value() == language, f"both lists show {language}")
    me.see(not await me.page.locator("#name-why").is_visible(), "nothing to read until someone asks")
    await me.tap('[aria-controls="name-why"]')
    me.see("password" in await me.text("#name-why"), "the info icon says what a name is for")
    await me.tap("#notices .why")
    me.see(len(await me.text("#notices .note")) > 40, "and what notifications do", await me.text("#notices"))
    await me.tap("#notices .why")
    me.see(not await me.page.locator("#notices .note").first.is_visible(), "a second tap closes it")
    await me.page.locator("#language").select_option("ta-IN")
    await me.page.wait_for_timeout(300)
    await me.tab("feed")
    await me.page.reload()
    await me.page.wait_for_timeout(1000)
    me.see(await me.page.evaluate("document.documentElement.lang") == "ta", "the language is remembered")
    await me.tap(".to-signs", 1200)
    me.see(await me.page.evaluate("document.documentElement.lang") == "ta", "also on the next page")


async def main(names):
    server = subprocess.Popen([sys.executable, "-u", "-c", f"import checks.practice as p; p.PORT = {PORT}; p.main()"], stdout=LOG.open("w"), stderr=subprocess.DEVNULL)
    begun, failed = time.time(), 0
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(HOME + "/api/voices", timeout=1)
                break
            except OSError:
                await asyncio.sleep(0.25)
        async with async_playwright() as p:
            chrome = await p.chromium.launch(channel="chrome", args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"])
            room = asyncio.Semaphore(7)

            async def go(name):
                async with room:
                    context = await chrome.new_context(**PHONE, permissions=["microphone"])
                    await context.add_init_script("try { localStorage.setItem('toured', 'yes') } catch {}")  # everyone but the tour's own phones has seen it
                    me = Phone(name, context, await context.new_page())
                    try:
                        await asyncio.wait_for(WALKS[name](me), 80)
                    except Exception as error:
                        me.bad.append(f"stopped: {str(error).splitlines()[0][:200] or type(error).__name__}")
                        if "Timeout" in str(error):
                            me.bad.append("  " + " ".join(line.strip() for line in str(error).splitlines()[1:4])[:240])
                    await context.close()
                    return me

            for me in await asyncio.gather(*(go(name) for name in names or WALKS)):
                print(f"{'ok ' if not me.bad else 'BAD'} {me.name}: {me.good} right" + "".join(f"\n      - {bad}" for bad in me.bad))
                failed += len(me.bad)
            await chrome.close()
    finally:
        server.terminate()
    print(f"{failed} wrong, {time.time() - begun:.0f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
