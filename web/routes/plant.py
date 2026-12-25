from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from prosim.io.printed_report import printed_report
from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.classes import name_company
from web.games.links import find_plant, record_visit
from web.games.models import Plant
from web.games.plans import mark_of
from web.games.problems import CompanyAlreadyNamed, FieldProblem, Problem
from web.games.running import settle
from web.games.snapshot import take_snapshot
from web.games.standings import student_standings
from web.student_head import view_head
from web.student_week import (
    StudentWeek,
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
        return show_naming_page(request, plant, problem, typed)
    return back_to_plant(plant)


@router.api_route("/s/{key}/news", methods=["GET", "HEAD"])
def news(plant: SettledPlant, db: Database, week: str = "") -> dict[str, str]:
    return {
        "plant": view_student_week(db, plant).mark,
        "plan": why_plan_is_closed(plant, whole_number(week)),
        "saves": mark_of(plant.plan_for(plant.game.week)),
    }


@router.api_route("/s/{key}/reports", methods=["GET", "HEAD"])
def look_back(plant: OwnPlant, week: str = "") -> Response:
    if plant.company_name is None:
        return back_to_plant(plant)
    chosen = whole_number(week) or plant.game.week - 1
    return RedirectResponse(f"/s/{plant.key}/reports/{chosen}", status_code=303)


@router.api_route("/s/{key}/reports/{week}", methods=["GET", "HEAD"])
def report_page(request: Request, plant: OwnPlant, db: Database, week: str) -> Response:
    if plant.company_name is None:
        return back_to_plant(plant)
    company = plant.company
    report = company.get_report(whole_number(week))
    return show_plant_page(
        request,
        "classic/report.html",
        plant,
        view_student_week(db, plant),
        {
            "report": printed_report(report) if report else "",
            "shown_week": report.week if report else 0,
            "weeks_played": [each.week for each in company.reports],
            "filled_in": what_was_filled_in(plant, report.week) if report else "",
        },
        status_code=200 if report else 404,
    )


@router.api_route("/s/{key}/standings", methods=["GET", "HEAD"])
def standings_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if plant.company_name is None:
        return back_to_plant(plant)
    return show_standings(request, plant, db)


def show_standings(
    request: Request, plant: Plant, db: Database, problem: Problem | None = None
) -> Response:
    standings = student_standings(take_snapshot(db, plant.game), plant.number)
    shows_all = request.query_params.get("show") == "all"
    return show_plant_page(
        request,
        "classic/standings.html",
        plant,
        view_student_week(db, plant),
        {
            "standings": standings,
            "standings_shown": standings.rows if shows_all else standings.nearest,
            "chart_data": {**asdict(standings.chart), "picked": plant.number},
            "problem": problem,
        },
        status_code=409 if problem else 200,
    )


def show_plant_page(
    request: Request,
    page: str,
    plant: Plant,
    this_week: StudentWeek,
    facts: dict[str, object],
    status_code: int = 200,
) -> Response:
    common = {
        "plant": plant,
        "game": plant.game,
        "home": f"/s/{plant.key}",
        "head": view_head(plant),
        "this_week": this_week,
    }
    return get_templates(request).TemplateResponse(
        request, page, {**common, **facts}, status_code=status_code
    )


def back_to_plant(plant: Plant) -> Response:
    return RedirectResponse(f"/s/{plant.key}", status_code=303)


def show_naming_page(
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
