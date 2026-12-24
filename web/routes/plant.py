import io
from collections.abc import Mapping
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from prosim.config.schema import get_default_config
from prosim.io.rept_parser import write_rept_human_readable
from prosim.models.company import Company
from prosim.models.orders import DemandForecast
from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.classes import name_company
from web.games.links import find_plant, record_visit
from web.games.models import Kind, Plant
from web.games.plan_form import read_plan, starting_values, worker_choices
from web.games.plans import last_plan
from web.games.problems import (
    ClassPlansNotOpen,
    CompanyAlreadyNamed,
    FieldProblem,
    GameOver,
    PlanProblem,
    Problem,
    WeekAlreadyRun,
    WeekNotOpen,
)
from web.games.running import settle
from web.games.snapshot import take_snapshot
from web.games.solo import check_week_is_open, play_week
from web.games.standings import student_standings

router = APIRouter()


def _plant_of(key: str, request: Request, db: Database) -> Plant:
    plant = find_plant(db, key)
    settle(db, plant.game)
    if request.method == "GET":
        record_visit(db, plant)
    return plant


OwnPlant = Annotated[Plant, Depends(_plant_of)]


@router.api_route("/s/{key}", methods=["GET", "HEAD"])
def plant_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if plant.company_name is None:
        return _naming_page(request, plant)
    return _dashboard(request, plant, db)


@router.post("/s/{key}")
def choose_company_name(
    request: Request, plant: OwnPlant, db: Database, form: Form
) -> Response:
    typed = text(form, "company_name")
    try:
        name_company(db, plant, typed)
    except CompanyAlreadyNamed:
        pass
    except FieldProblem as problem:
        return _naming_page(request, plant, problem, typed)
    return _back_to_plant(plant)


@router.api_route("/s/{key}/plan", methods=["GET", "HEAD"])
def plan_form(request: Request, plant: OwnPlant) -> Response:
    if not _can_plan(plant):
        return _back_to_plant(plant)
    company = plant.company
    values = starting_values(company, last_plan(plant))
    return _plan_page(request, plant, company, values)


@router.post("/s/{key}/plan")
def send_plan(request: Request, plant: OwnPlant, db: Database, form: Form) -> Response:
    if plant.game.kind == Kind.CLASS:
        return _dashboard(request, plant, db, ClassPlansNotOpen())
    typed = {field: text(form, field) for field in form}
    week = whole_number(text(form, "week"))
    company = plant.company
    try:
        check_week_is_open(plant.game, week)
        report = play_week(db, plant, read_plan(typed, week, company))
    except PlanProblem as problem:
        return _plan_page(request, plant, company, typed, problem)
    except (GameOver, WeekAlreadyRun, WeekNotOpen) as problem:
        return _dashboard(request, plant, db, problem)
    return RedirectResponse(f"/s/{plant.key}/reports/{report.week}", status_code=303)


@router.api_route("/s/{key}/reports/{week}", methods=["GET", "HEAD"])
def report_page(request: Request, plant: OwnPlant, week: str) -> Response:
    if plant.company_name is None:
        return _back_to_plant(plant)
    report = plant.company.get_report(whole_number(week))
    if report is None:
        return get_templates(request).TemplateResponse(
            request, "pages/no_report.html", {"plant": plant}, status_code=404
        )
    printed = io.StringIO()
    write_rept_human_readable(report, printed)
    return get_templates(request).TemplateResponse(
        request,
        "pages/report.html",
        {
            "plant": plant,
            "week": report.week,
            "report": printed.getvalue(),
            "can_plan": _can_plan(plant),
        },
    )


def _can_plan(plant: Plant) -> bool:
    return plant.game.kind == Kind.SOLO and not plant.game.is_over


def _back_to_plant(plant: Plant) -> Response:
    return RedirectResponse(f"/s/{plant.key}", status_code=303)


def _naming_page(
    request: Request,
    plant: Plant,
    problem: FieldProblem | None = None,
    typed: str = "",
) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "look/name_company.html",
        {"plant": plant, "problem": problem, "company_name": typed},
        status_code=422 if problem else 200,
    )


def _dashboard(
    request: Request, plant: Plant, db: Database, problem: Problem | None = None
) -> Response:
    snapshot = take_snapshot(db, plant.game)
    company = snapshot.seat(plant.number).company
    return get_templates(request).TemplateResponse(
        request,
        "pages/plant.html",
        {
            "plant": plant,
            "game": plant.game,
            "company": company,
            "standings": student_standings(snapshot, plant.number).rows,
            "orders": _customer_orders(company, plant.game.weeks),
            "weeks_to_truck": _weeks_to_truck(plant.game.week),
            "can_plan": _can_plan(plant),
            "problem": problem,
        },
        status_code=409 if problem else 200,
    )


def _plan_page(
    request: Request,
    plant: Plant,
    company: Company,
    values: Mapping[str, str],
    problem: PlanProblem | None = None,
) -> Response:
    week = plant.game.week
    return get_templates(request).TemplateResponse(
        request,
        "pages/plan.html",
        {
            "plant": plant,
            "game": plant.game,
            "company": company,
            "orders": _customer_orders(company, plant.game.weeks),
            "weeks_to_truck": _weeks_to_truck(week),
            "values": values,
            "workers": worker_choices(company.workforce),
            "problem": problem,
        },
        status_code=422 if problem else 200,
    )


def _weeks_to_truck(week: int) -> int:
    return get_default_config().simulation.next_shipping_week(week) - week


def _customer_orders(company: Company, last_week: int) -> list[DemandForecast]:
    forecasts = company.demand.forecasts
    last_truck = max(
        (each.shipping_week for each in forecasts if each.actual_demand is not None),
        default=0,
    )
    return sorted(
        (each for each in forecasts if last_truck <= each.shipping_week <= last_week),
        key=lambda each: (each.shipping_week, each.product_type),
    )
