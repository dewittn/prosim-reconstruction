from dataclasses import dataclass

from prosim.config.defaults import ROUNDING_DUST
from prosim.config.schema import ProsimConfig, get_default_config
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
)
from prosim.models.orders import Order, OrderBook, OrderType


@dataclass
class OrderReceiptResult:
    raw_materials_received: float
    parts_received: dict[str, float]
    orders_processed: list[Order]


@dataclass
class ConsumptionResult:
    raw_materials_consumed: float
    parts_consumed: dict[str, float]
    raw_materials_shortage: float
    parts_shortage: dict[str, float]


@dataclass
class ProductionInput:
    parts_produced: dict[str, float]
    products_assembled: dict[str, float]


@dataclass
class DemandFulfillmentResult:
    units_shipped: dict[str, float]
    units_short: dict[str, float]
    carryover: dict[str, float]


class InventoryManager:
    def __init__(self, config: ProsimConfig | None = None):
        self.config = config or get_default_config()

    def receive_orders(
        self,
        inventory: Inventory,
        order_book: OrderBook,
        current_week: int,
    ) -> tuple[Inventory, OrderBook, OrderReceiptResult]:
        due_orders = order_book.get_due_orders(current_week)

        raw_materials_received = 0.0
        parts_received: dict[str, float] = {"X'": 0.0, "Y'": 0.0, "Z'": 0.0}

        for order in due_orders:
            if order.is_raw_materials:
                raw_materials_received += order.amount
            elif order.is_parts and order.part_type:
                parts_received[order.part_type] += order.amount

        new_rm = inventory.raw_materials.model_copy(
            update={
                "orders_received": inventory.raw_materials.orders_received
                + raw_materials_received
            }
        )

        new_x_prime = inventory.parts.x_prime.model_copy(
            update={
                "orders_received": inventory.parts.x_prime.orders_received
                + parts_received["X'"]
            }
        )
        new_y_prime = inventory.parts.y_prime.model_copy(
            update={
                "orders_received": inventory.parts.y_prime.orders_received
                + parts_received["Y'"]
            }
        )
        new_z_prime = inventory.parts.z_prime.model_copy(
            update={
                "orders_received": inventory.parts.z_prime.orders_received
                + parts_received["Z'"]
            }
        )

        new_parts = AllPartsInventory(
            x_prime=new_x_prime,
            y_prime=new_y_prime,
            z_prime=new_z_prime,
        )

        new_inventory = Inventory(
            raw_materials=new_rm,
            parts=new_parts,
            products=inventory.products,
        )

        new_order_book, _ = order_book.receive_orders(current_week)

        result = OrderReceiptResult(
            raw_materials_received=raw_materials_received,
            parts_received=parts_received,
            orders_processed=due_orders,
        )

        return new_inventory, new_order_book, result

    def place_orders(
        self,
        order_book: OrderBook,
        current_week: int,
        raw_materials_regular: float = 0.0,
        raw_materials_expedited: float = 0.0,
        parts_x_prime: float = 0.0,
        parts_y_prime: float = 0.0,
        parts_z_prime: float = 0.0,
    ) -> OrderBook:
        amounts = {
            OrderType.RAW_MATERIALS_REGULAR: raw_materials_regular,
            OrderType.RAW_MATERIALS_EXPEDITED: raw_materials_expedited,
            OrderType.PARTS_X_PRIME: parts_x_prime,
            OrderType.PARTS_Y_PRIME: parts_y_prime,
            OrderType.PARTS_Z_PRIME: parts_z_prime,
        }
        for order_type, amount in amounts.items():
            if amount > 0:
                order_book, _ = order_book.place_order(
                    order_type,
                    amount,
                    current_week,
                    self.config.logistics.lead_times,
                )
        return order_book

    def calculate_raw_material_consumption(
        self,
        gross_parts_production: dict[str, float],
    ) -> float:
        rm_per_part = self.config.production.raw_materials_per_part
        total = 0.0

        for part_type, quantity in gross_parts_production.items():
            lookup_key = part_type if part_type.endswith("'") else f"{part_type}'"
            rate = rm_per_part.get(lookup_key, 1.0)
            total += quantity * rate

        return total

    def calculate_parts_consumption(
        self,
        gross_products_production: dict[str, float],
    ) -> dict[str, float]:
        bom = self.config.production.bom
        consumption: dict[str, float] = {"X'": 0.0, "Y'": 0.0, "Z'": 0.0}

        for product_type, quantity in gross_products_production.items():
            if product_type in bom:
                for part_type, parts_per_product in bom[product_type].items():
                    consumption[part_type] += quantity * parts_per_product

        return consumption

    def consume_raw_materials(
        self,
        inventory: Inventory,
        gross_parts_production: dict[str, float],
    ) -> tuple[Inventory, ConsumptionResult]:
        required = self.calculate_raw_material_consumption(gross_parts_production)

        available = (
            inventory.raw_materials.beginning
            + inventory.raw_materials.orders_received
            - inventory.raw_materials.used_in_production
        )

        actual_consumption = _taken_from_stock(required, available)
        shortage = max(0.0, required - available)

        new_rm = inventory.raw_materials.model_copy(
            update={
                "used_in_production": inventory.raw_materials.used_in_production
                + actual_consumption
            }
        )

        new_inventory = Inventory(
            raw_materials=new_rm,
            parts=inventory.parts,
            products=inventory.products,
        )

        result = ConsumptionResult(
            raw_materials_consumed=actual_consumption,
            parts_consumed={},
            raw_materials_shortage=shortage,
            parts_shortage={},
        )

        return new_inventory, result

    def add_parts_production(
        self,
        inventory: Inventory,
        net_parts_production: dict[str, float],
    ) -> Inventory:
        new_x_prime = inventory.parts.x_prime.model_copy(
            update={
                "production": inventory.parts.x_prime.production
                + net_parts_production.get("X'", 0.0)
            }
        )
        new_y_prime = inventory.parts.y_prime.model_copy(
            update={
                "production": inventory.parts.y_prime.production
                + net_parts_production.get("Y'", 0.0)
            }
        )
        new_z_prime = inventory.parts.z_prime.model_copy(
            update={
                "production": inventory.parts.z_prime.production
                + net_parts_production.get("Z'", 0.0)
            }
        )

        new_parts = AllPartsInventory(
            x_prime=new_x_prime,
            y_prime=new_y_prime,
            z_prime=new_z_prime,
        )

        return Inventory(
            raw_materials=inventory.raw_materials,
            parts=new_parts,
            products=inventory.products,
        )

    def consume_parts(
        self,
        inventory: Inventory,
        gross_products_production: dict[str, float],
    ) -> tuple[Inventory, ConsumptionResult]:
        required = self.calculate_parts_consumption(gross_products_production)

        actual_consumption: dict[str, float] = {}
        shortage: dict[str, float] = {}

        for part_type in ["X'", "Y'", "Z'"]:
            part_inv = inventory.parts.get(part_type)
            available = (
                part_inv.beginning
                + part_inv.orders_received
                + part_inv.production
                - part_inv.used_in_assembly
            )
            req = required.get(part_type, 0.0)
            actual_consumption[part_type] = _taken_from_stock(req, available)
            shortage[part_type] = max(0.0, req - available)

        new_x_prime = inventory.parts.x_prime.model_copy(
            update={
                "used_in_assembly": inventory.parts.x_prime.used_in_assembly
                + actual_consumption["X'"]
            }
        )
        new_y_prime = inventory.parts.y_prime.model_copy(
            update={
                "used_in_assembly": inventory.parts.y_prime.used_in_assembly
                + actual_consumption["Y'"]
            }
        )
        new_z_prime = inventory.parts.z_prime.model_copy(
            update={
                "used_in_assembly": inventory.parts.z_prime.used_in_assembly
                + actual_consumption["Z'"]
            }
        )

        new_parts = AllPartsInventory(
            x_prime=new_x_prime,
            y_prime=new_y_prime,
            z_prime=new_z_prime,
        )

        new_inventory = Inventory(
            raw_materials=inventory.raw_materials,
            parts=new_parts,
            products=inventory.products,
        )

        result = ConsumptionResult(
            raw_materials_consumed=0.0,
            parts_consumed=actual_consumption,
            raw_materials_shortage=0.0,
            parts_shortage=shortage,
        )

        return new_inventory, result

    def add_products_production(
        self,
        inventory: Inventory,
        net_products_production: dict[str, float],
    ) -> Inventory:
        new_x = inventory.products.x.model_copy(
            update={
                "production": inventory.products.x.production
                + net_products_production.get("X", 0.0)
            }
        )
        new_y = inventory.products.y.model_copy(
            update={
                "production": inventory.products.y.production
                + net_products_production.get("Y", 0.0)
            }
        )
        new_z = inventory.products.z.model_copy(
            update={
                "production": inventory.products.z.production
                + net_products_production.get("Z", 0.0)
            }
        )

        new_products = AllProductsInventory(
            x=new_x,
            y=new_y,
            z=new_z,
        )

        return Inventory(
            raw_materials=inventory.raw_materials,
            parts=inventory.parts,
            products=new_products,
        )

    def fulfill_demand(
        self,
        inventory: Inventory,
        demand: dict[str, float],
    ) -> tuple[Inventory, DemandFulfillmentResult]:
        shipped: dict[str, float] = {}
        short: dict[str, float] = {}
        carryover: dict[str, float] = {}

        for product_type in ["X", "Y", "Z"]:
            product_inv = inventory.products.get(product_type)
            available = (
                product_inv.beginning
                + product_inv.production
                - product_inv.demand_fulfilled
            )
            requested = demand.get(product_type, 0.0)

            units_shipped = min(requested, available)
            units_short = max(0.0, requested - available)

            shipped[product_type] = units_shipped
            short[product_type] = units_short
            carryover[product_type] = units_short

        new_x = inventory.products.x.model_copy(
            update={
                "demand_fulfilled": inventory.products.x.demand_fulfilled + shipped["X"]
            }
        )
        new_y = inventory.products.y.model_copy(
            update={
                "demand_fulfilled": inventory.products.y.demand_fulfilled + shipped["Y"]
            }
        )
        new_z = inventory.products.z.model_copy(
            update={
                "demand_fulfilled": inventory.products.z.demand_fulfilled + shipped["Z"]
            }
        )

        new_products = AllProductsInventory(
            x=new_x,
            y=new_y,
            z=new_z,
        )

        new_inventory = Inventory(
            raw_materials=inventory.raw_materials,
            parts=inventory.parts,
            products=new_products,
        )

        result = DemandFulfillmentResult(
            units_shipped=shipped,
            units_short=short,
            carryover=carryover,
        )

        return new_inventory, result

    def get_available_raw_materials(self, inventory: Inventory) -> float:
        rm = inventory.raw_materials
        return rm.beginning + rm.orders_received - rm.used_in_production

    def get_available_parts(self, inventory: Inventory) -> dict[str, float]:
        result = {}
        for part_type in ["X'", "Y'", "Z'"]:
            part_inv = inventory.parts.get(part_type)
            result[part_type] = (
                part_inv.beginning
                + part_inv.orders_received
                + part_inv.production
                - part_inv.used_in_assembly
            )
        return result

    def get_available_products(self, inventory: Inventory) -> dict[str, float]:
        result = {}
        for product_type in ["X", "Y", "Z"]:
            product_inv = inventory.products.get(product_type)
            result[product_type] = (
                product_inv.beginning
                + product_inv.production
                - product_inv.demand_fulfilled
            )
        return result

    def get_ending_inventory(self, inventory: Inventory) -> dict[str, float]:
        return {
            "raw_materials": inventory.raw_materials.ending,
            "X'": inventory.parts.x_prime.ending,
            "Y'": inventory.parts.y_prime.ending,
            "Z'": inventory.parts.z_prime.ending,
            "X": inventory.products.x.ending,
            "Y": inventory.products.y.ending,
            "Z": inventory.products.z.ending,
        }


def _taken_from_stock(required: float, available: float) -> float:
    uses_it_up = required > available - ROUNDING_DUST
    return available if uses_it_up else required
