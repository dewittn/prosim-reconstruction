from collections.abc import Iterator
from html import unescape

import pytest

from tests.saved_games import every_row
from tests.site import CLASS_FORM, new_class, student_links, typed_plan
from web.forms import MOST_BOXES, MOST_BYTES

TYPED = {"content-type": "application/x-www-form-urlencoded"}


def in_pieces() -> Iterator[bytes]:
    yield b"company_name=Acme"
    for number in range(3):
        yield f"&box{number}=".encode()
        yield b"a" * (MOST_BYTES // 3)


def test_a_class_of_40_long_names_fits(client) -> None:
    names = "\n".join(f"{number:02}".ljust(60, "\U0001f69a") for number in range(40))
    teacher = new_class(client, students=names)
    assert len(student_links(client, teacher)) == 40


@pytest.mark.parametrize(
    "sent",
    [
        {"data": {"company_name": "a" * MOST_BYTES}},
        {"content": in_pieces(), "headers": TYPED},
        {"data": {f"box{number}": "1" for number in range(MOST_BOXES + 1)}},
        {"data": {"company_name": "Acme"}, "files": {"file": b"1"}},
    ],
    ids=["one long box", "no length told", "too many boxes", "a file"],
)
def test_too_much_is_refused_in_plain_words(client, sent) -> None:
    refused = client.post("/solo/new", **sent)
    assert refused.status_code == 413
    assert "The site couldn't take what was sent" in unescape(refused.text)


def test_every_form_refuses_too_much_and_changes_nothing(client) -> None:
    teacher = new_class(client)
    ana = student_links(client, teacher)[0]
    client.post(ana, data={"company_name": "Acme"})
    before = every_row()["plans"]
    too_much = {**CLASS_FORM, **typed_plan(2), "extra": "a" * MOST_BYTES}
    for address in [
        *["/class/new", "/solo/new", teacher, ana],
        *[f"{teacher}/students", f"{teacher}/rules", f"{ana}/plan"],
    ]:
        assert client.post(address, data=too_much).status_code == 413, address
    assert every_row()["plans"] == before
