import io
from dataclasses import asdict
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
from web.games.models import Plant
from web.games.problems import CompanyAlreadyNamed, FieldProblem, Problem
from web.games.running import settle
from web.games.snapshot import take_snapshot
from web.games.standings import student_standings
from web.student_week import (
    view_student_week,
    what_was_filled_in,
    why_plan_is_closed,
)

router = APIRouter()


def _settled_plant(key: str, db: Database) -> Plant:
    plant = find_plant(db, key)
    settle(db, plant.game)
    return plant


SettledPlant = Annotated[Plant, Depends(_settled_plant)]


def _plant_of(request: Request, plant: SettledPlant, db: Database) -> Plant:
    if request.method == "GET":
        record_visit(db, plant)
    return plant


OwnPlant = Annotated[Plant, Depends(_plant_of)]


@router.api_route("/s/{key}", methods=["GET", "HEAD"])
def plant_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if plant.company_name is None:
        return _naming_page(request, plant)
    return show_plant(request, plant, db)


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
    return back_to_plant(plant)


@router.api_route("/s/{key}/news", methods=["GET", "HEAD"])
def news(plant: SettledPlant, db: Database, week: str = "") -> dict[str, str]:
    return {
        "plant": view_student_week(db, plant).mark,
        "plan": why_plan_is_closed(plant, whole_number(week)),
    }


@router.api_route("/s/{key}/reports/{week}", methods=["GET", "HEAD"])
def report_page(request: Request, plant: OwnPlant, db: Database, week: str) -> Response:
    if plant.company_name is None:
        return back_to_plant(plant)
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
            "can_plan": view_student_week(db, plant).can_plan,
            "filled_in": what_was_filled_in(plant, report.week),
        },
    )


def back_to_plant(plant: Plant) -> Response:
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


def show_plant(
    request: Request, plant: Plant, db: Database, problem: Problem | None = None
) -> Response:
    snapshot = take_snapshot(db, plant.game)
    company = snapshot.seat(plant.number).company
    standings = student_standings(snapshot, plant.number)
    shows_all = request.query_params.get("standings") == "all"
    return get_templates(request).TemplateResponse(
        request,
        "pages/plant.html",
        {
            "plant": plant,
            "game": plant.game,
            "company": company,
            "this_week": view_student_week(db, plant),
            "standings": standings,
            "standings_shown": standings.rows if shows_all else standings.nearest,
            "chart_data": {**asdict(standings.chart), "picked": plant.number},
            "orders": customer_orders(company, plant.game.weeks),
            "weeks_to_truck": weeks_to_truck(plant.game.week),
            "problem": problem,
        },
        status_code=409 if problem else 200,
    )


def weeks_to_truck(week: int) -> int:
    return get_default_config().simulation.next_shipping_week(week) - week


def customer_orders(company: Company, last_week: int) -> list[DemandForecast]:
    forecasts = company.demand.forecasts
    last_truck = max(
        (each.shipping_week for each in forecasts if each.actual_demand is not None),
        default=0,
    )
    return sorted(
        (each for each in forecasts if last_truck <= each.shipping_week <= last_week),
        key=lambda each: (each.shipping_week, each.product_type),
    )
