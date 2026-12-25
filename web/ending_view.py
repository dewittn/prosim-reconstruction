from dataclasses import dataclass

from web.games.models import Plant
from web.games.results import fines_of, truck_fill
from web.games.standings import Standing, StudentStandings
from web.results_view import WEAK_TRUCK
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
    own = f"Your efficiency was {mine.efficiency:.1f}% over {plant.game.weeks} weeks."
    return EndingView(
        title=_title(mine, standings.companies, others),
        words=" ".join([own, *_about_others(mine, others)]),
        trucks=_trucks(plant),
        not_sent=weeks_without_a_plan(plant),
    )


def _title(mine: Standing, companies: int, others: list[Standing]) -> str:
    if companies == 1:
        return "You finished the game"
    if mine.place > 1 or not others:
        return f"You finished {nth(mine.place)} of {companies}"
    is_shared = any(row.place == 1 for row in others)
    return "You shared first place" if is_shared else "You won"


def _about_others(mine: Standing, others: list[Standing]) -> list[str]:
    if not others:
        return []
    first = [row for row in others if row.place == 1]
    if mine.place > 1:
        won = "won" if len(first) == 1 else "shared first place"
        return [f"{_names(first)} {won} with {first[0].efficiency:.1f}%."]
    if first:
        return [f"{_names(first)} finished level with you."]
    second = [row for row in others if row.place == others[0].place]
    return [f"{_names(second)} came next, at {second[0].efficiency:.1f}%."]


def _names(rows: list[Standing]) -> str:
    if len(rows) > MOST_NAMED:
        return f"{len(rows)} companies"
    return in_words([row.name for row in rows])


def _trucks(plant: Plant) -> list[TruckLine]:
    return [
        _truck(report.week, fill, fines_of(report))
        for report in plant.company.reports
        if (fill := truck_fill(report)) is not None
    ]


def _truck(week: int, fill: float, fines: float) -> TruckLine:
    if not fines:
        return TruckLine(week, FULL, "")
    dollars = f"${round(fines):,}" if round(fines) else "Under $1"
    return TruckLine(week, min(NEARLY_FULL, int(fill)), f"{dollars} fine")
