from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.machines import CODES_BY_PRODUCT, product_for
from prosim.models.opening import trained_in_opening_week
from web.games.models import FillIn, Plant
from web.games.plans import last_plan


def fill_in_plan(plant: Plant, week: int, how: FillIn) -> Decisions:
    company = plant.company
    last = last_plan(plant) or _opening_plan(company)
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


def _opening_plan(company: Company) -> Decisions:
    report = company.reports[0]
    trained = trained_in_opening_week()
    budgets = report.weekly_costs.overhead
    return Decisions(
        week=report.week,
        company_id=company.company_id,
        quality_budget=budgets.quality_planning,
        maintenance_budget=budgets.plant_maintenance,
        machine_decisions=[
            MachineDecision(
                operator_id=row.operator_id,
                send_for_training=row.operator_id in trained,
                part_type=CODES_BY_PRODUCT[product_for(row.part_type)],
                scheduled_hours=row.scheduled_hours,
            )
            for row in sorted(
                report.production.all_machines, key=lambda row: row.machine_id
            )
        ],
    )
