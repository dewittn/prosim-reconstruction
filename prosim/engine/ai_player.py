from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.company import Company
from prosim.models.decisions import Decisions, MachineDecision, PartOrders
from prosim.models.machines import CODES_BY_PRODUCT, Machine, product_for

NOBODY = 0


@dataclass
class _Run:
    machine: Machine
    worker: int
    pace: float
    item: str
    rate: float
    setup_hours: float
    hours: float = 0.0

    @property
    def output(self) -> float:
        return max(0.0, self.hours - self.setup_hours) * self.rate * self.pace


def parts_needed(
    products: Mapping[str, float],
    in_stock: Mapping[str, float],
    recipes: Mapping[str, Mapping[str, int]],
) -> dict[str, float]:
    needed: dict[str, float] = {}
    for product, units in products.items():
        for part, each in recipes[product].items():
            needed[part] = needed.get(part, 0.0) + units * each
    return {
        part: max(0.0, units - in_stock.get(part, 0.0))
        for part, units in needed.items()
    }


class AIPlayer:
    def __init__(
        self,
        strategy: str,
        company: Company,
        last_week: int,
        config: ProsimConfig | None = None,
    ):
        self.strategy = strategy
        self.company = company
        self.last_week = last_week
        self.config = config or get_default_config()
        self.style = self.config.rivals[strategy]
        self.paces = _paces_seen(company, self.config)
        self.good_share = 1 - _reject_share_seen(company)

    def generate_decisions(self, week: int) -> Decisions:
        rules = self.config.production
        products_now, products_next = self._products_wanted(week)
        assembly_crew, parts_crew = self._crews()
        stock = self._parts_on_hand(week)

        parts_runs = self._staff_parts(parts_crew, stock, products_now, products_next)
        use_each_week = _material_for(parts_runs, rules.raw_materials_per_part)
        self._shorten_to_fit(
            parts_runs, rules.raw_materials_per_part, self._material_due_by(week)
        )
        use_this_week = _material_for(parts_runs, rules.raw_materials_per_part)
        new_parts = {
            part: units * self.good_share
            for part, units in _output_by_item(parts_runs).items()
        }

        assembly_runs = self._staff(
            self.company.machines.assembly_machines,
            assembly_crew,
            products_now,
            rules.assembly_rates,
        )
        parts_left = self._fit_assembly_to_parts(assembly_runs, stock, new_parts)
        rush, regular = self._material_orders(week, use_this_week, use_each_week)

        return Decisions(
            week=week,
            company_id=self.company.company_id,
            quality_budget=self.style.quality_budget,
            maintenance_budget=self.style.maintenance_budget,
            raw_materials_regular=regular,
            raw_materials_expedited=rush,
            part_orders=self._part_orders(week, products_next, parts_left, new_parts),
            machine_decisions=self._machine_rows(week, [*parts_runs, *assembly_runs]),
        )

    def _staff_parts(
        self,
        crew: list[int],
        stock: Mapping[str, float],
        products_now: Mapping[str, float],
        products_next: Mapping[str, float],
    ) -> list[_Run]:
        rules = self.config.production
        products = {
            product: units + products_next[product]
            for product, units in products_now.items()
        }
        parts = parts_needed(products, stock, rules.bom)
        return self._staff(
            self.company.machines.parts_machines,
            crew,
            {part: units / self.good_share for part, units in parts.items()},
            rules.parts_rates,
        )

    def _part_orders(
        self,
        week: int,
        products_next: Mapping[str, float],
        parts_left: Mapping[str, float],
        new_parts: Mapping[str, float],
    ) -> PartOrders:
        if self._weeks_in_use(week, "purchased_parts") == 0:
            return PartOrders()
        rules = self.config.production
        on_hand = {
            part: left + new_parts.get(part, 0.0) for part, left in parts_left.items()
        }
        to_buy = parts_needed(products_next, on_hand, rules.bom)
        return PartOrders.from_list(
            [float(round(to_buy[part])) for part in rules.parts_rates]
        )

    def _machine_rows(self, week: int, runs: list[_Run]) -> list[MachineDecision]:
        trainees = self._trainees(week, [run.worker for run in runs])
        return [
            MachineDecision(
                operator_id=run.worker,
                send_for_training=run.worker in trainees,
                part_type=CODES_BY_PRODUCT[product_for(run.item)],
                scheduled_hours=run.hours,
            )
            for run in sorted(runs, key=lambda run: run.machine.machine_id)
        ]

    def _fit_assembly_to_parts(
        self,
        runs: list[_Run],
        stock: Mapping[str, float],
        new_parts: Mapping[str, float],
    ) -> dict[str, float]:
        rules = self.config.production
        usable = {
            part: units + new_parts.get(part, 0.0) * rules.share_of_new_parts_usable
            for part, units in stock.items()
        }
        for part in rules.part_shortage_order:
            users = {
                product: recipe[part]
                for product, recipe in rules.bom.items()
                if part in recipe
            }
            self._shorten_to_fit(runs, users, usable[part])
        used = parts_needed(_output_by_item(runs), {}, rules.bom)
        return {
            part: max(0.0, units - used.get(part, 0.0))
            for part, units in usable.items()
        }

    def _products_wanted(self, week: int) -> tuple[dict[str, float], dict[str, float]]:
        weeks_between_trucks = self.config.simulation.shipping_frequency
        demand = self.company.demand
        truck = self.config.simulation.next_shipping_week(week)
        weeks_left = truck - week + 1
        this_week, next_week = {}, {}
        for product, usual_order in self.config.demand.base_demand.items():
            forecast = demand.get_forecast(product, truck)
            order = forecast.estimated_demand if forecast else usual_order
            late = forecast.carryover if forecast else 0.0
            on_hand = self.company.inventory.products.get(product).ending
            to_finish = max(0.0, order + late - on_hand) / self.good_share
            this_week[product] = to_finish / weeks_left
            next_week[product] = (
                this_week[product]
                if weeks_left > 1
                else order / self.good_share / weeks_between_trucks
            )
        return this_week, next_week

    def _crews(self) -> tuple[list[int], list[int]]:
        workforce = self.company.workforce
        places = len(self.company.machines.machines)
        crew = [
            *sorted(workforce.operators),
            *workforce.hireable,
            *[NOBODY] * places,
        ][:places]
        by_pace = sorted(crew, key=lambda number: (-self._pace(number), number))
        split = len(self.company.machines.assembly_machines)
        return by_pace[:split], by_pace[split:]

    def _pace(self, worker: int) -> float:
        if worker in self.paces:
            return self.paces[worker]
        return sum(self.paces.values()) / len(self.paces) if self.paces else 1.0

    def _staff(
        self,
        machines: list[Machine],
        crew: list[int],
        wanted: Mapping[str, float],
        rates: Mapping[str, int],
    ) -> list[_Run]:
        standard_hours = {item: units / rates[item] for item, units in wanted.items()}
        average_pace = sum(self._pace(worker) for worker in crew) / len(crew)
        items = _share_machines(
            machines, standard_hours, self.style.most_hours * average_pace
        )
        runs = [
            _Run(
                machine=machine,
                worker=worker,
                pace=self._pace(worker),
                item=items[machine.machine_id],
                rate=rates[items[machine.machine_id]],
                setup_hours=self._setup_hours(machine, items[machine.machine_id]),
            )
            for machine, worker in zip(machines, crew, strict=False)
        ]
        for item, hours in standard_hours.items():
            users = [run for run in runs if run.item == item]
            for run in users:
                run.hours = self._allowed_hours(
                    hours / sum(user.pace for user in users) + run.setup_hours
                )
        return runs

    def _setup_hours(self, machine: Machine, item: str) -> float:
        if machine.last_part_type in (None, item):
            return 0.0
        return self.config.production.setup_hours[product_for(item)]

    def _allowed_hours(self, hours: float) -> float:
        limits = self.config.simulation
        most = min(self.style.most_hours, limits.max_scheduled_hours)
        return float(round(min(most, max(limits.min_scheduled_hours, hours))))

    def _shorten_to_fit(
        self, runs: list[_Run], units_each: Mapping[str, float], available: float
    ) -> None:
        needed = _material_for(runs, units_each)
        if needed <= available:
            return
        for run in runs:
            if run.item in units_each:
                worked = (run.hours - run.setup_hours) * available / needed
                run.hours = self._allowed_hours(worked + run.setup_hours)

    def _parts_on_hand(self, week: int) -> dict[str, float]:
        due = self.company.orders.total_parts_due_by_type(week)
        return {
            part: self.company.inventory.parts.get(part).ending + units
            for part, units in due.items()
        }

    def _material_due_by(self, week: int) -> float:
        return self.company.inventory.raw_materials.ending + sum(
            order.amount
            for order in self.company.orders.orders
            if order.is_raw_materials and order.week_due <= week
        )

    def _weeks_in_use(self, week: int, order: str) -> int:
        arrives = week + self.config.logistics.lead_times[order]
        return max(0, self.last_week - arrives + 1)

    def _material_orders(
        self, week: int, use_this_week: float, use_each_week: float
    ) -> tuple[float, float]:
        waits = self.config.logistics.lead_times
        rush_wait = waits["raw_materials_expedited"]
        regular_wait = waits["raw_materials_regular"]

        def short_at(weeks_ahead: int, weeks_covered: float) -> float:
            used_by_then = use_this_week + (weeks_ahead - 1) * use_each_week
            left = self._material_due_by(week + weeks_ahead) - used_by_then
            return max(0.0, weeks_covered * use_each_week - left)

        rush = regular = 0.0
        if self._weeks_in_use(week, "raw_materials_expedited"):
            rush = short_at(rush_wait, 1)
        weeks_covered = min(
            self.style.weeks_of_raw_material,
            self._weeks_in_use(week, "raw_materials_regular"),
        )
        if weeks_covered and short_at(regular_wait, 1) - rush > 0:
            regular = short_at(regular_wait, weeks_covered) - rush
        return float(round(rush)), float(round(regular))

    def _trainees(self, week: int, crew: list[int]) -> set[int]:
        if week > self.style.last_training_week:
            return set()
        in_turn = sorted(crew)
        first = week * self.style.trainees_per_week
        return {
            in_turn[(first + place) % len(in_turn)]
            for place in range(self.style.trainees_per_week)
        }


