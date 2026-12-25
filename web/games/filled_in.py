from prosim.config.schema import get_default_config
from prosim.models.decisions import Decisions, PartOrders
from prosim.models.opening import opening_plan
from web.games.models import FillIn, Plant
from web.games.plans import last_plan


def fill_in_plan(plant: Plant, week: int, how: FillIn) -> Decisions:
    rules = get_default_config()
    last = last_plan(plant) or opening_plan(plant.company.reports[0], rules)
    plan = last.model_copy(
        update={
            "week": week,
            "company_id": plant.number,
            "raw_materials_regular": 0.0,
            "raw_materials_expedited": 0.0,
            "part_orders": PartOrders(),
        }
    )
    return _stand_idle(plan) if how == FillIn.IDLE else plan


def _stand_idle(plan: Decisions) -> Decisions:
    nobody = {"operator_id": 0, "scheduled_hours": 0.0, "send_for_training": False}
    return plan.model_copy(
        update={
            "quality_budget": 0.0,
            "maintenance_budget": 0.0,
            "machine_decisions": [
                row.model_copy(update=nobody) for row in plan.machine_decisions
            ],
        }
    )
