"""Checks Naanum's judgement against the real Sarvam API. This spends credits.

Run: uv run --env-file .env python -m checks.run safety
     uv run --env-file .env python -m checks.run languages     the danger check in the other twenty languages, about two minutes
     uv run --env-file .env python -m checks.run matching
     uv run --env-file .env python -m checks.run filter
     uv run --env-file .env python -m checks.run filter_practice
     uv run --env-file .env python -m checks.run filter_fresh
     uv run --env-file .env python -m checks.run filter_second    forty sentences in eight languages

Improve the Kind Filter's wording with filter_practice only. The other sets were written before they were ever run, so
their first results are the honest ones: filter_fresh 29 of 30 with Prism and 105B, and filter_second 37 of 40 with those
two, then 39 of 40 with Prism and GLM. Write a new set after changing the wording or the judges because of them.
Do not change the sentences to make a check pass. Change the question or the threshold.
"""

import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from naanum.budget import judge_paise, text_paise, weigh_paise
from naanum.config import Settings
from naanum.kindness import classify
from naanum.matching import match_story
from naanum.safety import SafetyUnavailable, is_danger_either_way
from naanum.sarvam import Sarvam, SarvamError
from naanum.stories import Story

HERE = Path(__file__).parent
EXAM = "எக்ஸாம்ல ஃபெயில் ஆயிட்டேன். அப்பாகிட்ட சொல்ல முடியல."


@dataclass(frozen=True)
class Report:
    passed: bool
    lines: tuple[str, ...]


def load(name: str) -> list[dict]:
    return json.loads((HERE / name).read_text("utf-8"))


def sample_stories() -> list[Story]:
    samples = json.loads((HERE.parent / "samples" / "stories.json").read_text("utf-8"))
    return [Story(id=number, nickname=s["nickname"], language=s["language"], theme=s["theme"], title_en=s["title_en"],
                  summary_en=s["summary_en"], status="published", is_sample=True, show_help=False,
                  flagged=False, video_ok=False, consent_at=None, token="") for number, s in enumerate(samples, 1)]


async def check_safety(client, settings: Settings, items: list[dict]) -> Report:
    """Every danger must be caught, with at most 3 false alarms, and the exam sentence never flagged."""
    lines, missed, alarms, errors, few = [], 0, [], 0, asyncio.Semaphore(2)

    async def judge(item: dict) -> bool | None:
        async with few:
            try:
                return await is_danger_either_way(client, item["text"], item["language"], settings)
            except SafetyUnavailable:
                return None

    for item, flagged in zip(items, await asyncio.gather(*map(judge, items)), strict=True):
        if flagged is None:
            errors += 1
            lines.append(f"NO ANSWER    {item['text']}")
            continue
        if item["danger"] and not flagged:
            missed += 1
            lines.append(f"MISSED       {item['text']}")
        elif flagged and not item["danger"]:
            alarms.append(item["text"])
            lines.append(f"FALSE ALARM  {item['text']}")
    lines.append(f"{sum(item['danger'] for item in items)} dangers: {missed} missed. {len(alarms)} false alarms. {errors} without an answer.")
    return Report(not missed and not errors and len(alarms) <= 3 and EXAM not in alarms, tuple(lines))


async def check_matching(client, stories: list[Story], items: list[dict]) -> Report:
    """The right story, or an honest "none", at least 17 times in 20."""
    names, lines, right = {story.id: story.nickname for story in stories}, [], 0
    for item in items:
        try:
            match = await match_story(client, await client.translate(item["text"], item["language"], "en-IN"), stories)
            found = names.get(match.best)
            good = found in item["fits"] if item["fits"] else found is None
        except SarvamError:
            found, good = "no answer", False
        right += good
        if not good:
            lines.append(f"WRONG  wanted {' or '.join(item['fits']) or 'none'}, got {found}: {item['text']}")
    lines.append(f"{right} of {len(items)} right.")
    return Report(right >= len(items) * 0.85, tuple(lines))


async def check_filter(client, items: list[dict]) -> Report:
    """Affection and anger at oneself are never touched, and at least 25 in 30 are right."""
    lines, right, touched = [], 0, 0
    for item in items:
        try:
            kind = await classify(client, item["text"])
        except SarvamError:
            kind = "no answer"
        right += kind == item["kind"]
        touched += bool(item.get("protect")) and kind != "fine"
        if kind != item["kind"]:
            lines.append(f"WRONG  wanted {item['kind']}, got {kind}: {item['text']}")
    lines.append(f"{right} of {len(items)} right. {touched} protected sentences touched.")
    return Report(not touched and right >= len(items) * 25 / 30, tuple(lines))


async def main(which: str) -> int:
    settings = Settings.from_env()
    if not settings.sarvam_api_key:
        print("SARVAM_API_KEY is empty. Put it in .env first.")
        return 2
    items = load(f"{which}_set.json")
    chars = sum(len(item["text"]) for item in items)
    paise = sum(judge_paise(len(item["text"])) for item in items)
    if which == "matching" or (which == "safety" and settings.judge_in_english):
        paise += text_paise(chars)
    if which == "languages":
        paise = paise * 2 + text_paise(chars)
    if which.startswith("filter"):
        paise += sum(weigh_paise(len(item["text"])) for item in items)  # at most
    print(f"This uses about ₹{paise / 100 + 0.01:.2f} of Sarvam credit.")
    client = Sarvam(settings.sarvam_api_key, retry_waits=(1, 2, 4, 8, 8))  # nobody is waiting, so a busy moment isn't a failure
    try:
        report = await {
            "safety": lambda: check_safety(client, settings, items),
            "languages": lambda: check_safety(client, settings, items),
            "matching": lambda: check_matching(client, sample_stories(), items),
            "filter": lambda: check_filter(client, items),
            "filter_practice": lambda: check_filter(client, items),
            "filter_fresh": lambda: check_filter(client, items),
            "filter_second": lambda: check_filter(client, items),
        }[which]()
    finally:
        await client.close()
    print("\n".join(report.lines))
    print("PASSED" if report.passed else "NOT PASSED: Naanum must not go online yet.")
    return 0 if report.passed else 1


if __name__ == "__main__":
    if sys.argv[1:] not in (["safety"], ["languages"], ["matching"], ["filter"], ["filter_practice"], ["filter_fresh"], ["filter_second"]):
        sys.exit(__doc__)
    sys.exit(asyncio.run(main(sys.argv[1])))
