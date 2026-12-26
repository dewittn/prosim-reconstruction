from collections.abc import Mapping
from enum import StrEnum
from typing import TypeVar

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from web.dependencies import Database
from web.forms import Form, text, whole_number
from web.games.due import USUAL_ZONE, time_zones
from web.games.languages import language_of_class
from web.games.models import (
    Game,
    NamesShown,
    PlanningHelp,
    PlantView,
    WhenMissing,
    WhenRun,
    WorkerPace,
)
from web.games.problems import FieldProblem, GameOver, Problem
from web.games.rules import (
    choose_class_language,
    choose_due_time,
    choose_names_shown,
    choose_planning_help,
    choose_plant_view,
    choose_when_missing,
    choose_when_run,
    choose_worker_pace,
    remove_due_time,
)
from web.language_menu import has_languages, names_of_languages
from web.routes.teacher import OwnClass, address, show
from web.saying import ToSay, to_say
from web.week_view import zone_of
from web.when import full_date, weekdays

router = APIRouter()
Rule = TypeVar("Rule", bound=StrEnum)

NAMES_SHOWN = {
    NamesShown.COMPANY: to_say("Everyone, company names only"),
    NamesShown.STUDENT: to_say("Everyone, with student names"),
    NamesShown.OWN_PLACE: to_say("Each student sees only their own place"),
}
WHEN_MISSING = {
    WhenMissing.ASK: to_say("Ask me"),
    WhenMissing.REPEAT: to_say("Repeat last week's plan"),
    WhenMissing.IDLE: to_say("Leave the plant idle"),
}
WHEN_RUN = {
    WhenRun.PRESS: to_say("When I press run"),
    WhenRun.BY_ITSELF: to_say("By itself at the due time"),
}
PLANNING_HELP = {
    PlanningHelp.SHOW: to_say("Show forecasts, based on students' own estimates"),
    PlanningHelp.HIDE: to_say("Hide forecasts, as in 1996"),
}
WORKER_PACE = {
    WorkerPace.SECRET: to_say("Students work it out"),
    WorkerPace.SHOWN: to_say("Worked out for them after each week"),
}
PLANT_VIEW = {
    PlantView.ANY: to_say("Their choice"),
    PlantView.FLOOR: to_say("Floor only"),
    PlantView.CLASSIC: to_say("Classic only"),
}
CHOICES = {
    "names_shown": choose_names_shown,
    "when_missing": choose_when_missing,
    "when_run": choose_when_run,
    "planning_help": choose_planning_help,
    "worker_pace": choose_worker_pace,
    "plant_view": choose_plant_view,
    "language": choose_class_language,
}
USUAL_DAY = 3
USUAL_TIME = "17:00"


@router.api_route("/t/{key}/rules", methods=["GET", "HEAD"])
def rules_page(request: Request, game: OwnClass) -> Response:
    return _show_rules(request, game)


@router.post("/t/{key}/rules")
def change_rule(request: Request, game: OwnClass, db: Database, form: Form) -> Response:
    rule = text(form, "rule")
    try:
        if rule in CHOICES:
            CHOICES[rule](db, game, text(form, rule))
        elif rule == "due" and text(form, "due") == "none":
            remove_due_time(db, game)
        elif rule == "due":
            choose_due_time(
                db,
                game,
                whole_number(text(form, "weekday")),
                text(form, "time"),
                text(form, "time_zone") or USUAL_ZONE,
            )
    except FieldProblem as problem:
        return _show_rules(request, game, problem, status_code=422)
    except GameOver as problem:
        return _show_rules(request, game, problem, status_code=409)
    saved = rule if rule == "due" or rule in CHOICES else ""
    return RedirectResponse(
        f"{address(game)}/rules?saved={saved}#{saved}", status_code=303
    )


def _said(choices: Mapping[Rule, ToSay]) -> dict[Rule, str]:
    return {rule: words.said() for rule, words in choices.items()}


def _show_rules(
    request: Request,
    game: Game,
    problem: Problem | None = None,
    status_code: int = 200,
) -> Response:
    is_set = game.due_weekday is not None
    return show(
        request,
        game,
        "rules",
        status_code=status_code,
        names_shown=_said(NAMES_SHOWN),
        when_missing=_said(WHEN_MISSING),
        when_run=_said(WHEN_RUN),
        planning_help=_said(PLANNING_HELP),
        worker_pace=_said(WORKER_PACE),
        plant_view=_said(PLANT_VIEW),
        languages=names_of_languages() if has_languages() else {},
        language=language_of_class(game).code,
        days=weekdays(),
        zones=time_zones(),
        zone=zone_of(game),
        weekday=game.due_weekday if is_set else USUAL_DAY,
        due_time=game.due_time or USUAL_TIME,
        has_due_time=is_set,
        due=full_date(game.due_at, zone_of(game)) if game.due_at else "",
        saved=request.query_params.get("saved", ""),
        problem=problem,
    )
