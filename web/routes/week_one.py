from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from web.dependencies import Database, get_templates
from web.floor_page import FloorPage, view_floor_page
from web.forms import Form, text, whole_number
from web.games.classes import FIRST_WEEK
from web.games.crew import CREW
from web.games.filled_in import fill_in_plan
from web.games.links import find_plant
from web.games.models import FillIn, Plant
from web.games.plan_form import read_plan, values_from_plan
from web.games.problems import (
    FieldProblem,
    NotWeekOneYet,
    PlanChangedElsewhere,
    PlanProblem,
    Problem,
    WalkthroughOver,
    WeekAlreadyRun,
)
from web.games.snapshot import Snapshot
from web.games.solo import SOLO_LENGTHS
from web.games.student_forecasts import forecast_plan
from web.games.walkthrough import (
    Place,
    Stage,
    Walkthrough,
    keep_file,
    keep_place,
    keep_sheet,
    leave_walkthrough,
    note_watched,
    send_week_1,
    start_walkthrough,
    walkthrough_of,
)
from web.games.week_one import (
    FILES,
    change_file,
    check_it_is_week_1,
    files_on,
    last_machine,
    plan_of_week_1,
    plant_after_week_1,
    plant_before_week_1,
    read_sheet,
    starting_sheet,
    written,
)
from web.games.weeks_played import view_playback
from web.games.worker_files import estimates_of
from web.language_menu import menu_for_plant
from web.plan_sheet import Sheet
from web.report_view import view_report
from web.routes.plant import here_or, show_plant_page
from web.saying import settled_language
from web.student_hud import view_hud
from web.student_week import view_student_week
from web.week_one_reading import view_reading, view_worker

router = APIRouter()

PRACTICE = "/week-1"
PRACTICE_PLANT = "Practice plant"
IN_A_GAME = "/s/{key}/week-1"
READ = ["GET", "HEAD"]
ASKED_BY_SCRIPTS = {"forecast", "workers", "watched", "reading"}


@dataclass(frozen=True)
class Visit:
    home: str
    name: str
    weeks: int
    now: Walkthrough
    plant: Plant | None = None

    @property
    def is_practice(self) -> bool:
        return self.plant is None

    @property
    def way_out(self) -> str:
        return "/rules" if self.plant is None else f"/s/{self.plant.key}?offer=1"

    @property
    def after_week_1(self) -> Plant:
        return plant_after_week_1(self.name, self.weeks, self.now.files)

    def before_week_1(self, typed: Mapping[str, str]) -> Plant:
        files = files_on(typed) if self.is_practice else self.now.files
        return plant_before_week_1(self.name, self.weeks, files)


def _visit(request: Request, db: Database) -> Visit:
    key = request.path_params.get("key")
    if key is None:
        fresh = Walkthrough(stage=Stage.PLANNING, sheet=starting_sheet())
        return Visit(PRACTICE, PRACTICE_PLANT, SOLO_LENGTHS[0], fresh)
    plant = find_plant(db, key)
    now = walkthrough_of(plant)
    if now is None:
        raise WalkthroughOver(key)
    return Visit(
        f"/s/{key}/week-1", plant.shown_name, plant.game.weeks, now, plant=plant
    )


OnVisit = Annotated[Visit, Depends(_visit)]


def leave_week_1(request: Request, problem: Exception) -> Response:
    assert isinstance(problem, WalkthroughOver)
    asked = request.url.path.rpartition("/")[2]
    if asked == "news":
        over = {
            "plant": "over",
            "plan": problem.message,
            "saves": "0",
            "language": settled_language().code,
        }
        return JSONResponse(over)
    if request.method == "POST" and asked in ASKED_BY_SCRIPTS:
        return JSONResponse({"problem": problem.message}, 409)
    return _go_to(f"/s/{problem.key}")


def _go_to(address: str) -> Response:
    return RedirectResponse(address, status_code=303)


def show_offer(request: Request, plant: Plant) -> Response:
    now = walkthrough_of(plant)
    if now is None or (
        now.stage != Stage.OFFERED and "offer" not in request.query_params
    ):
        return _go_to(f"/s/{plant.key}/week-1")
    return get_templates(request).TemplateResponse(
        request,
        "look/plant/offer.html",
        {
            "plant": plant,
            "game": plant.game,
            "home": f"/s/{plant.key}/week-1",
            "languages": menu_for_plant(plant, f"/s/{plant.key}?offer=1"),
        },
    )


@router.post(IN_A_GAME)
def choose(visit: OnVisit, db: Database, form: Form) -> Response:
    plant, what = visit.plant, text(form, "do")
    assert plant is not None
    if what == "start":
        start_walkthrough(db, plant)
        return _go_to(visit.home)
    if what == "leave":
        leave_walkthrough(db, plant, text(form, "files"))
    return _go_to(f"/s/{plant.key}")


