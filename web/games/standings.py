from dataclasses import dataclass
from statistics import median

from prosim.models.company import Company
from web.games.classes import FIRST_WEEK
from web.games.models import NamesShown
from web.games.snapshot import Snapshot

MOST_SHOWN_WHOLE = 8
TOP_PLACES = 3


@dataclass(frozen=True)
class Standing:
    place: int
    number: int
    name: str
    efficiency: float
    movement: int | None = None
    change: float | None = None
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


def class_standings(snapshot: Snapshot, picked: int | None = None) -> ClassStandings:
    companies = _sent_so_far(snapshot)
    rows = rank(snapshot, companies, with_students=True)
    return ClassStandings(rows, _class_chart(rows, companies, picked))


def student_standings(snapshot: Snapshot, number: int) -> StudentStandings:
    names_shown = snapshot.game.names_shown
    companies = _sent_so_far(snapshot)
    rows = rank(snapshot, companies, names_shown == NamesShown.STUDENT)
    mine = next(row for row in rows if row.number == number)
    if names_shown == NamesShown.OWN_PLACE:
        chart = _own_chart(mine, companies[number])
        return StudentStandings(mine, len(rows), [mine], [mine], chart)
    chart = _class_chart(rows, companies, number)
    return StudentStandings(mine, len(rows), rows, _nearest(rows, mine), chart)


def places_by_week(snapshot: Snapshot, number: int) -> dict[int, int]:
    companies = _sent_so_far(snapshot)
    history = _efficiency_by_week(companies)
    by_week = zip(*history.values(), strict=True)
    return {
        week: _place(dict(zip(history, scores, strict=True)), number)
        for week, scores in zip(_weeks(companies), by_week, strict=True)
    }


def rank(
    snapshot: Snapshot, companies: dict[int, Company], with_students: bool
) -> list[Standing]:
    history = _efficiency_by_week(companies)
    now = {number: weeks[-1] for number, weeks in history.items()}
    before = {number: weeks[-2] for number, weeks in history.items() if weeks[1:]}
    can_move = _weeks(companies)[-1] > FIRST_WEEK
    rows = [
        Standing(
            place=_place(now, seat.number),
            number=seat.number,
            name=seat.shown_name,
            efficiency=now[seat.number],
            movement=_place(before, seat.number) - _place(now, seat.number)
            if can_move
            else None,
            change=now[seat.number] - before[seat.number] if before else None,
            student=seat.student_name if with_students and seat.company_name else None,
        )
        for seat in snapshot.seats
    ]
    return sorted(rows, key=lambda row: (row.place, row.number))


def _sent_so_far(snapshot: Snapshot) -> dict[int, Company]:
    return {seat.number: seat.company for seat in snapshot.seats}


def _weeks(companies: dict[int, Company]) -> list[int]:
    any_company = next(iter(companies.values()))
    return [report.week for report in any_company.reports]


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
    own = {mine.number: company}
    line = Line(mine.number, mine.name, _efficiency_by_week(own)[mine.number])
    return Chart(_weeks(own), [line])


def _class_chart(
    rows: list[Standing], companies: dict[int, Company], picked: int | None
) -> Chart:
    history = _efficiency_by_week(companies)
    by_week = list(zip(*history.values(), strict=True))
    is_whole = len(rows) <= MOST_SHOWN_WHOLE
    drawn = [
        Line(row.number, row.name, history[row.number])
        for row in rows
        if is_whole or row is rows[0] or row.number == picked
    ]
    if is_whole:
        return Chart(_weeks(companies), drawn)
    return Chart(
        _weeks(companies),
        drawn,
        middle=[median(week) for week in by_week],
        lowest=[min(week) for week in by_week],
        highest=[max(week) for week in by_week],
    )
