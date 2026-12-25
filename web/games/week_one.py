from collections.abc import Mapping
from contextlib import suppress
from typing import Annotated

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from prosim.config.schema import get_default_config
from prosim.models.company import Company
from prosim.models.decisions import Decisions
from prosim.models.opening import opening_plan, opening_report
from prosim.models.report import MachineProduction, WeeklyReport
from web.games.crew import CREW
from web.games.models import (
    Game,
    Kind,
    NamesShown,
    PlanningHelp,
    Plant,
    PlantView,
    View,
    WorkerFile,
    WorkerPace,
)
from web.games.plan_form import read_plan, values_from_plan
from web.games.plans import read_work
from web.games.problems import FieldProblem, NotWeekOneYet, PlanProblem
from web.games.worker_files import (
    HIGHEST_ESTIMATE,
    LONGEST_NOTE,
    LOWEST_ESTIMATE,
    check_changes,
)

ONLY_COMPANY = 1
PART_OF_THE_HOURS_SET = 0.5
LONGEST_LIST_OF_STEPS = 100
SHOWN, FILES = "shown", "files"
Sheet = dict[str, str]


class KeptFile(BaseModel):
    estimate: Annotated[
        int | None, Field(ge=LOWEST_ESTIMATE, le=HIGHEST_ESTIMATE, strict=True)
    ] = None
    note: Annotated[str, Field(max_length=LONGEST_NOTE)] = ""


KEPT_FILES = TypeAdapter(dict[int, KeptFile])
UNSAVED_FILES = TypeAdapter(dict[int, dict[str, str]])


def plan_of_week_1() -> Decisions:
    return opening_plan(opening_report(ONLY_COMPANY), get_default_config())


def last_machine() -> int:
    return len(plan_of_week_1().machine_decisions)


def starting_sheet() -> Sheet:
    plan, machine = plan_of_week_1(), last_machine()
    hours = plan.machine_decisions[-1].scheduled_hours * PART_OF_THE_HOURS_SET
    return {
        **values_from_plan(plan),
        "raw_materials_regular": "0",
        f"m{machine}_operator": "0",
        f"m{machine}_training": "0",
        f"m{machine}_hours": f"{hours:g}",
        SHOWN: "",
    }


def read_sheet(typed: Mapping[str, str]) -> Sheet:
    return {
        **starting_sheet(),
        **read_work(typed),
        SHOWN: typed.get(SHOWN, "")[:LONGEST_LIST_OF_STEPS],
    }


def files_on(sheet: Mapping[str, str]) -> dict[int, KeptFile]:
    try:
        files = KEPT_FILES.validate_json(sheet.get(FILES) or "{}")
    except ValidationError:
        return {}
    return {worker: files[worker] for worker in CREW if worker in files}


def change_file(
    files: Mapping[int, KeptFile], worker: int, typed: Mapping[str, str]
) -> KeptFile:
    estimate, note = typed.get("estimate"), typed.get("note")
    new_estimate = check_changes(worker, estimate, note)
    old = files.get(worker, KeptFile())
    return KeptFile(
        estimate=old.estimate if estimate is None else new_estimate,
        note=old.note if note is None else note,
    )


def with_unsaved(files: Mapping[int, KeptFile], unsaved: str) -> dict[int, KeptFile]:
    together = dict(files)
    try:
        typed = UNSAVED_FILES.validate_json(unsaved or "{}")
    except ValidationError:
        return together
    for worker, boxes in typed.items():
        for box, value in boxes.items():
            with suppress(FieldProblem):
                together[worker] = change_file(together, worker, {box: value})
    return together


def worker_to_work_out(report: WeeklyReport) -> MachineProduction:
    return next(
        row
        for row in report.production.all_machines
        if row.productive_hours == row.scheduled_hours
        and row.operator_id not in report.trained_workers
    )


def written(files: Mapping[int, KeptFile]) -> str:
    return KEPT_FILES.dump_json(dict(files)).decode()


def check_it_is_week_1(sheet: Mapping[str, str]) -> None:
    plan = plan_of_week_1()
    try:
        sent = read_plan(sheet, plan.week, Company.before_opening_week(ONLY_COMPANY))
    except PlanProblem as problem:
        raise NotWeekOneYet from problem
    if sent != plan:
        raise NotWeekOneYet


def plant_before_week_1(name: str, weeks: int, files: Mapping[int, KeptFile]) -> Plant:
    company = Company.before_opening_week(ONLY_COMPANY, name)
    return _stand_in(company, weeks, files)


def plant_after_week_1(name: str, weeks: int, files: Mapping[int, KeptFile]) -> Plant:
    company = Company.at_opening_week(ONLY_COMPANY, name)
    return _stand_in(company, weeks, files)


def _stand_in(company: Company, weeks: int, files: Mapping[int, KeptFile]) -> Plant:
    game = Game(
        kind=Kind.SOLO,
        name=company.name,
        weeks=weeks,
        week=company.current_week,
        names_shown=NamesShown.COMPANY,
        planning_help=PlanningHelp.SHOW,
        worker_pace=WorkerPace.SECRET,
        plant_view=PlantView.FLOOR,
    )
    return Plant(
        number=ONLY_COMPANY,
        company_name=company.name,
        company=company,
        view=View.FLOOR,
        watched_week=0,
        game=game,
        worker_files=[
            WorkerFile(worker=worker, estimate=file.estimate, note=file.note, saves=0)
            for worker, file in files.items()
        ],
    )