@router.api_route(PRACTICE, methods=READ)
@router.api_route(IN_A_GAME, methods=READ)
def floor_of_week_1(request: Request, visit: OnVisit, db: Database) -> Response:
    now = visit.now
    if now.stage == Stage.OFFERED:
        assert visit.plant is not None
        return _go_to(f"/s/{visit.plant.key}")
    if now.stage != Stage.PLANNING:
        return _go_to(_after_sending(visit))
    sheet = Sheet(now.sheet, is_saved=now.saves > 0)
    return _show_floor(request, visit, db, sheet, now.saves)


def _after_sending(visit: Visit) -> str:
    now = visit.now
    if now.stage != Stage.WATCHED:
        return f"{visit.home}/watch"
    return f"{visit.home}/{'file' if now.place == Place.FILE else 'report'}"


@router.post(f"{PRACTICE}/plan")
@router.post(f"{IN_A_GAME}/plan")
def change_plan(request: Request, visit: OnVisit, db: Database, form: Form) -> Response:
    typed = {field: text(form, field) for field in form}
    try:
        sheet, saves = _keep(visit, db, typed)
    except PlanProblem as problem:
        refused = Sheet(starting_sheet(), mistakes=problem.mistakes)
        return _show_floor(request, visit, db, refused, visit.now.saves, problem)
    except (PlanChangedElsewhere, WeekAlreadyRun) as problem:
        overtaken = Sheet(
            read_sheet(typed), was_changed=isinstance(problem, PlanChangedElsewhere)
        )
        now = visit.now.saves
        return _show_floor(request, visit, db, overtaken, now, problem)
    kept = Sheet(sheet, is_saved=True)
    if typed.get("do") != "send":
        return _show_floor(request, visit, db, kept, saves)
    try:
        if visit.plant:
            send_week_1(db, visit.plant)
        else:
            check_it_is_week_1(sheet)
    except Problem as problem:
        if isinstance(problem, WalkthroughOver):
            raise
        return _show_floor(request, visit, db, kept, saves, problem)
    return _go_to(f"{visit.home}/watch")


def _keep(
    visit: Visit, db: Session, typed: Mapping[str, str]
) -> tuple[dict[str, str], int]:
    if visit.plant is None:
        return {**read_sheet(typed), FILES: written(files_on(typed))}, 0
    now = keep_sheet(db, visit.plant, typed, typed.get("based_on", ""))
    return now.sheet, now.saves


@router.post(f"{PRACTICE}/forecast")
@router.post(f"{IN_A_GAME}/forecast")
def forecast(visit: OnVisit, form: Form) -> Response:
    typed = {field: text(form, field) for field in form}
    try:
        plant = visit.before_week_1(typed)
        plan = read_plan(typed, plant.game.week, plant.company)
    except PlanProblem as problem:
        wrong = {"problem": problem.message, "mistakes": problem.mistakes}
        return JSONResponse(wrong, 422)
    foreseen = forecast_plan(plant.company, plan, estimates_of(plant))
    return JSONResponse(asdict(foreseen))


@router.post(f"{PRACTICE}/workers")
@router.post(f"{IN_A_GAME}/workers")
def change_worker_file(visit: OnVisit, db: Database, form: Form) -> Response:
    typed = {field: text(form, field) for field in form}
    worker = whole_number(typed.get("worker", ""))
    in_the_tab = files_on(typed)
    try:
        if visit.plant:
            file = keep_file(db, visit.plant, worker, typed)
        else:
            file = change_file(in_the_tab, worker, typed)
    except FieldProblem as problem:
        mistakes = {problem.field: problem.message}
        return JSONResponse({"problem": problem.message, "mistakes": mistakes}, 422)
    answer: dict[str, Any] = {
        "file": {"worker": worker, **file.model_dump(), "mark": "0"}
    }
    if visit.is_practice:
        answer["files"] = written({**in_the_tab, worker: file})
    return JSONResponse(answer)


@router.post(f"{IN_A_GAME}/reading")
def note_place(visit: OnVisit, db: Database, form: Form) -> Response:
    assert visit.plant is not None
    place = text(form, "place")
    if place not in set(Place):
        return JSONResponse({"problem": "There's no such place."}, 422)
    try:
        keep_place(db, visit.plant, Place(place), text(form, "answer"))
    except NotWeekOneYet as problem:
        return JSONResponse({"problem": problem.message}, 409)
    return JSONResponse({"place": place})


@router.api_route(f"{PRACTICE}/news", methods=READ)
@router.api_route(f"{IN_A_GAME}/news", methods=READ)
def news(visit: OnVisit, db: Database, week: str = "") -> dict[str, str]:
    is_open = visit.now.stage == Stage.PLANNING and week != str(FIRST_WEEK)
    plant = visit.before_week_1({}) if is_open else visit.after_week_1
    return {
        "plant": view_student_week(db, plant).mark,
        "plan": "" if is_open else WeekAlreadyRun(1).message,
        "saves": str(visit.now.saves),
        "language": settled_language().code,
    }


