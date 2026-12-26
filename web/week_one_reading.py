from typing import Any

from prosim.config.schema import get_default_config
from prosim.models.report import WeeklyReport
from web.games.crew import name_of
from web.games.walkthrough import Walkthrough
from web.games.week_one import worker_to_work_out
from web.report_view import ORDER_NAMES, MachineRow, ReportView


def view_reading(
    now: Walkthrough, view: ReportView, report: WeeklyReport
) -> dict[str, Any]:
    figures = {each.key: each.week for each in view.measures}
    return {
        "place": now.place,
        "answer": now.answer,
        "has_files": has_files(now),
        "worker": view_worker(report),
        "slowed": _most_slowed(view),
        "actual_cost": figures["actual_cost"],
        "standard_cost": figures["standard_cost"],
        "efficiency": figures["efficiency"],
        "raw_materials": view.stock[0].left,
        "products": {row.product: row.in_stock for row in view.ordered},
        "coming": [
            {
                "kind": row.kind,
                "what": ORDER_NAMES[row.kind].text,
                "week": row.week,
                "amount": row.amount,
            }
            for row in view.coming
        ],
    }


def has_files(now: Walkthrough) -> bool:
    return any(file.estimate is not None or file.note for file in now.files.values())


def view_worker(report: WeeklyReport) -> dict[str, Any]:
    row = worker_to_work_out(report)
    making = get_default_config().production
    return {
        "number": row.operator_id,
        "name": name_of(row.operator_id),
        "machine": row.machine_id,
        "makes": row.part_type,
        "good": round(row.production),
        "rejects": round(row.rejects),
        "hours": row.productive_hours,
        "rate": {**making.parts_rates, **making.assembly_rates}[row.part_type],
    }


def _most_slowed(view: ReportView) -> dict[str, Any]:
    rows: list[MachineRow] = [row for _, rows in view.departments for row in rows]
    machine, row = min(
        enumerate(rows, start=1), key=lambda each: each[1].hours_worked / each[1].hours
    )
    return {"machine": machine, "hours": row.hours, "hours_worked": row.hours_worked}
