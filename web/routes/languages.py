from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from web.dependencies import Database
from web.forms import Form, text, whole_number
from web.games.languages import choose_own_language
from web.games.models import Plant
from web.games.problems import FieldProblem
from web.games.sending import save_work
from web.routes.plan import FROM_OUR_SCRIPTS, answer_to_a_change
from web.routes.plant import OwnPlant, SettledPlant, back_to_plant, show_naming_page
from web.saying import settled_language
from web.translations import languages
from web.visitors import LANGUAGE_COOKIE, SECONDS_TO_KEEP_IT

router = APIRouter()

KEEP_FOR_GOOD = "public, max-age=31536000, immutable"
ASK_EACH_TIME = "no-cache"


@router.post("/language")
def choose_for_this_browser(form: Form) -> Response:
    answer = RedirectResponse("/", status_code=303)
    choice = text(form, "language")
    if choice in languages():
        answer.set_cookie(
            LANGUAGE_COOKIE,
            choice,
            max_age=SECONDS_TO_KEEP_IT,
            httponly=True,
            samesite="lax",
        )
    return answer


@router.api_route("/languages/{code}.js", methods=["GET", "HEAD"])
def words_for_scripts(code: str, v: str = "") -> Response:
    language = languages().get(code)
    if language is None:
        return Response(status_code=404)
    keeps = KEEP_FOR_GOOD if v == language.mark else ASK_EACH_TIME
    return Response(
        language.script,
        media_type="text/javascript",
        headers={"Cache-Control": keeps},
    )


@router.api_route("/s/{key}/language", methods=["GET", "HEAD"])
def back_from_the_choice(plant: OwnPlant) -> Response:
    return back_to_plant(plant)


@router.post("/s/{key}/language")
def choose_for_this_plant(
    request: Request, plant: SettledPlant, db: Database, form: Form
) -> Response:
    choice = text(form, "language")
    if FROM_OUR_SCRIPTS in request.headers:
        return _answer_to_scripts(plant, db, choice)
    if "based_on" in form and not plant.needs_name:
        return _keep_plan_and_choose(request, plant, db, form, choice)
    try:
        choose_own_language(db, plant, choice)
    except FieldProblem:
        pass
    if plant.needs_name:
        return show_naming_page(request, plant, typed=text(form, "company_name"))
    return RedirectResponse(_where_from(plant, form), status_code=303)


def _answer_to_scripts(plant: Plant, db: Database, choice: str) -> Response:
    try:
        choose_own_language(db, plant, choice)
    except FieldProblem as problem:
        return JSONResponse({"problem": problem.message}, 422)
    return JSONResponse({"language": settled_language().code})


def _keep_plan_and_choose(
    request: Request, plant: Plant, db: Database, form: Form, choice: str
) -> Response:
    typed = {field: text(form, field) for field in form}

    def change() -> str:
        week = whole_number(typed.get("week", ""))
        save_work(db, plant, week, typed, typed["based_on"])
        choose_own_language(db, plant, choice)
        return ""

    return answer_to_a_change(request, plant, db, typed, change)


def _where_from(plant: Plant, form: Form) -> str:
    home, here = f"/s/{plant.key}", text(form, "here")
    is_ours = here.startswith((f"{home}/", f"{home}?"))
    return here if is_ours else home
