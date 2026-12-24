from dataclasses import dataclass
from statistics import median

from prosim.models.company import Company
from web.games.classes import FIRST_WEEK
from web.games.models import Game, NamesShown, Plant

MOST_SHOWN_WHOLE = 8
TOP_PLACES = 3


@dataclass(frozen=True)
class Standing:
    place: int
    number: int
    name: str
    efficiency: float
    movement: int | None = None
    student: str | None = None


@dataclass(frozen=True)
class Line:
    number: int
    name: str
    efficiency: list[float]


@dataclass(frozen=True)
class Chart:
    weeks: list[int]
    lines: list[Line]
    middle: list[float] | None = None
    lowest: list[float] | None = None
    highest: list[float] | None = None


@dataclass(frozen=True)
class ClassStandings:
    rows: list[Standing]
    chart: Chart


@dataclass(frozen=True)
class StudentStandings:
    mine: Standing
    companies: int
    rows: list[Standing]
    nearest: list[Standing]
    chart: Chart


def rank(
    game: Game, companies: dict[int, Company], with_students: bool
) -> list[Standing]:
    history = _efficiency_by_week(companies)
    now = {number: weeks[-1] for number, weeks in history.items()}
    before = {number: weeks[-2] for number, weeks in history.items() if weeks[1:]}
    latest_week = max(company.reports[-1].week for company in companies.values())
    can_move = latest_week > FIRST_WEEK and len(before) == len(now)
    rows = [
        Standing(
            place=_place(now, plant.number),
            number=plant.number,
            name=plant.shown_name,
            efficiency=now[plant.number],
            movement=_place(before, plant.number) - _place(now, plant.number)
            if can_move
            else None,
            student=plant.student_name
            if with_students and plant.company_name
            else None,
        )
        for plant in game.plants
    ]
    return sorted(rows, key=lambda row: (row.place, row.number))


def class_standings(game: Game, picked: int | None = None) -> ClassStandings:
    companies = _sent_so_far(game)
    rows = rank(game, companies, with_students=True)
    return ClassStandings(rows, _class_chart(rows, companies, picked))


def student_standings(plant: Plant) -> StudentStandings:
    game = plant.game
    companies = _sent_so_far(game)
    rows = rank(game, companies, game.names_shown == NamesShown.STUDENT)
    mine = next(row for row in rows if row.number == plant.number)
    if game.names_shown == NamesShown.OWN_PLACE:
        alone = Standing(mine.place, mine.number, mine.name, mine.efficiency)
        chart = _own_chart(alone, companies[plant.number])
        return StudentStandings(alone, len(rows), [alone], [alone], chart)
    chart = _class_chart(rows, companies, plant.number)
    return StudentStandings(mine, len(rows), rows, _nearest(rows, mine), chart)


def _sent_so_far(game: Game) -> dict[int, Company]:
    return {plant.number: plant.company for plant in game.plants}


def _place(scores: dict[int, float], number: int) -> int:
    return 1 + sum(score > scores[number] for score in scores.values())


def _efficiency_by_week(companies: dict[int, Company]) -> dict[int, list[float]]:
    return {
        number: [
            report.cumulative_performance.percent_efficiency
            for report in company.reports
        ]
        for number, company in companies.items()
    }


def _nearest(rows: list[Standing], mine: Standing) -> list[Standing]:
    if len(rows) <= MOST_SHOWN_WHOLE:
        return rows
    at = rows.index(mine)
    return [
        row
        for position, row in enumerate(rows)
        if position < TOP_PLACES or abs(position - at) <= 1
    ]


def _own_chart(mine: Standing, company: Company) -> Chart:
    efficiency = _efficiency_by_week({mine.number: company})[mine.number]
    weeks = [report.week for report in company.reports]
    return Chart(weeks, [Line(mine.number, mine.name, efficiency)])


def _class_chart(
    rows: list[Standing], companies: dict[int, Company], picked: int | None
) -> Chart:
    history = _efficiency_by_week(companies)
    by_week = list(zip(*history.values(), strict=False))
    weeks = [report.week for report in companies[rows[0].number].reports]
    weeks = weeks[: len(by_week)]
    is_whole = len(rows) <= MOST_SHOWN_WHOLE
    drawn = [
        Line(row.number, row.name, history[row.number][: len(weeks)])
        for row in rows
        if is_whole or row is rows[0] or row.number == picked
    ]
    if is_whole:
        return Chart(weeks, drawn)
    return Chart(
        weeks,
        drawn,
        middle=[median(week) for week in by_week],
        lowest=[min(week) for week in by_week],
        highest=[max(week) for week in by_week],
    )
