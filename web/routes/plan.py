from collections.abc import Mapping

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.models import Kind, Plant
from web.games.plan_form import (
    read_plan,
    starting_values,
    values_from_work,
    worker_choices,
)
from web.games.plans import PLAN_FIELDS, last_plan, mark_of, never_sent_work
from web.games.problems import PlanChangedElsewhere, PlanProblem, Problem
from web.games.sending import save_work, send_plan, take_back
from web.games.solo import play_week
from web.routes.plant import (
    OwnPlant,
    back_to_plant,
    customer_orders,
    show_plant,
    weeks_to_truck,
)
from web.student_week import view_student_week

router = APIRouter()


@router.api_route("/s/{key}/plan", methods=["GET", "HEAD"])
def plan_form(request: Request, plant: OwnPlant, db: Database) -> Response:
    is_open = view_student_week(db, plant).can_plan
    if not is_open or plant.company_name is None:
        return back_to_plant(plant)
    row = plant.plan_for(plant.game.week)
    own_work, unsent = row.work if row else None, never_sent_work(plant)
    if own_work is not None:
        unsent = None
    starts_from_unsent = unsent and request.query_params.get("start") == "unsent"
    work = unsent if starts_from_unsent else own_work
    values = starting_values(plant.company, last_plan(plant))
    if work is not None:
        values = values_from_work(work, values)
    return _show_plan(
        request,
        plant,
        values,
        is_saved=work is not None and not starts_from_unsent,
        offers_unsent=bool(unsent) and not starts_from_unsent,
    )


@router.post("/s/{key}/plan")
def change_plan(
    request: Request, plant: OwnPlant, db: Database, form: Form
) -> Response:
    if plant.company_name is None:
        return back_to_plant(plant)
    typed = {field: text(form, field) for field in form}
    try:
        next_page = _change_plan(db, plant, typed)
    except (PlanProblem, PlanChangedElsewhere) as problem:
        return _show_plan(
            request, plant, typed, _is_saved(plant, typed), problem=problem
        )
    except Problem as problem:
        return show_plant(request, plant, db, problem)
    return RedirectResponse(f"/s/{plant.key}{next_page}", status_code=303)


def _change_plan(db: Session, plant: Plant, typed: Mapping[str, str]) -> str:
    what, week = typed.get("do", "send"), whole_number(typed.get("week", ""))
    based_on = typed.get("based_on")
    if what == "take back":
        take_back(db, plant, week)
        return "/plan"
    if what == "save":
        save_work(db, plant, week, typed, based_on)
        return "/plan"
    if what != "send":
        return ""
    if plant.game.kind == Kind.CLASS:
        send_plan(db, plant, week, typed, based_on)
        return ""
    save_work(db, plant, week, typed, based_on)
    report = play_week(db, plant, read_plan(typed, week, plant.company))
    return f"/reports/{report.week}"


def _is_saved(plant: Plant, typed: Mapping[str, str]) -> bool:
    row = plant.plan_for(plant.game.week)
    work = {field: typed[field] for field in PLAN_FIELDS if field in typed}
    return row is not None and row.work == work


def _show_plan(
    request: Request,
    plant: Plant,
    values: Mapping[str, str],
    is_saved: bool,
    offers_unsent: bool = False,
    problem: PlanProblem | PlanChangedElsewhere | None = None,
) -> Response:
    game, company = plant.game, plant.company
    row = plant.plan_for(game.week)
    was_changed = isinstance(problem, PlanChangedElsewhere)
    return get_templates(request).TemplateResponse(
        request,
        "pages/plan.html",
        {
            "plant": plant,
            "game": game,
            "company": company,
            "orders": customer_orders(company, game.weeks),
            "weeks_to_truck": weeks_to_truck(game.week),
            "values": values,
            "workers": worker_choices(company.workforce),
            "based_on": mark_of(row),
            "is_saved": is_saved,
            "offers_unsent": offers_unsent,
            "was_changed": was_changed,
            "problem": problem,
        },
        status_code=409 if was_changed else 422 if problem else 200,
    )
