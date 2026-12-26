from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from prosim.config.schema import get_default_config
from web.dependencies import Database, get_templates
from web.forms import Form, text, texts, whole_number
from web.games.classes import CLASS_LENGTHS, USUAL_CLASS_LENGTH, start_class
from web.games.problems import FieldProblem
from web.games.solo import RIVAL_COMPANIES, SOLO_LENGTHS, start_solo
from web.language_menu import has_languages, menu_for_visitor, names_of_languages
from web.saying import language_now
from web.translations import languages

router = APIRouter()

TRUCKS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
GROUPS = {1: "one worker", 2: "two workers"}


@router.api_route("/", methods=["GET", "HEAD"])
def front_page(request: Request) -> Response:
    return get_templates(request).TemplateResponse(
        request, "look/front.html", {"languages": menu_for_visitor()}
    )


@router.get("/class/new")
def new_class(request: Request) -> Response:
    return _class_form(request)


@router.post("/class/new")
def create_class(request: Request, db: Database, form: Form) -> Response:
    name = text(form, "name")
    students = text(form, "students")
    weeks = whole_number(text(form, "weeks") or str(USUAL_CLASS_LENGTH))
    chosen = languages().get(text(form, "language"), language_now())
    language = chosen.code
    try:
        game = start_class(db, name, students, weeks, text(form, "time_zone"), language)
    except FieldProblem as problem:
        return _class_form(
            request,
            problem,
            name=name,
            students=students,
            weeks=weeks,
            language=language,
        )
    return RedirectResponse(f"/t/{game.teacher_key}/students", status_code=303)


@router.get("/solo/new")
def new_solo(request: Request) -> Response:
    return _solo_form(request)


@router.post("/solo/new")
def create_solo(request: Request, db: Database, form: Form) -> Response:
    company_name = text(form, "company_name")
    weeks = whole_number(text(form, "weeks"))
    chosen = texts(form, "rivals")
    try:
        plant = start_solo(
            db,
            company_name,
            weeks,
            chosen,
            has_a_guide=True,
            language=language_now().code,
        )
    except FieldProblem as problem:
        return _solo_form(
            request, problem, company_name=company_name, weeks=weeks, chosen=chosen
        )
    return RedirectResponse(f"/s/{plant.key}", status_code=303)


def class_choices() -> dict[int, str]:
    return {
        weeks: _length(weeks) + (" (usual)" if weeks == USUAL_CLASS_LENGTH else "")
        for weeks in CLASS_LENGTHS
    }


def solo_choices() -> dict[int, str]:
    return {
        weeks: f"{weeks} weeks, a full course"
        if weeks == USUAL_CLASS_LENGTH
        else _length(weeks)
        for weeks in SOLO_LENGTHS
    }


def _length(weeks: int) -> str:
    trucks = weeks // get_default_config().simulation.shipping_frequency
    return f"{weeks} weeks, {TRUCKS.get(trucks, trucks)} trucks"


def rival_habits(style: str) -> str:
    plan = get_default_config().rivals[style]
    trained = GROUPS.get(plan.trainees_per_week, "the whole crew")
    return (
        f"Runs a machine {plan.most_hours:g} hours a week at most."
        f" Trains {trained} at a time."
    )


def _class_form(
    request: Request, problem: FieldProblem | None = None, **typed: Any
) -> Response:
    page = {
        "name": "",
        "students": "",
        "weeks": USUAL_CLASS_LENGTH,
        "language": language_now().code,
        "languages": names_of_languages() if has_languages() else {},
        **typed,
    }
    return get_templates(request).TemplateResponse(
        request,
        "look/new_class.html",
        {**page, "lengths": class_choices(), "problem": problem},
        status_code=422 if problem else 200,
    )


def _solo_form(
    request: Request, problem: FieldProblem | None = None, **typed: Any
) -> Response:
    page = {
        "company_name": "",
        "weeks": SOLO_LENGTHS[0],
        "chosen": list(RIVAL_COMPANIES),
        **typed,
    }
    rivals = [
        {"style": style, "company": company, "habits": rival_habits(style)}
        for style, company in RIVAL_COMPANIES.items()
    ]
    return get_templates(request).TemplateResponse(
        request,
        "look/new_solo.html",
        {**page, "lengths": solo_choices(), "rivals": rivals, "problem": problem},
        status_code=422 if problem else 200,
    )
