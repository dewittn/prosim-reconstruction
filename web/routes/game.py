"""
Game management routes for PROSIM web interface.

Handles game creation, listing, viewing, deletion,
decision entry, and week processing.
"""

import logging
from collections.abc import Mapping, Sequence

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError
from sqlalchemy.orm import Session
from starlette.datastructures import FormData

from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.operators import Workforce
from web.database.models import GameSession
from web.database.session import get_db
from web.dependencies import (
    get_templates,
    set_session_cookie,
)
from web.services.game_service import get_game_service
from web.services.simulation_service import get_simulation_service
from web.services.teacher_service import get_teacher_service

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def index(
    request: Request,
    db: Session = Depends(get_db),
):
    """Landing page - show list of existing games."""
    templates = get_templates(request)
    game_service = get_game_service()

    games = game_service.list_games(db)

    return templates.TemplateResponse(
        request,
        "pages/index.html",
        {
            "games": games,
        },
    )


@router.get("/new", response_class=HTMLResponse)
async def new_game_form(request: Request):
    """Show the new game creation form."""
    templates = get_templates(request)

    return templates.TemplateResponse(
        request,
        "pages/new_game.html",
        {},
    )


@router.post("/new")
async def create_game(
    request: Request,
    company_name: str = Form(...),
    max_weeks: int = Form(default=16),
    random_seed: int | None = Form(default=None),
    db: Session = Depends(get_db),
):
    """Create a new game and redirect to it."""
    game_service = get_game_service()

    # Create the game
    db_game = game_service.create_game(
        db=db,
        company_name=company_name,
        max_weeks=max_weeks,
        random_seed=random_seed,
    )

    # Redirect to the game view
    response = RedirectResponse(
        url=f"/game/{db_game.session_id}",
        status_code=303,  # See Other - for POST redirect
    )

    # Set session cookie
    set_session_cookie(response, db_game.session_id)

    return response


@router.get("/game/{session_id}", response_class=HTMLResponse)
async def game_view(
    request: Request,
    session_id: str,
    db: Session = Depends(get_db),
):
    """Main game dashboard view."""
    templates = get_templates(request)
    game_service = get_game_service()

    # Get game from database
    db_game = db.query(GameSession).filter(GameSession.session_id == session_id).first()

    if not db_game:
        return templates.TemplateResponse(
            request,
            "pages/not_found.html",
            {"message": "Game not found"},
            status_code=404,
        )

    # Get the full game state
    game_state = game_service.get_game_state(db_game)
    company = game_state.get_company(1)
    config = game_service.get_config(db_game)

    # Get decision history for reports
    decisions = game_service.get_decisions_history(db, db_game)

    return templates.TemplateResponse(
        request,
        "pages/game.html",
        {
            "game": db_game,
            "game_state": game_state,
            "company": company,
            "weeks_until_shipping": get_simulation_service().weeks_until_shipping(
                db_game.current_week
            ),
            "config": config,
            "decisions": decisions,
        },
    )


@router.delete("/game/{session_id}")
async def delete_game(
    session_id: str,
    db: Session = Depends(get_db),
):
    """Delete a game session."""
    game_service = get_game_service()

    db_game = db.query(GameSession).filter(GameSession.session_id == session_id).first()

    if db_game:
        game_service.delete_game(db, db_game)

    # For HTMX, return empty response to remove element
    return HTMLResponse(content="", status_code=200)


@router.get("/game/{session_id}/reports/{week}", response_class=HTMLResponse)
async def view_report(
    request: Request,
    session_id: str,
    week: int,
    db: Session = Depends(get_db),
):
    """View a weekly report in authentic PROSIM format.

    Uses the original report format verified against week1.txt and report.doc
    from the 2004 course materials. This is exactly what students saw.
    """
    import io

    from prosim.io.rept_parser import write_rept_human_readable

    templates = get_templates(request)
    game_service = get_game_service()

    # Get game from database
    db_game = db.query(GameSession).filter(GameSession.session_id == session_id).first()

    if not db_game:
        return templates.TemplateResponse(
            request,
            "pages/not_found.html",
            {"message": "Game not found"},
            status_code=404,
        )

    # Get the full game state and find the report
    game_state = game_service.get_game_state(db_game)
    company = game_state.get_company(1)

    report = company.get_report(week)
    if not report:
        return templates.TemplateResponse(
            request,
            "pages/not_found.html",
            {"message": f"Report for week {week} not found"},
            status_code=404,
        )

    # Generate authentic PROSIM report format
    output = io.StringIO()
    write_rept_human_readable(report, output)
    report_text = output.getvalue()

    return templates.TemplateResponse(
        request,
        "pages/report.html",
        {
            "game": db_game,
            "week": week,
            "report_text": report_text,
        },
    )


def _decisions_page(
    request: Request,
    db_game: GameSession,
    company: Company,
    values: Mapping[str, str],
    errors: Sequence[object] = (),
    warnings: Sequence[object] = (),
    status_code: int = 200,
) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "pages/decisions.html",
        {
            "game": db_game,
            "company": company,
            "week": company.current_week,
            "weeks_until_shipping": get_simulation_service().weeks_until_shipping(
                company.current_week
            ),
            "values": values,
            "worker_choices": _worker_choices(company.workforce),
            "errors": errors,
            "warnings": warnings,
        },
        status_code=status_code,
    )


def _worker_choices(workforce: Workforce) -> dict[str, str]:
    on_payroll = {
        str(number): f"{worker.display_name} ({worker.efficiency:.0%})"
        for number, worker in sorted(workforce.operators.items())
    }
    can_be_hired = {
        str(number): f"Operator {number} (new hire)" for number in workforce.hireable
    }
    return {"0": "Nobody", **on_payroll, **can_be_hired}


