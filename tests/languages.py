from collections.abc import Callable
from pathlib import Path

from babel.messages.catalog import Message
from babel.messages.pofile import read_po, write_po

import web
from web.translations import NAMED_VALUE, forms_of

TEMPLATE = Path(web.__file__).parent / "languages" / "template.pot"


def marked(text: str) -> str:
    return f"«{text}»"


def marked_around_values(text: str) -> str:
    values = [f"{{{name}}}" for name in NAMED_VALUE.findall(text)]
    between = NAMED_VALUE.sub("\0", text).split("\0")
    parts = [f"⟦{each}⟧" if each else "" for each in between]
    return "".join(
        part + value for part, value in zip(parts, [*values, ""], strict=True)
    )


def make_language(
    folder: Path,
    code: str = "eo",
    write: Callable[[str], str] = marked,
    leaves_out: Callable[[Message], bool] = lambda _: False,
) -> Path:
    folder.mkdir(exist_ok=True)
    with TEMPLATE.open("rb") as template:
        catalog = read_po(template, locale=code)
    for message in catalog:
        if message.id and not leaves_out(message):
            forms = tuple(write(text) for text in forms_of(message.id))
            message.string = forms if len(forms) > 1 else forms[0]
    file = folder / f"{code}.po"
    with file.open("wb") as written:
        write_po(written, catalog)
    return file