@router.post(f"{PRACTICE}/watched")
@router.post(f"{IN_A_GAME}/watched")
def watched(visit: OnVisit, db: Database) -> Response:
    if visit.plant:
        note_watched(db, visit.plant)
    return JSONResponse({"watched_week": 1})


@router.api_route(f"{PRACTICE}/watch", methods=READ)
@router.api_route(f"{IN_A_GAME}/watch", methods=READ)
def watch_week_1(request: Request, visit: OnVisit, db: Database) -> Response:
    if not _can_see_results(visit):
        return _go_to(visit.home)
    plant = visit.after_week_1
    report = plant.company.reports[0]
    return _show(
        request,
        "look/plant/watch.html",
        visit,
        db,
        plant,
        {
            "shown_week": report.week,
            "played": {"week": asdict(view_playback(plant, report)), "names": CREW},
            "next_page": f"{visit.home}/report",
        },
    )


@router.api_route(f"{PRACTICE}/report", methods=READ)
@router.api_route(f"{IN_A_GAME}/report", methods=READ)
def report_of_week_1(request: Request, visit: OnVisit, db: Database) -> Response:
    if not _can_see_results(visit):
        return _go_to(visit.home)
    plant = visit.after_week_1
    report = plant.company.reports[0]
    view = view_report(plant, report, Snapshot(plant.game, []))
    return _show(
        request,
        "look/plant/report.html",
        visit,
        db,
        plant,
        {
            "view": view,
            "reading": view_reading(visit.now, view, report),
            "crew": CREW,
            "report": report,
            "shown_week": report.week,
            "weeks_played": [report.week],
        },
    )


@router.api_route(f"{PRACTICE}/file", methods=READ)
@router.api_route(f"{IN_A_GAME}/file", methods=READ)
def file_after_week_1(request: Request, visit: OnVisit, db: Database) -> Response:
    if not _can_see_results(visit):
        return _go_to(visit.home)
    plant, now = visit.after_week_1, visit.now
    plan = fill_in_plan(plant, plant.game.week, FillIn.REPEAT)
    sheet = _with_files(visit, Sheet(values_from_plan(plan)))
    page = view_floor_page(
        plant, view_student_week(db, plant), sheet.values, sheet.mistakes
    )
    worker = view_worker(plant.company.reports[0])
    week_1 = {
        "home": visit.home,
        "place": now.place,
        "answer": now.answer,
        "worker": worker,
        "is_practice": visit.is_practice,
    }
    facts: dict[str, Any] = {
        "floor": replace(page, facts={**page.facts, "week_1": week_1}),
        "sheet": sheet,
        "is_open": False,
        "based_on": "0",
    }
    return _show(request, "look/plant/floor.html", visit, db, plant, facts)


def _can_see_results(visit: Visit) -> bool:
    return visit.is_practice or visit.now.stage.has_results


def _with_files(visit: Visit, sheet: Sheet) -> Sheet:
    if visit.is_practice:
        return replace(sheet, values={FILES: "{}", **sheet.values})
    return sheet


def _show_floor(
    request: Request,
    visit: Visit,
    db: Session,
    sheet: Sheet,
    saves: int,
    problem: Problem | None = None,
) -> Response:
    sheet = _with_files(visit, sheet)
    plant = visit.before_week_1(sheet.values)
    this_week = view_student_week(db, plant)
    page = view_floor_page(plant, this_week, sheet.values, sheet.mistakes)
    facts: dict[str, Any] = {
        "floor": _with_the_guide(page),
        "sheet": sheet,
        "is_open": True,
        "based_on": str(saves),
        "problem": problem,
        "is_closed": isinstance(problem, WeekAlreadyRun),
    }
    return _show(request, "look/plant/floor.html", visit, db, plant, facts)


def _with_the_guide(page: FloorPage) -> FloorPage:
    plan, machine = plan_of_week_1(), last_machine()
    week_1 = {
        "plan": values_from_plan(plan),
        "start": starting_sheet(),
        "machine": machine,
        "worker": plan.machine_decisions[-1].operator_id,
    }
    return replace(page, facts={**page.facts, "week_1": week_1})


def _show(
    request: Request,
    page: str,
    visit: Visit,
    db: Session,
    plant: Plant,
    facts: dict[str, Any],
) -> Response:
    this_week = view_student_week(db, plant)
    hud = view_hud(plant, this_week)
    common = {
        "guide": visit,
        "hud": replace(hud, who="Practice") if visit.is_practice else hud,
        "without_scripts": visit.way_out,
        "languages": menu_for_plant(visit.plant, here_or(request, visit.home))
        if visit.plant
        else None,
    }
    return show_plant_page(
        request, page, plant, this_week, {**common, **facts}, home=visit.home
    )
