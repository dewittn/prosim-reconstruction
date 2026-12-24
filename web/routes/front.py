from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from prosim.config.schema import get_default_config
from web.database.session import get_db
from web.dependencies import get_templates
from web.forms import Form, text, texts, whole_number
from web.games.classes import USUAL_CLASS_LENGTH, start_class
from web.games.problems import FieldProblem
from web.games.solo import RIVAL_COMPANIES, start_solo

router = APIRouter()

Database = Annotated[Session, Depends(get_db)]

CLASS_CHOICES = {
    12: "12 weeks, three trucks",
    16: "16 weeks, four trucks (usual)",
    20: "20 weeks, five trucks",
    24: "24 weeks, six trucks",
}
SOLO_CHOICES = {8: "8 weeks, two trucks", 16: "16 weeks, a full course"}
GROUPS = {1: "one worker", 2: "two workers"}


@router.get("/")
def front_page(request: Request) -> Response:
    return get_templates(request).TemplateResponse(request, "look/front.html")


@router.get("/class/new")
def new_class(request: Request) -> Response:
    return _class_form(request)


@router.post("/class/new")
def create_class(request: Request, db: Database, form: Form) -> Response:
    name = text(form, "name")
    students = text(form, "students")
    weeks = whole_number(text(form, "weeks") or str(USUAL_CLASS_LENGTH))
    try:
        game = start_class(db, name, students, weeks)
    except FieldProblem as problem:
        return _class_form(request, problem, name=name, students=students, weeks=weeks)
    return RedirectResponse(f"/t/{game.teacher_key}", status_code=303)


@router.get("/solo/new")
def new_solo(request: Request) -> Response:
    return _solo_form(request)


@router.post("/solo/new")
def create_solo(request: Request, db: Database, form: Form) -> Response:
    company_name = text(form, "company_name")
    weeks = whole_number(text(form, "weeks"))
    chosen = texts(form, "rivals")
    try:
        plant = start_solo(db, company_name, weeks, chosen)
    except FieldProblem as problem:
        return _solo_form(
            request, problem, company_name=company_name, weeks=weeks, chosen=chosen
        )
    return RedirectResponse(f"/s/{plant.key}", status_code=303)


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
    page = {"name": "", "students": "", "weeks": USUAL_CLASS_LENGTH, **typed}
    return get_templates(request).TemplateResponse(
        request,
        "look/new_class.html",
        {**page, "lengths": CLASS_CHOICES, "problem": problem},
        status_code=422 if problem else 200,
    )


def _solo_form(
    request: Request, problem: FieldProblem | None = None, **typed: Any
) -> Response:
    page = {"company_name": "", "weeks": 8, "chosen": list(RIVAL_COMPANIES), **typed}
    rivals = [
        {"style": style, "company": company, "habits": rival_habits(style)}
        for style, company in RIVAL_COMPANIES.items()
    ]
    return get_templates(request).TemplateResponse(
        request,
        "look/new_solo.html",
        {**page, "lengths": SOLO_CHOICES, "rivals": rivals, "problem": problem},
        status_code=422 if problem else 200,
    )
