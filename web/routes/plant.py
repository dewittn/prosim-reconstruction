from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from prosim.io.printed_report import printed_report
from prosim.models.report import WeeklyReport
from web.dependencies import Database, get_templates
from web.forms import Form, text, whole_number
from web.games.classes import name_company
from web.games.crew import CREW
from web.games.links import find_plant, new_key, record_visit
from web.games.models import Kind, Plant, View
from web.games.plans import mark_of
from web.games.problems import CompanyAlreadyNamed, FieldProblem, GameOver, Problem
from web.games.running import settle
from web.games.snapshot import take_snapshot
from web.games.standings import student_standings
from web.games.views import can_switch, shown_view
from web.games.weeks_played import view_week_played
from web.language_menu import menu_for_plant
from web.report_view import view_report
from web.saying import say_on_the_report, settled_language
from web.standings_view import view_road
from web.student_head import view_head
from web.student_hud import report_link, view_hud, watch_link
from web.student_week import (
    StudentWeek,
    view_student_week,
    weeks_without_a_plan,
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
    except (CompanyAlreadyNamed, GameOver):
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
        "language": settled_language().code,
    }


@router.api_route("/s/{key}/reports", methods=["GET", "HEAD"])
def look_back(plant: OwnPlant, week: str = "") -> Response:
    if plant.needs_name:
        return back_to_plant(plant)
    chosen = whole_number(week) or plant.game.week - 1
    return RedirectResponse(f"/s/{plant.key}/reports/{chosen}", status_code=303)


@router.api_route("/s/{key}/reports/{week}", methods=["GET", "HEAD"])
def report_page(request: Request, plant: OwnPlant, db: Database, week: str) -> Response:
    if plant.needs_name:
        return back_to_plant(plant)
    company = plant.company
    report = company.get_report(whole_number(week))
    facts: dict[str, object] = {}
    if report and is_on_the_floor(request, plant):
        snapshot = take_snapshot(db, plant.game)
        is_latest = report.week == plant.game.week - 1
        facts = {
            "view": view_report(plant, report, snapshot),
            "plan_page": f"/s/{plant.key}{'?stay=1' if is_latest else ''}",
            "watch_link": watch_link(plant, report.week),
            "crew": CREW,
        }
    return show_plant_page(
        request,
        _look(request, plant, "report.html"),
        plant,
        view_student_week(db, plant),
        {
            **facts,
            "report": _as_printed(plant, report) if report else "",
            "shown_week": report.week if report else 0,
            "weeks_played": [each.week for each in company.reports],
            "filled_in": what_was_filled_in(plant, report.week) if report else "",
        },
        here=f"/reports/{whole_number(week)}",
        status_code=200 if report else 404,
    )


def _as_printed(plant: Plant, report: WeeklyReport) -> str:
    is_last = report.week == plant.game.weeks
    return printed_report(report, is_last, translate=say_on_the_report)


@router.api_route("/s/{key}/weeks/{week}/watch", methods=["GET", "HEAD"])
def watch_page(request: Request, plant: OwnPlant, db: Database, week: str) -> Response:
    if plant.needs_name:
        return back_to_plant(plant)
    number = whole_number(week)
    played = view_week_played(plant, number)
    if played is None or not is_on_the_floor(request, plant):
        return RedirectResponse(report_link(plant, number), status_code=303)
    return show_plant_page(
        request,
        "look/plant/watch.html",
        plant,
        view_student_week(db, plant),
        {
            "shown_week": number,
            "filled_in": what_was_filled_in(plant, number),
            "played": {"week": asdict(played), "names": CREW},
            "next_page": report_link(plant, number),
            "plan_page": f"/s/{plant.key}?stay=1",
            "without_scripts": f"/s/{plant.key}?view={View.CLASSIC}",
        },
        here=f"/reports/{number}",
    )


@router.api_route("/s/{key}/standings", methods=["GET", "HEAD"])
def standings_page(request: Request, plant: OwnPlant, db: Database) -> Response:
    if plant.needs_name:
        return back_to_plant(plant)
    return show_standings(request, plant, db)


def show_standings(
    request: Request, plant: Plant, db: Database, problem: Problem | None = None
) -> Response:
    standings = student_standings(take_snapshot(db, plant.game), plant.number)
    is_classic_ending = plant.game.is_over and not is_on_the_floor(request, plant)
    shows_all = request.query_params.get("show") == "all"
    return show_plant_page(
        request,
        _look(request, plant, "standings.html"),
        plant,
        view_student_week(db, plant),
        {
            "standings": standings,
            "road": view_road(standings),
            "standings_shown": standings.rows if shows_all else standings.nearest,
            "chart_data": {**asdict(standings.chart), "picked": plant.number},
            "problem": problem,
            "not_sent": weeks_without_a_plan(plant) if plant.game.is_over else [],
            "next_game": next_game(plant),
        },
        here="/game" if is_classic_ending else "/standings",
        status_code=409 if problem else 200,
    )


def to_standings(request: Request, plant: Plant) -> Response:
    asked = f"?{request.url.query}" if "view" in request.query_params else ""
    return RedirectResponse(f"/s/{plant.key}/standings{asked}", status_code=303)


def next_game(plant: Plant) -> str:
    can_play_again = plant.game.kind == Kind.SOLO and plant.game.is_over
    return new_key() if can_play_again else ""


def is_on_the_floor(request: Request, plant: Plant) -> bool:
    return shown_view(plant, request.query_params.get("view")) == View.FLOOR


def _look(request: Request, plant: Plant, page: str) -> str:
    folder = "look/plant" if is_on_the_floor(request, plant) else "classic"
    return f"{folder}/{page}"


def show_plant_page(
    request: Request,
    page: str,
    plant: Plant,
    this_week: StudentWeek,
    facts: dict[str, object],
    here: str = "",
    status_code: int = 200,
    home: str = "",
) -> Response:
    home = home or f"/s/{plant.key}"
    common = {
        "plant": plant,
        "game": plant.game,
        "home": home,
        "here": f"{home}{here}",
        "head": view_head(plant),
        "hud": view_hud(plant, this_week),
        "can_switch": can_switch(plant),
        "without_scripts": f"?{request.url.include_query_params(view=View.CLASSIC.value).query}",
        "this_week": this_week,
        "languages": menu_for_plant(plant, here_or(request, f"{home}{here}"))
        if plant.key
        else None,
    }
    return get_templates(request).TemplateResponse(
        request, page, {**common, **facts}, status_code=status_code
    )


def here_or(request: Request, page: str) -> str:
    if request.method == "POST":
        return page
    query = request.url.query
    return f"{request.url.path}?{query}" if query else request.url.path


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
        {
            "plant": plant,
            "problem": problem,
            "company_name": typed,
            "languages": menu_for_plant(plant, f"/s/{plant.key}"),
        },
        status_code=422 if problem else 200,
    )
