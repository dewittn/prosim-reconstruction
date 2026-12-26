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
from web.saying import language_now, say, say_count, to_say
from web.translations import languages
from web.wording import listed

router = APIRouter()

TRUCKS = {
    2: to_say("two trucks"),
    3: to_say("three trucks"),
    4: to_say("four trucks"),
    5: to_say("five trucks"),
    6: to_say("six trucks"),
}
GROUPS_IN_TRAINING = {
    1: to_say("Trains one worker at a time."),
    2: to_say("Trains two workers at a time."),
}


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
        weeks: say("{length} (usual)", length=_length(weeks))
        if weeks == USUAL_CLASS_LENGTH
        else _length(weeks)
        for weeks in CLASS_LENGTHS
    }


def solo_choices() -> dict[int, str]:
    return {
        weeks: listed([_weeks(weeks), say("a full course")])
        if weeks == USUAL_CLASS_LENGTH
        else _length(weeks)
        for weeks in SOLO_LENGTHS
    }


def _length(weeks: int) -> str:
    trucks = weeks // get_default_config().simulation.shipping_frequency
    in_words = TRUCKS.get(trucks)
    return listed(
        [
            _weeks(weeks),
            in_words.said()
            if in_words
            else say_count("{count} truck", "{count} trucks", trucks),
        ]
    )


def _weeks(weeks: int) -> str:
    return say_count("{count} week", "{count} weeks", weeks)


def rival_habits(style: str) -> str:
    plan = get_default_config().rivals[style]
    group = GROUPS_IN_TRAINING.get(plan.trainees_per_week)
    hours = say_count(
        "Runs a machine {count} hour a week at most.",
        "Runs a machine {count} hours a week at most.",
        plan.most_hours,
        count=f"{plan.most_hours:g}",
    )
    trains = group.said() if group else say("Trains the whole crew at a time.")
    return f"{hours} {trains}"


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
