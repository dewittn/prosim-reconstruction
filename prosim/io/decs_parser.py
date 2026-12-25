from pathlib import Path
from typing import TextIO

from prosim.models.decisions import Decisions, MachineDecision, PartOrders


class DECSParseError(Exception):
    def __init__(self, message: str, line_number: int | None = None) -> None:
        self.line_number = line_number
        if line_number is not None:
            message = f"Line {line_number}: {message}"
        super().__init__(message)


def _parse_line_values(line: str, expected: int, line_number: int) -> list[float]:
    parts = line.split()
    if len(parts) != expected:
        raise DECSParseError(
            f"Expected {expected} values, got {len(parts)}", line_number
        )

    try:
        return [float(p) for p in parts]
    except ValueError as e:
        raise DECSParseError(f"Invalid numeric value: {e}", line_number) from e


def parse_decs(source: str | Path | TextIO) -> Decisions:
    if isinstance(source, (str, Path)):
        with open(source, encoding="utf-8") as f:
            lines = f.read().splitlines()
    else:
        lines = source.read().splitlines()

    lines = [line.replace("\r", "") for line in lines]

    lines = [line for line in lines if line.strip()]

    if len(lines) < 11:
        raise DECSParseError(f"DECS file must have at least 11 lines, got {len(lines)}")

    header = _parse_line_values(lines[0], 6, 1)
    company_id = int(header[0])
    week = int(header[1])
    quality_budget = header[2]
    maintenance_budget = header[3]
    raw_materials_regular = header[4]
    raw_materials_expedited = header[5]

    part_values = _parse_line_values(lines[1], 3, 2)
    part_orders = PartOrders.from_list(part_values)

    machine_decisions: list[MachineDecision] = []
    for i, line in enumerate(lines[2:11], start=3):
        values = _parse_line_values(line, 4, i)
        operator_id = int(values[0])
        train_flag = int(values[1])
        part_type = int(values[2])
        scheduled_hours = values[3]

        machine_decisions.append(
            MachineDecision(
                operator_id=operator_id,
                send_for_training=(train_flag == 1),
                part_type=part_type,
                scheduled_hours=scheduled_hours,
            )
        )

    return Decisions(
        week=week,
        company_id=company_id,
        quality_budget=quality_budget,
        maintenance_budget=maintenance_budget,
        raw_materials_regular=raw_materials_regular,
        raw_materials_expedited=raw_materials_expedited,
        part_orders=part_orders,
        machine_decisions=machine_decisions,
    )


def write_decs(decisions: Decisions, destination: str | Path | TextIO) -> None:
    lines = []

    lines.append(
        f" {decisions.company_id:<13}"
        f"{decisions.week:<14}"
        f"{int(decisions.quality_budget):<14}"
        f"{int(decisions.maintenance_budget):<14}"
        f"{int(decisions.raw_materials_regular):<14}"
        f"{int(decisions.raw_materials_expedited)}"
    )

    lines.append(
        f" {int(decisions.part_orders.x_prime):<14}"
        f"{int(decisions.part_orders.y_prime):<14}"
        f"{int(decisions.part_orders.z_prime)}"
    )

    for md in decisions.machine_decisions:
        train_flag = 1 if md.send_for_training else 0
        lines.append(
            f" {md.operator_id:<14}"
            f"{train_flag:<14}"
            f"{md.part_type:<14}"
            f"{int(md.scheduled_hours)}"
        )

    content = "\n".join(lines) + "\n"

    if isinstance(destination, (str, Path)):
        with open(destination, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        destination.write(content)


class DECSParser:
    def __init__(self, strict: bool = True) -> None:
        self.strict = strict

    def parse_file(self, path: str | Path) -> Decisions:
        return parse_decs(path)

    def parse_directory(
        self, directory: str | Path, pattern: str = "DECS*.DAT"
    ) -> list[Decisions]:
        directory = Path(directory)
        decisions_list: list[Decisions] = []

        for file_path in sorted(directory.glob(pattern)):
            try:
                decisions = parse_decs(file_path)
                decisions_list.append(decisions)
            except DECSParseError as e:
                if self.strict:
                    raise DECSParseError(f"Error parsing {file_path}: {e}") from e

        for file_path in sorted(directory.glob(pattern.replace(".DAT", ".txt"))):
            try:
                decisions = parse_decs(file_path)
                decisions_list.append(decisions)
            except DECSParseError as e:
                if self.strict:
                    raise DECSParseError(f"Error parsing {file_path}: {e}") from e

        decisions_list.sort(key=lambda d: (d.company_id, d.week))

        return decisions_list

    def validate(self, decisions: Decisions) -> list[str]:
        warnings: list[str] = []

        operator_ids = [
            md.operator_id for md in decisions.machine_decisions if md.operator_id > 0
        ]
        if len(operator_ids) != len(set(operator_ids)):
            warnings.append("Duplicate operator IDs in decisions")

        if decisions.quality_budget == 0:
            warnings.append("Quality budget is zero (may increase reject rate)")

        return warnings
