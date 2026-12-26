from collections.abc import Callable, Mapping

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from web.dependencies import Database
from web.floor_page import view_floor_page
from web.forms import Form, text, whole_number
from web.games.filled_in import fill_in_plan
from web.games.models import FillIn, Kind, Plant, View
from web.games.plan_form import (
    AMOUNTS,
    find_mistakes,
    read_plan,
    values_from_plan,
    values_from_work,
)
from web.games.plans import MOST_TYPED_IN_ONE_BOX, PLAN_FIELDS, mark_of, never_sent_work
from web.games.problems import PlanChangedElsewhere, PlanProblem, Problem
from web.games.sending import save_work, send_plan, take_back
from web.games.solo import play_week
from web.games.views import is_unseen
from web.games.walkthrough import walkthrough_of
from web.plan_sheet import BOX_LABELS, Sheet
from web.routes.plant import (
    OwnPlant,
    back_to_plant,
    is_on_the_floor,
    show_naming_page,
    show_plant_page,
    show_standings,
    to_standings,
)
from web.routes.week_one import show_offer
from web.student_hud import watch_link
from web.student_week import (
    view_student_week,
    what_was_filled_in,
    why_plan_is_closed,
)

router = APIRouter()

FROM_OUR_SCRIPTS = "X-From-Script"


@router.api_route("/s/{key}", methods=["GET", "HEAD"])
def plan_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if plant.needs_name:
        return show_naming_page(request, plant)
    if walkthrough_of(plant):
        return show_offer(request, plant)
    if _shows_news_first(request, plant):
        address = watch_link(plant, plant.game.week - 1)
        return RedirectResponse(address, status_code=303)
    if plant.game.is_over:
        if is_on_the_floor(request, plant):
            return RedirectResponse(f"/s/{plant.key}/game", status_code=303)
        return to_standings(request, plant)
    return _show_plan(request, plant, db, _sheet_of(request, plant))


def _shows_news_first(request: Request, plant: Plant) -> bool:
    if FROM_OUR_SCRIPTS in request.headers or plant.plan_for(plant.game.week):
        return False
    asks_for_more = set(request.query_params) - {"check"}
    return not asks_for_more and is_unseen(plant) and is_on_the_floor(request, plant)


@router.api_route("/s/{key}/plan", methods=["GET", "HEAD"])
def old_plan_page(plant: OwnPlant) -> Response:
    return back_to_plant(plant)


@router.post("/s/{key}/plan")
def change_plan(
    request: Request, plant: OwnPlant, db: Database, form: Form
) -> Response:
    if plant.needs_name:
        return back_to_plant(plant)
    typed = {field: text(form, field) for field in form}
    return answer_to_a_change(
        request, plant, db, typed, lambda: _change_plan(db, plant, typed)
    )


def answer_to_a_change(
    request: Request,
    plant: Plant,
    db: Database,
    typed: Mapping[str, str],
    change: Callable[[], str],
) -> Response:
    try:
        next_page = change()
    except PlanProblem as problem:
        if not _is_saved(plant, typed):
            sheet = Sheet(_shown(plant, typed), mistakes=problem.mistakes)
            return _show_plan(request, plant, db, sheet, problem)
        next_page = "?check=1"
    except PlanChangedElsewhere as problem:
        sheet = Sheet(_shown(plant, typed), was_changed=True)
        return _show_plan(request, plant, db, sheet, problem)
    except Problem as problem:
        if plant.game.is_over:
            return show_standings(request, plant, db, problem)
        return _show_plan(request, plant, db, _sheet_of(request, plant), problem)
    return RedirectResponse(f"/s/{plant.key}{next_page}", status_code=303)


def _change_plan(db: Session, plant: Plant, typed: Mapping[str, str]) -> str:
    what, week = typed.get("do", "send"), whole_number(typed.get("week", ""))
    is_on_floor = typed.get("view") == View.FLOOR
    based_on = typed.get("based_on")
    if what == "take back":
        take_back(db, plant, week)
    elif what == "save":
        save_work(db, plant, week, typed, based_on)
    elif what == "send" and plant.game.kind == Kind.CLASS:
        send_plan(db, plant, week, typed, based_on)
        return "?sent=1" if is_on_floor else ""
    elif what == "send":
        save_work(db, plant, week, typed, based_on)
        report = play_week(db, plant, read_plan(typed, week, plant.company))
        ending = f"weeks/{report.week}/watch" if is_on_floor else ""
        return f"/{ending or f'reports/{report.week}'}"
    return ""


def _is_saved(plant: Plant, typed: Mapping[str, str]) -> bool:
    row = plant.plan_for(plant.game.week)
    work = {field: typed[field] for field in PLAN_FIELDS if field in typed}
    return row is not None and row.work == work


def _shown(plant: Plant, work: Mapping[str, str] | None) -> dict[str, str]:
    usual = values_from_plan(fill_in_plan(plant, plant.game.week, FillIn.REPEAT))
    return usual if work is None else values_from_work(work, usual)


def _sheet_of(request: Request, plant: Plant) -> Sheet:
    row = plant.plan_for(plant.game.week)
    work = row.work if row else None
    if work is not None:
        week, company = plant.game.week, plant.company
        is_open = not why_plan_is_closed(plant, week)
        is_checked = is_open and "check" in request.query_params
        return Sheet(
            values=_shown(plant, work),
            is_saved=True,
            mistakes=find_mistakes(work, week, company) if is_checked else {},
        )
    unsent = never_sent_work(plant)
    if unsent is not None and request.query_params.get("start") == "unsent":
        return Sheet(_shown(plant, unsent), is_chosen=True)
    return Sheet(_shown(plant, None), offers_unsent=unsent is not None)


def _show_plan(
    request: Request,
    plant: Plant,
    db: Database,
    sheet: Sheet,
    problem: Problem | None = None,
) -> Response:
    this_week = view_student_week(db, plant)
    status = 200
    if problem:
        status = 422 if isinstance(problem, PlanProblem) else 409
    facts: dict[str, object] = {}
    template = "classic/plan.html"
    if not problem and is_on_the_floor(request, plant):
        template = "look/plant/floor.html"
        page = view_floor_page(plant, this_week, sheet.values, sheet.mistakes)
        facts = {"floor": page, "was_just_sent": "sent" in request.query_params}
    return show_plant_page(
        request,
        template,
        plant,
        this_week,
        {
            **facts,
            "sheet": sheet,
            "missed_last_week": bool(what_was_filled_in(plant, plant.game.week - 1)),
            "amounts": {field: label.said() for field, label in AMOUNTS.items()},
            "boxes": BOX_LABELS,
            "longest": MOST_TYPED_IN_ONE_BOX,
            "is_open": this_week.can_plan,
            "based_on": mark_of(plant.plan_for(plant.game.week)),
            "problem": problem,
        },
        status_code=status,
    )