def _starting_values(company: Company, last_plan: Decisions | None) -> dict[str, str]:
    values = {
        f"m{machine}_operator": str(worker)
        for machine, worker in company.usual_workers.items()
    }
    if last_plan is None:
        return values
    values |= {
        "quality_budget": str(last_plan.quality_budget),
        "maintenance_budget": str(last_plan.maintenance_budget),
        "raw_materials_regular": str(last_plan.raw_materials_regular),
        "raw_materials_expedited": str(last_plan.raw_materials_expedited),
        "part_orders_x": str(last_plan.part_orders.x_prime),
        "part_orders_y": str(last_plan.part_orders.y_prime),
        "part_orders_z": str(last_plan.part_orders.z_prime),
    }
    for machine, row in enumerate(last_plan.machine_decisions, start=1):
        values[f"m{machine}_training"] = "1" if row.send_for_training else "0"
        values[f"m{machine}_part_type"] = str(row.part_type)
        values[f"m{machine}_hours"] = str(row.scheduled_hours)
    return values


@router.get("/game/{session_id}/decisions", response_class=HTMLResponse)
async def decisions_form(
    request: Request,
    session_id: str,
    db: Session = Depends(get_db),
) -> Response:
    game_service = get_game_service()

    db_game = db.query(GameSession).filter(GameSession.session_id == session_id).first()

    if not db_game:
        return _game_not_found(request)

    if not db_game.is_active or db_game.is_complete:
        return RedirectResponse(
            url=f"/game/{session_id}",
            status_code=303,
        )

    company = game_service.get_game_state(db_game).companies[1]
    history = game_service.get_decisions_history(db, db_game)
    last_plan = None
    if history and history[-1].decisions_json:
        try:
            last_plan = Decisions.model_validate_json(history[-1].decisions_json)
        except ValidationError as problem:
            logger.warning(
                "Could not read last week's plan for %s: %s", session_id, problem
            )

    return _decisions_page(
        request, db_game, company, _starting_values(company, last_plan)
    )


def _game_not_found(request: Request) -> Response:
    return get_templates(request).TemplateResponse(
        request,
        "pages/not_found.html",
        {"message": "Game not found"},
        status_code=404,
    )


def _read_machine_decision(form: FormData, machine_id: int) -> MachineDecision:
    def read(field: str, default: int) -> str:
        return str(form.get(f"m{machine_id}_{field}", default))

    return MachineDecision(
        operator_id=int(read("operator", 0)),
        send_for_training=read("training", 0) == "1",
        part_type=int(read("part_type", 1)),
        scheduled_hours=float(read("hours", 0)),
    )


def _read_plan(form: FormData, week: int, company: Company) -> Decisions:
    def read(field: str) -> float:
        return float(str(form.get(field, 0)))

    return Decisions(
        week=week,
        company_id=company.company_id,
        quality_budget=read("quality_budget"),
        maintenance_budget=read("maintenance_budget"),
        raw_materials_regular=read("raw_materials_regular"),
        raw_materials_expedited=read("raw_materials_expedited"),
        part_orders=PartOrders(
            x_prime=read("part_orders_x"),
            y_prime=read("part_orders_y"),
            z_prime=read("part_orders_z"),
        ),
        machine_decisions=[
            _read_machine_decision(form, machine_id)
            for machine_id in company.machines.machines
        ],
    )


def _describe_form_problem(problem: ValueError) -> list[dict[str, str]]:
    if isinstance(problem, ValidationError):
        return [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
            }
            for error in problem.errors()
        ]
    return [{"field": "form", "message": str(problem)}]


@router.post("/game/{session_id}/decisions")
async def submit_decisions(
    request: Request,
    session_id: str,
    db: Session = Depends(get_db),
) -> Response:
    game_service = get_game_service()
    simulation_service = get_simulation_service()

    db_game = db.query(GameSession).filter(GameSession.session_id == session_id).first()

    if not db_game:
        return _game_not_found(request)

    if not db_game.is_active or db_game.is_complete:
        return RedirectResponse(
            url=f"/game/{session_id}",
            status_code=303,
        )

    game_state = game_service.get_game_state(db_game)
    company = game_state.companies[1]
    week = company.current_week
    form = await request.form()
    submitted = {field: str(value) for field, value in form.items()}

    try:
        decisions = _read_plan(form, week, company)
    except ValueError as problem:
        return _decisions_page(
            request,
            db_game,
            company,
            submitted,
            errors=_describe_form_problem(problem),
            status_code=422,
        )

    validation = simulation_service.validate_decisions(decisions, company)
    if not validation.valid:
        return _decisions_page(
            request,
            db_game,
            company,
            submitted,
            errors=validation.errors,
            warnings=validation.warnings,
            status_code=422,
        )

    try:
        result = simulation_service.process_week(
            company=company,
            decisions=decisions,
            random_seed=game_state.random_seed,
        )
        game_service.record_decision(db, db_game, decisions, result.weekly_report)
        game_service.update_game(
            db_game, game_state.finish_week(result.updated_company)
        )
        get_teacher_service().advance_competitors(db, db_game)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(
            "Simulation error for game %s week %d: %s", db_game.game_id, week, e
        )
        return _decisions_page(
            request,
            db_game,
            company,
            submitted,
            errors=[{"field": "simulation", "message": f"Simulation error: {e}"}],
            status_code=500,
        )

    return RedirectResponse(
        url=f"/game/{session_id}/reports/{week}",
        status_code=303,
    )


@router.get("/help", response_class=HTMLResponse)
async def help_page(request: Request):
    """Game help and documentation page."""
    templates = get_templates(request)

    return templates.TemplateResponse(
        request,
        "pages/help.html",
    )
