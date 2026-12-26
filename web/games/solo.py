import hashlib
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.engine.ai_player import create_ai_player
from prosim.engine.simulation import Simulation
from prosim.engine.validation import validate_decisions
from prosim.luck import new_seed
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.report import WeeklyReport
from web.games import clock
from web.games.classes import FIRST_WEEK, check_length, read_company_name
from web.games.links import find_plant, new_key
from web.games.models import Game, Kind, Plant, View
from web.games.plans import check_plan, start_row, why_not_open
from web.games.problems import FieldProblem, GameNotOver
from web.games.saving import all_or_nothing, claim
from web.games.walkthrough import offer_walkthrough
from web.games.worker_files import estimates_of
from web.saying import say

SOLO_LENGTHS = (8, 16)
RIVAL_COMPANIES = {
    "conservative": "Steady & Sons",
    "balanced": "Midway Mfg.",
    "aggressive": "Overtime Inc.",
}


def start_solo(
    db: Session,
    company_name: str,
    weeks: int,
    rival_styles: Sequence[str],
    key: str = "",
    view: str = View.FLOOR,
    has_a_guide: bool = False,
    language: str | None = None,
) -> Plant:
    check_length(weeks, SOLO_LENGTHS)
    _check_rivals(rival_styles)
    rivals = [RIVAL_COMPANIES[style] for style in rival_styles]
    name = read_company_name(company_name, [*rivals])
    player = _solo_plant(1, name, key=key or new_key(), view=view)
    player.language = language
    if has_a_guide:
        offer_walkthrough(player)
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


def play_again(db: Session, finished: Plant, press: str) -> Plant:
    game = finished.game
    if game.kind != Kind.SOLO or not game.is_over:
        raise GameNotOver
    key = _key_of_next_game(finished, press)
    started = db.scalar(select(Plant).where(Plant.key == key))
    if started:
        return started
    rivals = [plant.rival_style for plant in game.plants if plant.rival_style]
    name = finished.shown_name
    try:
        return start_solo(
            db,
            name,
            game.weeks,
            rivals,
            key,
            finished.view,
            language=finished.language,
        )
    except IntegrityError:
        return find_plant(db, key)


def _key_of_next_game(finished: Plant, press: str) -> str:
    if not press:
        return new_key()
    return hashlib.sha256(f"{finished.key} {press}".encode()).hexdigest()[:32]


def play_week(db: Session, plant: Plant, decisions: Decisions) -> WeeklyReport:
    game, week = plant.game, decisions.week
    if game.kind != Kind.SOLO:
        raise ValueError("Only a solo game runs when a plan is sent.")
    if week > game.weeks:
        raise why_not_open(game, week)
    config = get_default_config()
    with all_or_nothing(db):
        if not claim(db, game, Game.week == week, week=Game.week + 1):
            raise why_not_open(game, week)
        for each in game.plants:
            plan = (
                check_plan(decisions, each, config)
                if each.id == plant.id
                else _rival_plan(each, game, config)
            )
            _finish_week(each, plan, game.seed, config)
        report = plant.company.latest_report
    assert report is not None
    return report


def _solo_plant(
    number: int,
    name: str,
    key: str | None = None,
    rival_style: str | None = None,
    view: str = View.FLOOR,
) -> Plant:
    return Plant(
        number=number,
        company_name=name,
        key=key,
        rival_style=rival_style,
        view=view,
        company=Company.at_opening_week(number, name),
    )


def _check_rivals(styles: Sequence[str]) -> None:
    if not styles:
        raise FieldProblem("rivals", say("Pick at least one rival."))
    if len(set(styles)) < len(styles) or not set(styles) <= set(RIVAL_COMPANIES):
        raise FieldProblem("rivals", say("Pick each rival from the list, once."))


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
    row = start_row(plant, plan.week)
    row.decisions = plan
    row.sent_at = clock.now()
    row.estimates = estimates_of(plant)
