import re
from types import SimpleNamespace

import pytest
from starlette.datastructures import FormData

from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision
from web.app import app
from web.routes.game import (
    _read_machine_decision,
    _starting_values,
    _worker_choices,
)


def render_decisions_page(previous: Decisions | None) -> str:
    company = Company.at_opening_week(company_id=1, name="Test")
    template = app.state.templates.env.get_template("pages/decisions.html")
    return template.render(
        request=SimpleNamespace(state=SimpleNamespace(theme="academic")),
        url_for=lambda name, path: path,
        game=SimpleNamespace(company_name="Test", max_weeks=16, session_id="test"),
        company=company,
        week=2,
        weeks_until_shipping=2,
        values=_starting_values(company, previous),
        worker_choices=_worker_choices(company.workforce),
        errors=[],
        warnings=[],
    )


def hours_shown(page: str) -> list[float]:
    fields = re.findall(r'name="m\d_hours".*?value="([^"]*)"', page, re.DOTALL)
    return [float(value) for value in fields]


@pytest.mark.parametrize("machine_off", [1, 9])
def test_a_machine_that_is_off_stays_off(machine_off) -> None:
    hours = [0.0 if machine == machine_off else 45.0 for machine in range(1, 10)]
    previous = Decisions(
        week=1,
        company_id=1,
        quality_budget=750.0,
        maintenance_budget=500.0,
        machine_decisions=[
            MachineDecision(operator_id=machine, part_type=1, scheduled_hours=h)
            for machine, h in enumerate(hours, start=1)
        ],
    )

    assert hours_shown(render_decisions_page(previous)) == hours


def test_a_first_plan_starts_at_40_hours() -> None:
    assert hours_shown(render_decisions_page(None)) == [40.0] * 9


def test_a_trainee_keeps_the_hours_from_the_form() -> None:
    form = FormData(
        {
            "m3_operator": "7",
            "m3_training": "1",
            "m3_part_type": "2",
            "m3_hours": "45",
        }
    )

    assert _read_machine_decision(form, 3) == MachineDecision(
        operator_id=7, send_for_training=True, part_type=2, scheduled_hours=45.0
    )
