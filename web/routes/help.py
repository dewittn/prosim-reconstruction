from fastapi import APIRouter, Request
from fastapi.responses import Response

from web.dependencies import get_templates

router = APIRouter()


@router.get("/help")
def help_page(request: Request) -> Response:
    return get_templates(request).TemplateResponse(request, "pages/help.html")
