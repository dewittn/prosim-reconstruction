from collections.abc import Callable
from dataclasses import dataclass

from web.games.crew import name_of
from web.games.weeks_played import Event, Truck, What

PARTS_MACHINES = 4
FULL = 100


@dataclass(frozen=True)
class News:
    text: str
    worker: int = 0
    product: str = ""


def truck_words(truck: Truck) -> str:
    if not any(load.shipped for load in truck.loads.values()):
        return "The truck left empty."
    if truck.percent_full >= FULL:
        return "The truck left full."
    return f"The truck left {truck.percent_full}% full."


def tell_week(events: list[Event], has_next_truck: bool) -> list[News]:
    def about(what: What) -> list[Event]:
        return [event for event in events if event.what == what]

    return [
        *(_tell(event, _breakdown) for event in about(What.BROKE_DOWN)),
        *(_tell(event, _changeover) for event in about(What.CHANGED_OVER)),
        *_shortages(about(What.RAN_OUT)),
        *(
            News(_what_was_late(event, has_next_truck), product=event.makes)
            for event in about(What.MISSED_THE_TRUCK)
        ),
    ]


def _tell(event: Event, words: Callable[[Event, str], str]) -> News:
    worker = event.worker or 0
    return News(words(event, name_of(worker)), worker=worker)


def _breakdown(event: Event, name: str) -> str:
    lost = f" and about {event.units:,} {event.makes}" if event.units else ""
    return (
        f"{name}'s machine broke down for {_hours(event)}."
        f" The repair cost ${event.cost:,}{lost}."
    )


def _changeover(event: Event, name: str) -> str:
    machine = event.machine or 0
    number = machine if machine <= PARTS_MACHINES else machine - PARTS_MACHINES
    kind = "parts" if machine <= PARTS_MACHINES else "assembly"
    return (
        f"{name} lost {_hours(event)} changing {kind} machine {number} over to"
        f" {event.makes}, then made {event.units:,}."
    )


def _shortages(events: list[Event]) -> list[News]:
    by_material: dict[str, list[Event]] = {}
    for event in events:
        by_material.setdefault(event.material or "", []).append(event)
    return [_shortage(material, short) for material, short in by_material.items()]


def _shortage(material: str, events: list[Event]) -> News:
    names = _listed([name_of(event.worker or 0) for event in events])
    lost = _hours_of(sum(event.hours or 0 for event in events))
    between = " between them" if len(events) > 1 else ""
    text = f"{names} ran out of {material}, and lost {lost} of work{between}."
    return News(text, worker=events[0].worker or 0)


def _listed(names: list[str]) -> str:
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _what_was_late(event: Event, has_next_truck: bool) -> str:
    owed = (
        " What's missing is owed on the next truck."
        if has_next_truck
        else " There is no next truck."
    )
    return (
        f"{event.units:,} {event.makes} missed the truck."
        f" The fine was ${event.cost:,}.{owed}"
    )


def _hours(event: Event) -> str:
    return _hours_of(event.hours or 0)


def _hours_of(hours: float) -> str:
    return "1 hour" if hours == 1 else f"{round(hours, 1):g} hours"
