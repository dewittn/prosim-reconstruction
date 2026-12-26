from collections.abc import Callable
from dataclasses import dataclass

from prosim.engine.production import RAW_MATERIALS
from web.games.crew import name_of
from web.games.weeks_played import Event, Truck, What
from web.saying import say, say_count
from web.wording import in_words

PARTS_MACHINES = 4
FULL = 100


@dataclass(frozen=True)
class News:
    text: str
    worker: int = 0
    product: str = ""


def truck_words(truck: Truck) -> str:
    if not any(load.shipped for load in truck.loads.values()):
        return say("The truck left empty.")
    if truck.percent_full >= FULL:
        return say("The truck left full.")
    return say("The truck left {percent}% full.", percent=truck.percent_full)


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
    hours = event.hours or 0
    stopped = say_count(
        "{worker}'s machine broke down for {count} hour.",
        "{worker}'s machine broke down for {count} hours.",
        hours,
        count=_figure(hours),
        worker=name,
    )
    cost = f"${event.cost:,}"
    if not event.units:
        return f"{stopped} {say('The repair cost {cost}.', cost=cost)}"
    lost = say(
        "The repair cost {cost} and about {units} {product}.",
        cost=cost,
        units=f"{event.units:,}",
        product=event.makes,
    )
    return f"{stopped} {lost}"


def _changeover(event: Event, name: str) -> str:
    hours = event.hours or 0
    return say_count(
        "{worker} lost {count} hour changing {machine} over to {product}, then made"
        " {units}.",
        "{worker} lost {count} hours changing {machine} over to {product}, then made"
        " {units}.",
        hours,
        count=_figure(hours),
        worker=name,
        machine=_machine(event.machine or 0),
        product=event.makes,
        units=f"{event.units:,}",
    )


def _machine(number: int) -> str:
    if number <= PARTS_MACHINES:
        return say("parts machine {number}", number=number)
    return say("assembly machine {number}", number=number - PARTS_MACHINES)


def _shortages(events: list[Event]) -> list[News]:
    by_material: dict[str, list[Event]] = {}
    for event in events:
        by_material.setdefault(event.material or "", []).append(event)
    return [_shortage(material, short) for material, short in by_material.items()]


def _shortage(material: str, events: list[Event]) -> News:
    names = [name_of(event.worker or 0) for event in events]
    hours = sum(event.hours or 0 for event in events)
    tell = _lost_alone if len(events) == 1 else _lost_together
    text = tell(in_words(names), material, round(hours, 1))
    return News(text, worker=events[0].worker or 0)


def _lost_alone(worker: str, material: str, hours: float) -> str:
    if material == RAW_MATERIALS:
        return say_count(
            "{worker} ran out of raw materials, and lost {count} hour of work.",
            "{worker} ran out of raw materials, and lost {count} hours of work.",
            hours,
            count=_figure(hours),
            worker=worker,
        )
    return say_count(
        "{worker} ran out of {part}, and lost {count} hour of work.",
        "{worker} ran out of {part}, and lost {count} hours of work.",
        hours,
        count=_figure(hours),
        worker=worker,
        part=material,
    )


def _lost_together(workers: str, material: str, hours: float) -> str:
    if material == RAW_MATERIALS:
        return say_count(
            "{workers} ran out of raw materials, and lost {count} hour of work between"
            " them.",
            "{workers} ran out of raw materials, and lost {count} hours of work between"
            " them.",
            hours,
            count=_figure(hours),
            workers=workers,
        )
    return say_count(
        "{workers} ran out of {part}, and lost {count} hour of work between them.",
        "{workers} ran out of {part}, and lost {count} hours of work between them.",
        hours,
        count=_figure(hours),
        workers=workers,
        part=material,
    )


def _what_was_late(event: Event, has_next_truck: bool) -> str:
    units = event.units or 0
    late = say_count(
        "{count} {product} missed the truck.",
        "{count} {product} missed the truck.",
        units,
        count=f"{units:,}",
        product=event.makes,
    )
    fine = say("The fine was {fine}.", fine=f"${event.cost:,}")
    owed = (
        say("What's missing is owed on the next truck.")
        if has_next_truck
        else say("There is no next truck.")
    )
    return f"{late} {fine} {owed}"


def _figure(hours: float) -> str:
    return f"{round(hours, 1):g}"
