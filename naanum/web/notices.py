"""Turning notifications on and off. Nothing is kept about a phone until someone asks for them."""

import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, model_validator

from naanum.config import Language
from naanum.web.errors import ApiError
from naanum.webpush import Address, is_address

router = APIRouter(prefix="/api/notices")


class Phone(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    language: Language
    voices: Annotated[list[str], Field(max_length=50)] = []  # the private keys of this person's own voices

    @model_validator(mode="after")
    def _real(self):
        if not is_address(self.address):
            raise ValueError("not a push service")
        return self

    @property
    def address(self) -> Address:
        return Address(self.endpoint, self.p256dh, self.auth)


@router.get("")
async def look(request: Request):
    notices, browser, key = request.app.state.notices, request.state.browser_id, request.headers.get("x-naanum-story", "")
    story = request.app.state.stories.by_token(key) if key else None
    return {"on": notices.is_on(browser), "follows": story is not None and notices.follows(browser, story.id), "key": notices.public_key()}


@router.post("")
async def turn_on(request: Request, phone: Phone):
    state, browser = request.app.state, request.state.browser_id
    if not state.notices.is_on(browser) and not state.budget.allow_start(request.state.network, "phone", datetime.now(timezone.utc)):
        raise ApiError("daily_limit")
    theirs = {story.id for key in phone.voices if key and (story := state.stories.by_token(key))}
    state.notices.turn_on(browser, phone.address, phone.language, _site(request), theirs)
    return {"on": True, "voices": len(theirs)}


@router.delete("", status_code=204)
async def turn_off(request: Request):
    request.app.state.notices.turn_off(request.state.browser_id)
    return Response(status_code=204)


def _site(request: Request) -> str:
    """Naanum's address as the browser knows it. Behind a host's proxy, the Host header can be an inside one."""
    for site in (request.headers.get("origin", ""), f"https://{request.headers.get('host', '')}"):
        if re.fullmatch(r"https://[a-z0-9-]+(\.[a-z0-9-]*[a-z][a-z0-9-]*)*", site, re.ASCII) and len(site) < 200:
            return site
    return "https://localhost"