def _paces_seen(company: Company, config: ProsimConfig) -> dict[int, float]:
    rates = {**config.production.parts_rates, **config.production.assembly_rates}
    paces = {}
    for report in company.reports:
        for row in report.production.all_machines:
            if row.operator_id and row.productive_hours:
                made = row.production + row.rejects
                paces[row.operator_id] = made / (
                    row.productive_hours * rates[row.part_type]
                )
    return paces


def _reject_share_seen(company: Company) -> float:
    if not company.latest_report:
        return 0.0
    rows = company.latest_report.production.all_machines
    made = sum(row.production + row.rejects for row in rows)
    return sum(row.rejects for row in rows) / made if made else 0.0


def _share_machines(
    machines: list[Machine], standard_hours: Mapping[str, float], hours_each: float
) -> dict[int, str]:
    hours_left = dict(standard_hours)
    items = []
    for _ in machines:
        item = max(hours_left, key=lambda name: hours_left[name])
        hours_left[item] -= hours_each
        items.append(item)

    shared = {}
    for machine in machines:
        if machine.last_part_type in items:
            items.remove(machine.last_part_type)
            shared[machine.machine_id] = machine.last_part_type
    for machine in machines:
        if machine.machine_id not in shared:
            shared[machine.machine_id] = items.pop(0)
    return shared


def _output_by_item(runs: Iterable[_Run]) -> dict[str, float]:
    output: dict[str, float] = {}
    for run in runs:
        output[run.item] = output.get(run.item, 0.0) + run.output
    return output


def _material_for(runs: Iterable[_Run], units_each: Mapping[str, float]) -> float:
    return sum(run.output * units_each.get(run.item, 0.0) for run in runs)


def create_ai_player(
    strategy: str,
    company: Company,
    last_week: int,
    config: ProsimConfig | None = None,
) -> AIPlayer:
    config = config or get_default_config()
    if strategy not in config.rivals:
        raise ValueError(
            f"Unknown strategy '{strategy}'. Must be one of: {tuple(config.rivals)}"
        )
    return AIPlayer(strategy, company, last_week, config)
