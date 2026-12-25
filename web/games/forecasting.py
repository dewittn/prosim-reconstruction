from functools import cache

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.report import MachineProduction

SMALLEST_SHORTAGE = 0.01


@cache
def rules_without_breakdowns() -> ProsimConfig:
    never = {"probability_per_machine_per_week": 0.0}
    return get_default_config().merge({"equipment": {"repair": never}})


def what_ran_out(machine: MachineProduction) -> str | None:
    return machine.ran_out_of if machine.hours_short > SMALLEST_SHORTAGE else None
