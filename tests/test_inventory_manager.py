from prosim.config.schema import ProductionRatesConfig, ProsimConfig
from prosim.engine.inventory import (
    InventoryManager,
)
from prosim.models.inventory import (
    AllPartsInventory,
    AllProductsInventory,
    Inventory,
    PartsInventory,
    ProductsInventory,
    RawMaterialsInventory,
)
from prosim.models.orders import OrderBook, OrderType


class TestOrderReceiving:
    def test_receive_raw_materials_regular(self):
        manager = InventoryManager()
        inventory = Inventory()

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_REGULAR, 1000.0, current_week=1
        )

        new_inv, new_book, result = manager.receive_orders(
            inventory, order_book, current_week=4
        )

        assert result.raw_materials_received == 1000.0
        assert new_inv.raw_materials.orders_received == 1000.0
        assert len(new_book.orders) == 0

    def test_receive_raw_materials_expedited(self):
        manager = InventoryManager()
        inventory = Inventory()

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_EXPEDITED, 500.0, current_week=1
        )

        new_inv, new_book, result = manager.receive_orders(
            inventory, order_book, current_week=2
        )

        assert result.raw_materials_received == 500.0
        assert new_inv.raw_materials.orders_received == 500.0
        assert len(new_book.orders) == 0

    def test_receive_purchased_parts(self):
        manager = InventoryManager()
        inventory = Inventory()

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.PARTS_X_PRIME, 100.0, current_week=1
        )
        order_book, _ = order_book.place_order(
            OrderType.PARTS_Y_PRIME, 200.0, current_week=1
        )
        order_book, _ = order_book.place_order(
            OrderType.PARTS_Z_PRIME, 150.0, current_week=1
        )

        new_inv, new_book, result = manager.receive_orders(
            inventory, order_book, current_week=2
        )

        assert result.parts_received == {"X'": 100.0, "Y'": 200.0, "Z'": 150.0}
        assert new_inv.parts.x_prime.orders_received == 100.0
        assert new_inv.parts.y_prime.orders_received == 200.0
        assert new_inv.parts.z_prime.orders_received == 150.0
        assert len(new_book.orders) == 0

    def test_receive_mixed_orders(self):
        manager = InventoryManager()
        inventory = Inventory()

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_EXPEDITED, 500.0, current_week=1
        )
        order_book, _ = order_book.place_order(
            OrderType.PARTS_X_PRIME, 100.0, current_week=1
        )
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_REGULAR, 1000.0, current_week=1
        )

        new_inv, new_book, result = manager.receive_orders(
            inventory, order_book, current_week=2
        )

        assert result.raw_materials_received == 500.0
        assert result.parts_received["X'"] == 100.0
        assert len(result.orders_processed) == 2
        assert len(new_book.orders) == 1

    def test_no_orders_due(self):
        manager = InventoryManager()
        inventory = Inventory()

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_REGULAR, 1000.0, current_week=1
        )

        new_inv, new_book, result = manager.receive_orders(
            inventory, order_book, current_week=2
        )

        assert result.raw_materials_received == 0.0
        assert len(result.orders_processed) == 0
        assert len(new_book.orders) == 1


class TestPlaceOrders:
    def test_place_all_order_types(self):
        manager = InventoryManager()
        order_book = OrderBook()

        new_book = manager.place_orders(
            order_book,
            current_week=1,
            raw_materials_regular=1000.0,
            raw_materials_expedited=500.0,
            parts_x_prime=100.0,
            parts_y_prime=200.0,
            parts_z_prime=150.0,
        )

        assert len(new_book.orders) == 5

        rm_regular = [
            o
            for o in new_book.orders
            if o.order_type == OrderType.RAW_MATERIALS_REGULAR
        ]
        assert len(rm_regular) == 1
        assert rm_regular[0].amount == 1000.0
        assert rm_regular[0].week_due == 4

        rm_exp = [
            o
            for o in new_book.orders
            if o.order_type == OrderType.RAW_MATERIALS_EXPEDITED
        ]
        assert len(rm_exp) == 1
        assert rm_exp[0].amount == 500.0
        assert rm_exp[0].week_due == 2

    def test_place_zero_orders_ignored(self):
        manager = InventoryManager()
        order_book = OrderBook()

        new_book = manager.place_orders(
            order_book,
            current_week=1,
            raw_materials_regular=0.0,
            parts_x_prime=100.0,
        )

        assert len(new_book.orders) == 1
        assert new_book.orders[0].order_type == OrderType.PARTS_X_PRIME


