from prosim.models.company import Company
from prosim.models.inventory import Inventory, RawMaterialsInventory


def company_with_raw_materials(units: float) -> Company:
    stock = Inventory(raw_materials=RawMaterialsInventory(beginning=units))
    return Company(company_id=1, inventory=stock)
