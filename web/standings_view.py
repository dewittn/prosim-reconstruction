import math
from dataclasses import asdict, dataclass
from typing import Any

from web.games.results import truck_fill
from web.games.snapshot import Snapshot
from web.games.standings import (
    MOST_SHOWN_WHOLE,
    Chart,
    Standing,
    StudentStandings,
    class_standings,
)

ROAD_FROM = 40
ROAD_TO = 70
MARK_EVERY = 10


@dataclass(frozen=True)
class Road:
    start: int
    end: int

    @property
    def marks(self) -> list[tuple[int, float]]:
        return [
            (mark, self.along(mark))
            for mark in range(self.start, self.end + 1, MARK_EVERY)
        ]

    def along(self, efficiency: float) -> float:
        share = (efficiency - self.start) / (self.end - self.start)
        return round(share * 100, 2)


@dataclass(frozen=True)
class RoadRow:
    standing: Standing
    student: str
    along: float
    last_truck: float | None


@dataclass(frozen=True)
class StandingsView:
    week: int
    rows: list[RoadRow]
    marks: list[tuple[int, float]]
    picked: int
    chart: Chart
    history: dict[int, list[float]]

    @property
    def is_full(self) -> bool:
        return len(self.rows) > MOST_SHOWN_WHOLE

    @property
    def chart_data(self) -> dict[str, Any]:
        return {**asdict(self.chart), "picked": self.picked}

    @property
    def has_trucks(self) -> bool:
        return any(row.last_truck is not None for row in self.rows)


def view_standings(snapshot: Snapshot, picked: int = 0) -> StandingsView:
    leader = class_standings(snapshot).rows[0].number
    numbers = {seat.number for seat in snapshot.seats}
    chosen = picked if picked in numbers else leader
    table = class_standings(snapshot, chosen)
    road = _road_for(table.rows)
    return StandingsView(
        week=table.chart.weeks[-1],
        rows=[
            RoadRow(
                standing=row,
                student=snapshot.seat(row.number).student_name or "",
                along=road.along(row.efficiency),
                last_truck=_last_truck(snapshot, row.number),
            )
            for row in table.rows
        ],
        marks=road.marks,
        picked=chosen,
        chart=table.chart,
        history={
            seat.number: [
                report.cumulative_performance.percent_efficiency
                for report in seat.company.reports
            ]
            for seat in snapshot.seats
        },
    )


def view_road(standings: StudentStandings) -> Road:
    return _road_for(standings.rows)


def _road_for(rows: list[Standing]) -> Road:
    scores = [row.efficiency for row in rows]
    return Road(
        start=min(ROAD_FROM, _down(min(scores))),
        end=max(ROAD_TO, -_down(-max(scores))),
    )


def _down(efficiency: float) -> int:
    return math.floor(efficiency / MARK_EVERY) * MARK_EVERY


def _last_truck(snapshot: Snapshot, number: int) -> float | None:
    reports = snapshot.seat(number).company.reports
    fills = (truck_fill(report) for report in reversed(reports))
    return next((fill for fill in fills if fill is not None), None)
