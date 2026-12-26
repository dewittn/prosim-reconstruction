from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import datetime

from web.games.due import USUAL_ZONE
from web.games.languages import language_of_class
from web.games.models import FillIn, Game, Waiting, WhenMissing, WhenRun
from web.games.plans import Progress, progress
from web.games.running import is_past_due, needs_a_choice
from web.games.snapshot import Seat, Snapshot
from web.games.standings import MOST_SHOWN_WHOLE
from web.games.teacher_forecasts import Forecast, forecast
from web.reminders import reminder_for_one, reminder_for_several
from web.saying import say, say_count, say_in, speaking, to_say
from web.translations import languages
from web.when import WallClock, full_time, short_time, wall_clock
from web.wording import one_after_another

WEAKEST_SHOWN = 6
MOST_NAMED = 8
FAR_SHORT = 80
HOW_FAR = {
    Progress.NOT_OPENED: to_say("Hasn't opened week {week}"),
    Progress.OPENED: to_say("Opened, no plan started"),
    Progress.STARTED: to_say("Plan started, not sent"),
}


@dataclass(frozen=True)
class Card:
    number: int
    name: str
    company: str
    is_in: bool
    line: str
    reminder: str
    link: str


@dataclass(frozen=True)
class PlanRow:
    number: int
    company: str
    forecast: Forecast
    heads_up: str


@dataclass(frozen=True)
class Question:
    title: str
    company: str
    first_name: str
    names: list[tuple[int, str]]
    more: int
    numbers: list[int]
    suggested: str
    is_open: bool
    has_changed: bool

    @property
    def is_one(self) -> bool:
        return len(self.numbers) == 1


@dataclass(frozen=True)
class WeekView:
    cards: list[Card]
    clock: WallClock
    due: str
    alarm: str
    news: str
    advice: str
    plans: list[PlanRow]
    plans_sent: int
    shows_every_plan: bool
    question: Question | None
    remind_all: str
    picked: Card | None = None
    picked_forecast: Forecast | None = None
    missing: list[Card] = field(default_factory=list)

    @property
    def can_show_more(self) -> bool:
        return self.is_full and self.plans_sent > WEAKEST_SHOWN

    @property
    def plans_when_few(self) -> int:
        return WEAKEST_SHOWN

    @property
    def is_full(self) -> bool:
        return len(self.cards) > MOST_SHOWN_WHOLE

    @property
    def sent(self) -> int:
        return len(self.cards) - len(self.missing)

    @property
    def light(self) -> str:
        if not self.missing:
            return "ready"
        return "early" if self.sent else "off"


def view_week(
    snapshot: Snapshot,
    now: datetime,
    card: int = 0,
    every_plan: bool = False,
    asked_about: Collection[int] | None = None,
) -> WeekView:
    game = snapshot.game
    cards = [_card(game, seat, now) for seat in snapshot.seats]
    picked = next((each for each in cards if each.number == card), None)
    plans = _plan_rows(snapshot)
    shows_every_plan = every_plan or len(cards) <= MOST_SHOWN_WHOLE
    news, advice = _news(snapshot, now)
    return WeekView(
        cards=cards,
        missing=[each for each in cards if not each.is_in],
        clock=wall_clock(now, zone_of(game)),
        due=_due(game, now),
        alarm=_alarm(game),
        news=news,
        advice=advice,
        plans=plans if shows_every_plan else plans[:WEAKEST_SHOWN],
        plans_sent=len(plans),
        shows_every_plan=shows_every_plan,
        question=_question(snapshot, now, asked_about),
        remind_all=reminder_for_several(game, now),
        picked=picked,
        picked_forecast=next(
            (row.forecast for row in plans if picked and row.number == picked.number),
            None,
        ),
    )


def zone_of(game: Game) -> str:
    return game.time_zone or USUAL_ZONE


def _card(game: Game, seat: Seat, now: datetime) -> Card:
    name = seat.student_name or ""
    far = progress(seat, game.opened_at)
    line = (
        short_time(seat.sent_at, zone_of(game))
        if seat.sent_at
        else HOW_FAR[far].said(week=game.week)
    )
    return Card(
        number=seat.number,
        name=name,
        company=seat.company_name or say("No company name yet"),
        is_in=seat.is_in,
        line=line,
        reminder=_reminder(game, seat, now),
        link=f"/s/{seat.key}",
    )