class TestRawMaterialConsumption:
    def test_calculate_consumption_standard_bom(self):
        manager = InventoryManager()

        gross_production = {"X'": 100.0, "Y'": 200.0, "Z'": 150.0}
        consumed = manager.calculate_raw_material_consumption(gross_production)

        assert consumed == 950.0

    def test_calculate_consumption_custom_rates(self):
        config = ProsimConfig(
            production=ProductionRatesConfig(
                raw_materials_per_part={"X'": 2.0, "Y'": 1.5, "Z'": 1.0}
            )
        )
        manager = InventoryManager(config)

        gross_production = {"X'": 100.0, "Y'": 200.0, "Z'": 150.0}
        consumed = manager.calculate_raw_material_consumption(gross_production)

        assert consumed == 650.0

    def test_consume_raw_materials_sufficient(self):
        manager = InventoryManager()

        inventory = Inventory(raw_materials=RawMaterialsInventory(beginning=500.0))

        gross_production = {"X'": 100.0, "Y'": 200.0}

        new_inv, result = manager.consume_raw_materials(inventory, gross_production)

        assert result.raw_materials_consumed == 500.0
        assert result.raw_materials_shortage == 0.0
        assert new_inv.raw_materials.used_in_production == 500.0
        assert new_inv.raw_materials.ending == 0.0

    def test_consume_raw_materials_insufficient(self):
        manager = InventoryManager()

        inventory = Inventory(raw_materials=RawMaterialsInventory(beginning=200.0))

        gross_production = {"X'": 100.0, "Y'": 200.0}

        new_inv, result = manager.consume_raw_materials(inventory, gross_production)

        assert result.raw_materials_consumed == 200.0
        assert result.raw_materials_shortage == 300.0
        assert new_inv.raw_materials.used_in_production == 200.0
        assert new_inv.raw_materials.ending == 0.0


class TestPartsInventory:
    def test_add_parts_production(self):
        manager = InventoryManager()
        inventory = Inventory()

        net_production = {"X'": 80.0, "Y'": 120.0, "Z'": 100.0}
        new_inv = manager.add_parts_production(inventory, net_production)

        assert new_inv.parts.x_prime.production == 80.0
        assert new_inv.parts.y_prime.production == 120.0
        assert new_inv.parts.z_prime.production == 100.0

    def test_parts_production_accumulates(self):
        manager = InventoryManager()
        inventory = Inventory()

        inventory = manager.add_parts_production(
            inventory, {"X'": 50.0, "Y'": 60.0, "Z'": 40.0}
        )

        inventory = manager.add_parts_production(
            inventory, {"X'": 30.0, "Y'": 40.0, "Z'": 20.0}
        )

        assert inventory.parts.x_prime.production == 80.0
        assert inventory.parts.y_prime.production == 100.0
        assert inventory.parts.z_prime.production == 60.0


class TestPartsConsumption:
    def test_calculate_parts_consumption_standard_bom(self):
        manager = InventoryManager()

        gross_assembly = {"X": 100.0, "Y": 200.0, "Z": 150.0}
        consumed = manager.calculate_parts_consumption(gross_assembly)

        assert consumed == {"X'": 450.0, "Y'": 350.0, "Z'": 150.0}

    def test_consume_parts_sufficient(self):
        manager = InventoryManager()

        inventory = Inventory(
            parts=AllPartsInventory(
                x_prime=PartsInventory(part_type="X'", beginning=400.0),
                y_prime=PartsInventory(part_type="Y'", beginning=300.0),
                z_prime=PartsInventory(part_type="Z'", beginning=250.0),
            )
        )

        gross_assembly = {"X": 100.0, "Y": 150.0, "Z": 100.0}

        new_inv, result = manager.consume_parts(inventory, gross_assembly)

        assert result.parts_consumed == {"X'": 350.0, "Y'": 250.0, "Z'": 100.0}
        assert result.parts_shortage == {"X'": 0.0, "Y'": 0.0, "Z'": 0.0}
        assert new_inv.parts.x_prime.used_in_assembly == 350.0
        assert new_inv.parts.y_prime.used_in_assembly == 250.0
        assert new_inv.parts.z_prime.used_in_assembly == 100.0

    def test_consume_parts_insufficient(self):
        manager = InventoryManager()

        inventory = Inventory(
            parts=AllPartsInventory(
                x_prime=PartsInventory(part_type="X'", beginning=50.0),
                y_prime=PartsInventory(part_type="Y'", beginning=300.0),
                z_prime=PartsInventory(part_type="Z'", beginning=250.0),
            )
        )

        gross_assembly = {"X": 100.0, "Y": 150.0, "Z": 100.0}

        new_inv, result = manager.consume_parts(inventory, gross_assembly)

        assert result.parts_consumed == {"X'": 50.0, "Y'": 250.0, "Z'": 100.0}
        assert result.parts_shortage == {"X'": 300.0, "Y'": 0.0, "Z'": 0.0}


