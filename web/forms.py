from typing import Annotated

from fastapi import Depends, Request
from starlette.datastructures import FormData
from starlette.exceptions import HTTPException
from starlette.types import Message

MOST_BYTES = 262_144
MOST_IN_ONE_BOX = 131_072
MOST_BOXES = 200


class TooMuchSent(Exception):
    pass


async def _read_body(request: Request) -> bytes:
    told = request.headers.get("content-length", "")
    if told.isdecimal() and int(told[:20]) > MOST_BYTES:
        raise TooMuchSent
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MOST_BYTES:
            raise TooMuchSent
    return bytes(body)


async def _read_form(request: Request) -> FormData:
    body = await _read_body(request)

    async def read_again() -> Message:
        return {"type": "http.request", "body": body, "more_body": False}

    try:
        return await Request(request.scope, read_again).form(
            max_files=0, max_fields=MOST_BOXES, max_part_size=MOST_IN_ONE_BOX
        )
    except HTTPException as problem:
        raise TooMuchSent from problem


Form = Annotated[FormData, Depends(_read_form)]


def text(form: FormData, name: str) -> str:
    value = form.get(name)
    return value if isinstance(value, str) else ""


def texts(form: FormData, name: str) -> list[str]:
    return [value for value in form.getlist(name) if isinstance(value, str)]


def whole_number(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        return 0
