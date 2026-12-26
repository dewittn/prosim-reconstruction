from dataclasses import dataclass

from web.games.models import Plant
from web.games.results import fines_of, truck_fill
from web.games.standings import Standing, StudentStandings
from web.results_view import WEAK_TRUCK
from web.saying import say, say_count
from web.student_week import weeks_without_a_plan
from web.wording import in_words, nth

MOST_NAMED = 3
NEARLY_FULL = 99
FULL = 100


@dataclass(frozen=True)
class TruckLine:
    week: int
    percent: int
    fine: str

    @property
    def is_weak(self) -> bool:
        return self.percent < WEAK_TRUCK


@dataclass(frozen=True)
class EndingView:
    title: str
    words: str
    trucks: list[TruckLine]
    not_sent: list[str]


def view_ending(plant: Plant, standings: StudentStandings) -> EndingView:
    others = [row for row in standings.rows if row.number != plant.number]
    mine = standings.mine
    own = say_count(
        "Your efficiency was {efficiency}% over {count} week.",
        "Your efficiency was {efficiency}% over {count} weeks.",
        plant.game.weeks,
        efficiency=f"{mine.efficiency:.1f}",
    )
    return EndingView(
        title=_title(mine, standings.companies, others),
        words=" ".join([own, *_about_others(mine, others)]),
        trucks=_trucks(plant),
        not_sent=weeks_without_a_plan(plant),
    )


def _title(mine: Standing, companies: int, others: list[Standing]) -> str:
    if companies == 1:
        return say("You finished the game")
    if mine.place > 1 or not others:
        return say(
            "You finished {place} of {companies}",
            place=nth(mine.place),
            companies=companies,
        )
    is_shared = any(row.place == 1 for row in others)
    return say("You shared first place") if is_shared else say("You won")


def _about_others(mine: Standing, others: list[Standing]) -> list[str]:
    if not others:
        return []
    first = [row for row in others if row.place == 1]
    if mine.place > 1:
        return [_who_won(first)]
    if first:
        return [_who_is_level(first)]
    return [_who_came_next([row for row in others if row.place == others[0].place])]


def _names(rows: list[Standing]) -> str:
    return in_words([row.name for row in rows])


def _who_won(rows: list[Standing]) -> str:
    efficiency = f"{rows[0].efficiency:.1f}"
    if len(rows) == 1:
        return say(
            "{company} won with {efficiency}%.",
            company=rows[0].name,
            efficiency=efficiency,
        )
    if len(rows) > MOST_NAMED:
        return say_count(
            "{count} company shared first place with {efficiency}%.",
            "{count} companies shared first place with {efficiency}%.",
            len(rows),
            efficiency=efficiency,
        )
    return say(
        "{companies} shared first place with {efficiency}%.",
        companies=_names(rows),
        efficiency=efficiency,
    )


def _who_is_level(rows: list[Standing]) -> str:
    if len(rows) > MOST_NAMED:
        return say_count(
            "{count} company finished level with you.",
            "{count} companies finished level with you.",
            len(rows),
        )
    return say_count(
        "{companies} finished level with you.",
        "{companies} finished level with you.",
        len(rows),
        companies=_names(rows),
    )


def _who_came_next(rows: list[Standing]) -> str:
    efficiency = f"{rows[0].efficiency:.1f}"
    if len(rows) > MOST_NAMED:
        return say_count(
            "{count} company came next, at {efficiency}%.",
            "{count} companies came next, at {efficiency}%.",
            len(rows),
            efficiency=efficiency,
        )
    return say_count(
        "{companies} came next, at {efficiency}%.",
        "{companies} came next, at {efficiency}%.",
        len(rows),
        companies=_names(rows),
        efficiency=efficiency,
    )


def _trucks(plant: Plant) -> list[TruckLine]:
    return [
        _truck(report.week, fill, fines_of(report))
        for report in plant.company.reports
        if (fill := truck_fill(report)) is not None
    ]


def _truck(week: int, fill: float, fines: float) -> TruckLine:
    if not fines:
        return TruckLine(week, FULL, "")
    fine = (
        say("{dollars} fine", dollars=f"${round(fines):,}")
        if round(fines)
        else say("Under $1 fine")
    )
    return TruckLine(week, min(NEARLY_FULL, int(fill)), fine)