class TestProductsInventory:
    def test_add_products_production(self):
        manager = InventoryManager()
        inventory = Inventory()

        net_production = {"X": 80.0, "Y": 120.0, "Z": 100.0}
        new_inv = manager.add_products_production(inventory, net_production)

        assert new_inv.products.x.production == 80.0
        assert new_inv.products.y.production == 120.0
        assert new_inv.products.z.production == 100.0

    def test_products_production_accumulates(self):
        manager = InventoryManager()
        inventory = Inventory()

        inventory = manager.add_products_production(
            inventory, {"X": 50.0, "Y": 60.0, "Z": 40.0}
        )

        inventory = manager.add_products_production(
            inventory, {"X": 30.0, "Y": 40.0, "Z": 20.0}
        )

        assert inventory.products.x.production == 80.0
        assert inventory.products.y.production == 100.0
        assert inventory.products.z.production == 60.0


class TestDemandFulfillment:
    def test_fulfill_demand_sufficient(self):
        manager = InventoryManager()

        inventory = Inventory(
            products=AllProductsInventory(
                x=ProductsInventory(product_type="X", beginning=200.0),
                y=ProductsInventory(product_type="Y", beginning=300.0),
                z=ProductsInventory(product_type="Z", beginning=250.0),
            )
        )

        demand = {"X": 100.0, "Y": 150.0, "Z": 100.0}

        new_inv, result = manager.fulfill_demand(inventory, demand)

        assert result.units_shipped == {"X": 100.0, "Y": 150.0, "Z": 100.0}
        assert result.units_short == {"X": 0.0, "Y": 0.0, "Z": 0.0}
        assert result.carryover == {"X": 0.0, "Y": 0.0, "Z": 0.0}
        assert new_inv.products.x.demand_fulfilled == 100.0
        assert new_inv.products.x.ending == 100.0

    def test_fulfill_demand_insufficient(self):
        manager = InventoryManager()

        inventory = Inventory(
            products=AllProductsInventory(
                x=ProductsInventory(product_type="X", beginning=50.0),
                y=ProductsInventory(product_type="Y", beginning=300.0),
                z=ProductsInventory(product_type="Z", beginning=250.0),
            )
        )

        demand = {"X": 100.0, "Y": 150.0, "Z": 100.0}

        new_inv, result = manager.fulfill_demand(inventory, demand)

        assert result.units_shipped == {"X": 50.0, "Y": 150.0, "Z": 100.0}
        assert result.units_short == {"X": 50.0, "Y": 0.0, "Z": 0.0}
        assert result.carryover == {"X": 50.0, "Y": 0.0, "Z": 0.0}
        assert new_inv.products.x.ending == 0.0

    def test_fulfill_demand_with_production(self):
        manager = InventoryManager()

        inventory = Inventory(
            products=AllProductsInventory(
                x=ProductsInventory(product_type="X", beginning=50.0, production=100.0),
                y=ProductsInventory(product_type="Y", beginning=100.0, production=50.0),
                z=ProductsInventory(product_type="Z", beginning=75.0, production=25.0),
            )
        )

        demand = {"X": 120.0, "Y": 100.0, "Z": 80.0}

        new_inv, result = manager.fulfill_demand(inventory, demand)

        assert result.units_shipped == {"X": 120.0, "Y": 100.0, "Z": 80.0}
        assert result.units_short == {"X": 0.0, "Y": 0.0, "Z": 0.0}
        assert new_inv.products.x.ending == 30.0
        assert new_inv.products.y.ending == 50.0
        assert new_inv.products.z.ending == 20.0


