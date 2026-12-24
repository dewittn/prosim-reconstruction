from fastapi import APIRouter
from fastapi.responses import RedirectResponse, Response

from web.forms import Form, text
from web.theme import DEFAULT_THEME, THEME_COOKIE_NAME, VALID_THEMES

router = APIRouter()

SECONDS_IN_A_YEAR = 60 * 60 * 24 * 365


@router.post("/theme")
def set_theme(form: Form) -> Response:
    theme, back = text(form, "theme"), text(form, "back")
    response = RedirectResponse(back if _is_on_this_site(back) else "/", 303)
    response.set_cookie(
        key=THEME_COOKIE_NAME,
        value=theme if theme in VALID_THEMES else DEFAULT_THEME,
        max_age=SECONDS_IN_A_YEAR,
        samesite="lax",
    )
    return response


def _is_on_this_site(address: str) -> bool:
    is_a_path = address.startswith("/") and not address.startswith("//")
    return is_a_path and address.isprintable() and "\\" not in address
