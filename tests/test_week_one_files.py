import json

import pytest

from tests.guided import (
    bring_to,
    facts_of,
    files_in,
    note_place,
    save,
    send,
    stored,
    value_on,
)
from tests.site import new_solo_with_offer
from web.games.crew import CREW


def test_files_that_make_no_sense_are_left_out(client) -> None:
    for files in ["nonsense", "[1]", '{"3": {"estimate": 9999}}', '{"x": 1}']:
        page = save(client, "/week-1", files=files).text
        assert value_on(page, "files") == "{}"
    odd = save(client, "/week-1", files='{"99": {"estimate": 80}}').text
    assert value_on(odd, "files") == "{}"


def test_a_full_set_of_files_can_be_sent_along(client) -> None:
    files = {worker: {"estimate": "200", "note": "\u00e9" * 60} for worker in CREW}
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "planning")
    form = {"do": "leave", "files": json.dumps(files)}
    assert client.post(f"{plant}/week-1", data=form).status_code == 303
    assert len(files_in(plant)) == len(CREW)


@pytest.mark.parametrize("stage", ["planning", "filed"])
def test_what_is_not_saved_yet_is_sent_along(client, stage) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    bring_to(client, plant, stage)
    client.post(f"{home}/workers", data={"worker": "3", "estimate": "80"})
    mine = {"worker": "2", "note": "Mine", "based_on": "0"}
    client.post(f"{plant}/workers", data=mine)
    unsaved = {
        "2": {"estimate": "70", "note": "Late"},
        "3": {"note": "Late"},
        "4": {"estimate": "900", "note": "Kept"},
        "6": {"estimate": "85", "note": "x" * 61},
        "7": {"estimate": "lots"},
        "99": {"estimate": "80"},
        "8": {"else": "80"},
    }
    form = {"do": "leave", "files": json.dumps(unsaved)}
    assert client.post(home, data=form).headers["location"] == plant
    estimate = [(5, 65, "")] if stage == "filed" else []
    assert sorted(files_in(plant), key=lambda file: file[0]) == [
        (2, 70, "Mine"),
        (3, 80, "Late"),
        (4, None, "Kept"),
        *estimate,
        (6, 85, ""),
    ]


@pytest.mark.parametrize("files", ["", "nonsense", "[1]", '{"3": 4}', '{"x": {}}'])
def test_files_that_cant_be_read_never_stop_anyone_leaving(client, files) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "filed")
    form = {"do": "leave", "files": files}
    assert client.post(f"{plant}/week-1", data=form).headers["location"] == plant
    assert files_in(plant) == [(5, 65, "")]


def test_a_file_is_kept_from_a_window_with_an_older_plan(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    bring_to(client, plant, "planning")
    save(client, home, m1_hours="41")
    note = {"worker": "5", "note": "From the older window", "based_on": "0"}
    assert client.post(f"{home}/workers", data=note).status_code == 200
    assert "data-waits" in save(client, home, m1_hours="42").text
    save(client, home, 1, m1_hours="43")
    assert "From the older window" in client.get(home).text
    client.post(home, data={"do": "leave"})
    assert files_in(plant) == [(5, None, "From the older window")]


def test_only_the_worker_of_the_sum_ends_the_reading(client) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    bring_to(client, plant, "planning")
    client.post(f"{home}/workers", data={"worker": "5", "estimate": "90"})
    send(client, home)
    client.post(f"{home}/watched")
    assert facts_of(client.get(f"{home}/report").text)["place"] == "made"
    note_place(client, home, "file", "65")
    for form in (
        {"worker": "3", "estimate": "80"},
        {"worker": "5", "note": "Steady"},
        {"worker": "5", "estimate": ""},
    ):
        client.post(f"{home}/workers", data=form)
        assert client.get(home).headers["location"] == f"{home}/file"
    client.post(f"{home}/workers", data={"worker": "5", "estimate": "65"})
    assert client.get(home).headers["location"] == f"{home}/report"


@pytest.mark.parametrize("stage", ["planning", "goodbye"])
def test_what_was_written_in_the_files_goes_along(client, stage) -> None:
    plant = new_solo_with_offer(client)
    home = f"{plant}/week-1"
    client.post(home, data={"do": "start"})
    before = stored(plant)
    early = {"worker": "5", "estimate": "90", "note": "Early"}
    client.post(f"{home}/workers", data=early)
    client.post(f"{home}/workers", data={"worker": "2", "note": "?"})
    expected = [(2, None, "?"), (5, 90, "Early")]
    if stage == "goodbye":
        send(client, home)
        assert '"estimate": 90' in client.get(f"{home}/file").text
        note_place(client, home, "file", "65")
        client.post(f"{home}/workers", data={"worker": "3", "estimate": "80"})
        client.post(f"{home}/workers", data={"worker": "5", "estimate": "65"})
        expected = [(2, None, "?"), (3, 80, ""), (5, 65, "Early")]
    assert files_in(plant) == []

    for _ in range(2):
        left = client.post(home, data={"do": "leave"})
        assert left.headers["location"] == plant
        assert sorted(files_in(plant)) == expected
    after = stored(plant)
    changed = {table for table in after if after[table] != before[table]}
    assert changed == {"plants", "worker_files"}
    assert "week-1" not in client.get(plant).text


def test_an_empty_file_is_not_carried(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "watched")
    home = f"{plant}/week-1"
    client.post(f"{home}/workers", data={"worker": "5", "estimate": "", "note": ""})
    note_place(client, home, "goodbye")
    assert not facts_of(client.get(f"{home}/report").text)["has_files"]
    client.post(home, data={"do": "leave"})
    assert files_in(plant) == []


def test_what_the_game_already_has_is_left_alone(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "filed")
    client.post(f"{plant}/week-1/workers", data={"worker": "5", "note": "Guess"})
    form = {"worker": "5", "estimate": "70", "note": "Mine", "based_on": "0"}
    assert client.post(f"{plant}/workers", data=form).status_code == 200
    client.post(f"{plant}/week-1", data={"do": "leave"})
    assert files_in(plant) == [(5, 70, "Mine")]


def test_a_note_the_game_already_has_is_kept_beside_the_estimate(client) -> None:
    plant = new_solo_with_offer(client)
    bring_to(client, plant, "filed")
    form = {"worker": "5", "note": "Mine", "based_on": "0"}
    assert client.post(f"{plant}/workers", data=form).status_code == 200
    client.post(f"{plant}/week-1", data={"do": "leave"})
    assert files_in(plant) == [(5, 65, "Mine")]