class TestAvailableInventoryQueries:
    def test_get_available_raw_materials(self):
        manager = InventoryManager()

        inventory = Inventory(
            raw_materials=RawMaterialsInventory(
                beginning=100.0,
                orders_received=50.0,
                used_in_production=30.0,
            )
        )

        available = manager.get_available_raw_materials(inventory)
        assert available == 120.0

    def test_get_available_parts(self):
        manager = InventoryManager()

        inventory = Inventory(
            parts=AllPartsInventory(
                x_prime=PartsInventory(
                    part_type="X'",
                    beginning=100.0,
                    orders_received=20.0,
                    production=50.0,
                    used_in_assembly=30.0,
                ),
                y_prime=PartsInventory(part_type="Y'", beginning=200.0),
                z_prime=PartsInventory(part_type="Z'", beginning=150.0),
            )
        )

        available = manager.get_available_parts(inventory)

        assert available["X'"] == 140.0
        assert available["Y'"] == 200.0
        assert available["Z'"] == 150.0

    def test_get_available_products(self):
        manager = InventoryManager()

        inventory = Inventory(
            products=AllProductsInventory(
                x=ProductsInventory(
                    product_type="X",
                    beginning=100.0,
                    production=50.0,
                    demand_fulfilled=30.0,
                ),
                y=ProductsInventory(product_type="Y", beginning=200.0),
                z=ProductsInventory(product_type="Z", beginning=150.0),
            )
        )

        available = manager.get_available_products(inventory)

        assert available["X"] == 120.0
        assert available["Y"] == 200.0
        assert available["Z"] == 150.0

    def test_get_ending_inventory(self):
        manager = InventoryManager()

        inventory = Inventory(
            raw_materials=RawMaterialsInventory(
                beginning=100.0,
                orders_received=50.0,
                used_in_production=30.0,
            ),
            parts=AllPartsInventory(
                x_prime=PartsInventory(
                    part_type="X'", beginning=100.0, production=50.0
                ),
                y_prime=PartsInventory(part_type="Y'", beginning=200.0),
                z_prime=PartsInventory(part_type="Z'", beginning=150.0),
            ),
            products=AllProductsInventory(
                x=ProductsInventory(product_type="X", beginning=100.0, production=50.0),
                y=ProductsInventory(product_type="Y", beginning=200.0),
                z=ProductsInventory(product_type="Z", beginning=150.0),
            ),
        )

        ending = manager.get_ending_inventory(inventory)

        assert ending["raw_materials"] == 120.0
        assert ending["X'"] == 150.0
        assert ending["Y'"] == 200.0
        assert ending["Z'"] == 150.0
        assert ending["X"] == 150.0
        assert ending["Y"] == 200.0
        assert ending["Z"] == 150.0


class TestIntegration:
    def test_full_week_inventory_flow(self):
        manager = InventoryManager()

        inventory = Inventory(
            raw_materials=RawMaterialsInventory(beginning=1000.0),
            parts=AllPartsInventory(
                x_prime=PartsInventory(part_type="X'", beginning=100.0),
                y_prime=PartsInventory(part_type="Y'", beginning=150.0),
                z_prime=PartsInventory(part_type="Z'", beginning=200.0),
            ),
            products=AllProductsInventory(
                x=ProductsInventory(product_type="X", beginning=50.0),
                y=ProductsInventory(product_type="Y", beginning=75.0),
                z=ProductsInventory(product_type="Z", beginning=100.0),
            ),
        )

        order_book = OrderBook()
        order_book, _ = order_book.place_order(
            OrderType.RAW_MATERIALS_EXPEDITED, 500.0, current_week=3
        )
        order_book, _ = order_book.place_order(
            OrderType.PARTS_X_PRIME, 50.0, current_week=3
        )

        inventory, order_book, receipt = manager.receive_orders(
            inventory, order_book, current_week=4
        )

        assert receipt.raw_materials_received == 500.0
        assert receipt.parts_received["X'"] == 50.0

        gross_parts = {"X'": 200.0, "Y'": 250.0, "Z'": 180.0}

        inventory, rm_result = manager.consume_raw_materials(inventory, gross_parts)

        assert rm_result.raw_materials_consumed == 1240.0
        assert rm_result.raw_materials_shortage == 0.0

        reject_rate = 0.1514
        net_parts = {k: v * (1 - reject_rate) for k, v in gross_parts.items()}
        inventory = manager.add_parts_production(inventory, net_parts)

        gross_assembly = {"X": 80.0, "Y": 100.0, "Z": 120.0}

        inventory, parts_result = manager.consume_parts(inventory, gross_assembly)

        net_products = {k: v * (1 - reject_rate) for k, v in gross_assembly.items()}
        inventory = manager.add_products_production(inventory, net_products)

        demand = {"X": 100.0, "Y": 100.0, "Z": 100.0}
        inventory, fulfillment = manager.fulfill_demand(inventory, demand)

        ending = manager.get_ending_inventory(inventory)

        assert ending["raw_materials"] == 260.0

        new_week_inv = inventory.advance_week()
        assert new_week_inv.raw_materials.beginning == 260.0
