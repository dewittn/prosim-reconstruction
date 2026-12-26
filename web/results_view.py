from dataclasses import dataclass

from web.games.classes import FIRST_WEEK
from web.games.models import FillIn
from web.games.results import Note, Result, notes, week_results
from web.games.snapshot import Snapshot
from web.games.standings import MOST_SHOWN_WHOLE
from web.saying import say, say_count, to_say
from web.week_view import zone_of
from web.when import full_time

WEAK_TRUCK = 80
SORTS = ("place", "company", "efficiency", "truck", "spent")
FILLED_IN = {
    FillIn.REPEAT: to_say("no plan, repeated last week"),
    FillIn.IDLE: to_say("no plan, stood idle"),
}


@dataclass(frozen=True)
class ResultRow:
    result: Result
    student: str
    note: str
    filled_in: str


@dataclass(frozen=True)
class ResultsView:
    week: int
    rows: list[ResultRow]
    notes: list[tuple[Note, ResultRow]]
    sort: str
    has_trucks: bool
    trucks: str
    checked: str
    is_last: bool

    @property
    def is_full(self) -> bool:
        return len(self.rows) > MOST_SHOWN_WHOLE

    @property
    def by_number(self) -> list[ResultRow]:
        return sorted(self.rows, key=lambda row: row.result.standing.number)

    @property
    def halves(self) -> list[list[ResultRow]]:
        half = (len(self.rows) + 1) // 2
        return [self.rows[:half], self.rows[half:]]


def view_results(
    snapshot: Snapshot, sort: str = "", past_week: int | None = None
) -> ResultsView:
    game = snapshot.game
    week = past_week or game.week
    results = week_results(snapshot, past_week)
    said = notes(results) if week >= FIRST_WEEK else []
    by_number = {note.number: note.text for note in said}
    rows = [
        ResultRow(
            result=result,
            student=seat.student_name or "",
            note=by_number.get(seat.number, ""),
            filled_in=FILLED_IN[FillIn(seat.filled_in)].said()
            if seat.filled_in
            else "",
        )
        for result in results
        if (seat := snapshot.seat(result.standing.number))
    ]
    fills = [row.result.truck_fill for row in rows if row.result.truck_fill is not None]
    row_of = {row.result.standing.number: row for row in rows}
    chosen = sort if sort in SORTS and (fills or sort != "truck") else "place"
    return ResultsView(
        week=week,
        rows=sorted(rows, key=lambda row: _sort_key(row, chosen)),
        notes=[(note, row_of[note.number]) for note in said],
        sort=chosen,
        has_trucks=bool(fills),
        trucks=_trucks(sum(fill < WEAK_TRUCK for fill in fills)) if fills else "",
        checked=_checked(snapshot),
        is_last=week == game.weeks,
    )


def _sort_key(row: ResultRow, sort: str) -> tuple[float | str, int, int]:
    standing = row.result.standing
    keys: dict[str, float | str] = {
        "place": standing.place,
        "company": standing.name.casefold(),
        "efficiency": -standing.efficiency,
        "truck": row.result.truck_fill or 0.0,
        "spent": -row.result.spent,
    }
    return keys[sort], standing.place, standing.number


def _trucks(weak: int) -> str:
    if not weak:
        return say("Every truck left at least {percent}% full", percent=WEAK_TRUCK)
    return say_count(
        "{count} truck left less than {percent}% full",
        "{count} trucks left less than {percent}% full",
        weak,
        percent=WEAK_TRUCK,
    )


def _checked(snapshot: Snapshot) -> str:
    game = snapshot.game
    if game.ran_by_itself and game.run_at:
        ran = full_time(game.run_at, zone_of(game))
        return say(
            "Week {week} ran by itself on {time}. Check it, then send it.",
            week=game.week,
            time=ran,
        )
    if game.week == game.weeks:
        return say(
            "This is the last week. Check it, then send it. Every student gets their"
            " report and the final standings."
        )
    return say(
        "Only you can see this. Check it, then send every student their own report."
    )