def _reminder(game: Game, seat: Seat, now: datetime) -> str:
    own = languages().get(seat.language or "", language_of_class(game))
    with speaking(own):
        return reminder_for_one(game, seat.student_name or "", now)


def _plan_rows(snapshot: Snapshot) -> list[PlanRow]:
    rows = [
        PlanRow(seat.number, seat.shown_name, found, _heads_up(found))
        for seat in snapshot.seats
        if (found := forecast(seat, snapshot.game.seed))
    ]
    if len(snapshot.seats) <= MOST_SHOWN_WHOLE:
        return rows
    return sorted(rows, key=lambda row: (row.forecast.truck_fill, row.number))


def _heads_up(found: Forecast) -> str:
    if found.heads_up:
        return one_after_another(found.heads_up)
    if found.truck_fill < FAR_SHORT:
        return say("Truck will leave far short")
    return say_in("heads-up", "None")


def _due(game: Game, now: datetime) -> str:
    if game.due_at is None:
        return say("No set due time")
    due = short_time(game.due_at, zone_of(game))
    if game.due_at <= now:
        return say("Plans were due {time}", time=due)
    return say("Plans due {time}", time=due)


def _alarm(game: Game) -> str:
    if game.waiting != Waiting.FAILED or game.due_at is None:
        return ""
    return say(
        "Week {week} should have run by itself on {time}, but something went wrong. No"
        " company has moved on, and every plan is still here. Run it yourself to try"
        " again.",
        week=game.week,
        time=full_time(game.due_at, zone_of(game)),
    )


def _news(snapshot: Snapshot, now: datetime) -> tuple[str, str]:
    game, missing = snapshot.game, snapshot.missing
    if not missing:
        return say("Everyone is in."), _advice_when_ready(game)
    if len(missing) == len(snapshot.seats) and not is_past_due(game, now):
        return "", say("Week {week} is open. No plans yet.", week=game.week)
    who = (
        say("{student} isn't in yet.", student=missing[0].student_name)
        if len(missing) == 1
        else say_count(
            "{count} student isn't in yet.",
            "{count} students aren't in yet.",
            len(missing),
        )
    )
    if game.waiting == Waiting.PLANS_MISSING:
        return who, say(
            "Plans were missing at the due time, so the week waits for you."
        )
    if not needs_a_choice(game, now):
        return who, _what_plants_will_do(game)
    return who, say("Running now would skip a week of their decisions.")


def _what_plants_will_do(game: Game) -> str:
    if game.when_missing == WhenMissing.REPEAT:
        return say(
            "The due time has passed, so their plants will repeat last week's plan."
        )
    return say("The due time has passed, so their plants will stand idle.")


def _advice_when_ready(game: Game) -> str:
    if game.when_run == WhenRun.BY_ITSELF and game.due_at and not game.waiting:
        due = short_time(game.due_at, zone_of(game))
        return say(
            "Week {week} runs by itself {time}, or run it now.",
            week=game.week,
            time=due,
        )
    return say("Safe to run week {week}.", week=game.week)


def _question(
    snapshot: Snapshot, now: datetime, asked_about: Collection[int] | None
) -> Question | None:
    missing, rule = snapshot.missing, snapshot.game.when_missing
    if not missing or not needs_a_choice(snapshot.game, now):
        return None
    is_one = len(missing) == 1
    name = missing[0].student_name or ""
    return Question(
        title=say("{student} hasn't sent a plan", student=name)
        if is_one
        else say_count(
            "{count} student hasn't sent a plan",
            "{count} students haven't sent a plan",
            len(missing),
        ),
        company=missing[0].shown_name,
        first_name=name.split(" ")[0],
        names=[(seat.number, seat.student_name or "") for seat in missing[:MOST_NAMED]],
        more=max(0, len(missing) - MOST_NAMED),
        numbers=[seat.number for seat in missing],
        suggested=FillIn.REPEAT if rule == WhenMissing.ASK else FillIn(rule),
        is_open=asked_about is not None,
        has_changed=bool(asked_about),
    )
