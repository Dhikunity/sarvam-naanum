"""Takes one answer from recording or typing to a finished clip.

The storyteller's page and the administrator's page both use this, so both follow the same rules.
"""

from fastapi import HTTPException, Request

from naanum.kindness import Choice
from naanum.publishing import OtherLanguage, Prepared, finish_clip, prepare_clip, prepare_typed, with_prompt
from naanum.safety import SafetyUnavailable
from naanum.sarvam import SarvamError
from naanum.stories import NotApproved, Story, Waiting
from naanum.web.errors import ApiError


async def take(request: Request, story_id: int, prompt: int, *, wav: bytes = b"", typed: str = "") -> dict:
    """Checks an answer. It becomes a clip, waits for the speaker's choice, or is refused."""
    state, store = request.app.state, request.app.state.stories
    language = changeable(request, story_id).language
    try:
        prepared = await (prepare_typed(state.client, typed, language, state.settings) if typed
                          else prepare_clip(state.client, wav, language, state.settings))
    except OtherLanguage:
        raise ApiError("language") from None
    except (SarvamError, SafetyUnavailable):
        raise ApiError("unavailable") from None
    if prepared is None:
        raise ApiError("silent")
    story = changeable(request, story_id)  # it may have been removed or published while we were listening
    if prepared.danger:
        store.flag(story_id)  # at once, because a choice may never be made
    kind = prepared.verdict.kind
    if kind == "hate":
        store.drop(story_id, prompt)
        result = "refused"
    elif kind == "fine" or (kind == "unsure" and story.source != "admin"):
        # A storyteller isn't asked about something we aren't sure of. The administrator is told instead.
        await _finish(request, story_id, prompt, wav, prepared, "keep", unsure=kind == "unsure")
        result = "added"
    else:
        store.hold(story_id, prompt, wav, prepared.to_json())
        result = "choose"
    return {"result": result, "danger": prepared.danger}


async def choose(request: Request, held: Waiting, choice: Choice) -> dict:
    prepared = Prepared.from_json(held.prepared)
    if choice not in prepared.choices:
        raise HTTPException(409, "That choice isn't possible for this recording.")
    # Finishing costs money, so pressing again while it is under way does nothing. One worker, so memory is enough.
    finishing = request.app.state.finishing
    if held.id in finishing:
        raise ApiError("changed")
    finishing.add(held.id)
    try:
        await _finish(request, held.story_id, held.prompt, held.wav, prepared, choice, waiting_id=held.id)
    finally:
        finishing.discard(held.id)
    return {"result": "added"}


def changeable(request: Request, story_id: int) -> Story:
    story = request.app.state.stories.get(story_id)
    if story is None:
        raise ApiError("gone")
    if story.status in ("published", "declined"):
        raise ApiError("closed")
    return story


def waiting_view(held: Waiting) -> dict:
    prepared = Prepared.from_json(held.prepared)
    verdict = prepared.verdict
    return {
        "id": held.id, "prompt": held.prompt, "kind": verdict.kind, "choices": prepared.choices,
        "kinder": verdict.kinder, "typed": prepared.typed, "text": prepared.transcript,
        "words": [{"text": word.text, "flagged": i in verdict.word_indexes} for i, word in enumerate(prepared.words)],
    }


async def _finish(request: Request, story_id: int, prompt: int, wav: bytes, prepared: Prepared, choice: Choice, *,
                  waiting_id: int | None = None, unsure: bool = False) -> None:
    store = request.app.state.stories
    try:
        ready = await finish_clip(request.app.state.client, wav, prepared, choice)
    except SarvamError:
        raise ApiError("unavailable") from None
    if waiting_id is not None and store.waiting(waiting_id) is None:
        raise ApiError("gone")  # a newer recording may have replaced it
    try:
        store.add_clip(story_id, prompt, ready.audio, ready.transcript, with_prompt(prompt, ready.gist_en), ready.captions,
                       computer_voice=prepared.typed, unsure=unsure)
    except NotApproved:
        raise ApiError("closed") from None
