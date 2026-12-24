from collections.abc import Sequence

from sqlalchemy.orm import Session

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.ai_player import create_ai_player
from prosim.engine.simulation import Simulation
from prosim.engine.validation import validate_decisions
from prosim.luck import new_seed
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.report import WeeklyReport
from web.games.classes import FIRST_WEEK, check_length, read_company_name
from web.games.links import new_key
from web.games.models import Game, Kind, Plan, Plant
from web.games.problems import (
    ClassPlansNotOpen,
    FieldProblem,
    GameOver,
    PlanProblem,
    Problem,
    WeekAlreadyRun,
    WeekNotOpen,
)
from web.games.saving import all_or_nothing, claim

SOLO_LENGTHS = (8, 16)
RIVAL_COMPANIES = {
    "conservative": "Steady & Sons",
    "balanced": "Midway Mfg.",
    "aggressive": "Overtime Inc.",
}
LARGEST_AMOUNT = 1_000_000_000


def start_solo(
    db: Session, company_name: str, weeks: int, rival_styles: Sequence[str]
) -> Plant:
    check_length(weeks, SOLO_LENGTHS)
    _check_rivals(rival_styles)
    rivals = [RIVAL_COMPANIES[style] for style in rival_styles]
    name = read_company_name(company_name, [*rivals])
    player = _solo_plant(1, name, key=new_key())
    game = Game(
        kind=Kind.SOLO,
        name=name,
        weeks=weeks,
        week=FIRST_WEEK,
        seed=new_seed(),
        plants=[
            player,
            *(
                _solo_plant(number, RIVAL_COMPANIES[style], rival_style=style)
                for number, style in enumerate(rival_styles, start=2)
            ),
        ],
    )
    with all_or_nothing(db):
        db.add(game)
    return player


def check_week_is_open(game: Game, week: int) -> None:
    if week != game.week or game.is_over:
        raise _why_not_played(game, week)


def play_week(db: Session, plant: Plant, decisions: Decisions) -> WeeklyReport:
    game, week = plant.game, decisions.week
    if game.kind != Kind.SOLO:
        raise ClassPlansNotOpen
    if week > game.weeks:
        raise _why_not_played(game, week)
    config = get_default_config()
    with all_or_nothing(db):
        if not claim(db, game, Game.week == week, weeks_to_add=1):
            raise _why_not_played(game, week)
        for each in game.plants:
            plan = (
                _check_plan(decisions, each, config)
                if each.id == plant.id
                else _rival_plan(each, game, config)
            )
            _finish_week(each, plan, game.seed, config)
        report = plant.company.latest_report
    assert report is not None
    return report


def _solo_plant(
    number: int, name: str, key: str | None = None, rival_style: str | None = None
) -> Plant:
    return Plant(
        number=number,
        company_name=name,
        key=key,
        rival_style=rival_style,
        company=Company.at_opening_week(number, name),
    )


def _check_rivals(styles: Sequence[str]) -> None:
    if not styles:
        raise FieldProblem("rivals", "Pick at least one rival.")
    if len(set(styles)) < len(styles) or not set(styles) <= set(RIVAL_COMPANIES):
        raise FieldProblem("rivals", "Pick each rival from the list, once.")


def _why_not_played(game: Game, week: int) -> Problem:
    if week < game.week:
        return WeekAlreadyRun(week)
    if game.is_over:
        return GameOver(game.weeks)
    return WeekNotOpen(week, game.week)


def _check_plan(decisions: Decisions, plant: Plant, config: ProsimConfig) -> Decisions:
    plan = decisions.model_copy(update={"company_id": plant.number})
    problems = [
        f"{error.field.split('.')[0].replace('_', ' ').capitalize()}: {error.message}"
        for error in validate_decisions(plan, plant.company, config=config).errors
    ]
    amounts = [
        plan.quality_budget,
        plan.maintenance_budget,
        plan.raw_materials_regular,
        plan.raw_materials_expedited,
        *plan.part_orders.model_dump().values(),
    ]
    if max(amounts) > LARGEST_AMOUNT:
        problems.append(f"{LARGEST_AMOUNT:,} is the most for one budget or order")
    if problems:
        raise PlanProblem(problems)
    return plan


def _rival_plan(rival: Plant, game: Game, config: ProsimConfig) -> Decisions:
    company = rival.company
    player = create_ai_player(rival.rival_style or "", company, game.weeks, config)
    plan = player.generate_decisions(company.current_week)
    if errors := validate_decisions(plan, company, config=config).errors:
        raise ValueError(f"The {rival.rival_style} plan was refused: {errors}")
    return plan


def _finish_week(
    plant: Plant, plan: Decisions, seed: int, config: ProsimConfig
) -> None:
    result = Simulation(config, seed).process_week(plant.company, plan)
    plant.company = result.updated_company
    plant.plans.append(Plan(week=plan.week, decisions_json=plan.model_dump_json()))
