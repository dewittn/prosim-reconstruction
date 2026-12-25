# PROSIM Technical Documentation

This document provides technical details about the PROSIM simulation algorithms, API reference, and configuration guide.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Simulation Algorithms](#simulation-algorithms)
3. [API Reference](#api-reference)
4. [Configuration Guide](#configuration-guide)
5. [File Formats](#file-formats)

---

## Architecture Overview

### Module Structure

```
prosim/
├── models/          # Pydantic data models
│   ├── company.py   # Company and GameState
│   ├── decisions.py # Weekly decision input
│   ├── inventory.py # Inventory tracking
│   ├── machines.py  # Machine definitions
│   ├── opening.py   # The end of the original week 1
│   ├── operators.py # Workforce management
│   ├── orders.py    # Order tracking
│   └── report.py    # Weekly reports
│
├── engine/          # Simulation logic
│   ├── simulation.py   # Main orchestrator
│   ├── production.py   # Production calculations
│   ├── costs.py        # Cost calculations
│   ├── demand.py       # Demand generation
│   ├── inventory.py    # Inventory management
│   ├── workforce.py    # Operator management
│   ├── scoring.py      # Efficiency and ranking
│   ├── report_builder.py # Weekly report
│   ├── ai_player.py    # Computer rivals
│   ├── validation.py   # Decision validation
│   └── calibration.py  # Parameter calibration
│
├── io/              # File I/O
│   ├── decs_parser.py  # DECS file parsing
│   ├── rept_parser.py  # REPT file parsing
│   └── state_io.py     # Save/load game state
│
├── config/          # Configuration
│   └── schema.py       # Pydantic config models
│
├── cli/             # Command-line interface
│   ├── main.py         # The commands
│   ├── play.py         # A game in the terminal, week by week
│   ├── planning.py     # The questions for a week's plan
│   ├── workers.py      # The workers' names
│   ├── export.py       # Writing reports to files
│   └── screen.py       # What the terminal shows
│
└── i18n/            # Internationalization
    └── locales/        # Translation files
```

### Data Flow

```
┌──────────────┐     ┌─────────────────┐     ┌──────────────┐
│  Decisions   │────►│   Simulation    │────►│    Report    │
│  (DECS)      │     │    Engine       │     │    (REPT)    │
└──────────────┘     └─────────────────┘     └──────────────┘
                            │
                            ▼
                   ┌─────────────────┐
                   │  Company State  │
                   │  - Inventory    │
                   │  - Workforce    │
                   │  - Machines     │
                   │  - Costs        │
                   └─────────────────┘
```

---

## Simulation Algorithms

### 1. Week Processing Flow

The `Simulation.process_week()` method orchestrates all weekly calculations:

1. Put the planned worker, part and hours on each machine.
2. Staff the machines: hire new numbers, train, and count who was left off. Machines whose worker doesn't show up stand empty.
3. Receive the orders due this week, then place the new ones.
4. Draw breakdowns.
5. Work out the hours each machine ran and what it made.
6. Update raw materials, parts and products.
7. Ship, if it is a shipping week.
8. Add up the costs and the score.
9. Build the report and move to the next week.

Everything that carries over from week to week lives in the `Company`, running costs and running score included.

### 2. Production Algorithm

**Location**: `prosim/engine/production.py`

```
Hours worked   = Scheduled hours - Setup - Breakdown - Time lost to missing material
Gross output   = Hours worked × Production rate × Worker's pace
Rejects        = Gross output × Reject rate
Good output    = Gross output - Rejects
```

The report's "Productive Hours" are the hours worked (Discovery #29). They are taken in this order:

1. **Setup**: when a machine changes to another product or its part, X takes 2 hours, Y 3 and Z 4.
2. **Breakdown**: a machine that breaks down loses 10% of its scheduled hours. This share is inferred from one case.
3. **Raw material**: if the parts department needs more than there is, all its machines lose the same share of their hours.
4. **Parts**: assembly can use opening stock, parts received and 80% of the week's good parts. For Z', then Y', then X', if a part is short, every machine whose product needs it loses the same share of its hours.

**Recipes** (Discovery #20): X uses one X'. Y uses one X' and one Y'. Z uses one X', one Y' and one Z'. Rejected products use parts too.

**Raw material** (Discovery #19): 1 unit for each X', 2 for each Y' and 3 for each Z', rejects included.

**Production Rates:**

| Department | Type | Rate (units/hr) |
|------------|------|-----------------|
| Parts | X' | 60 |
| Parts | Y' | 50 |
| Parts | Z' | 40 |
| Assembly | X | 40 |
| Assembly | Y | 30 |
| Assembly | Z | 20 |

No setup time is lost when a machine keeps the same part type.

### 3. Operator Efficiency Algorithm

**Location**: `prosim/engine/workforce.py`, `prosim/config/defaults.py`

#### Pace

```
Pace = Training matrix [quality tier][training level] × Proficiency
```

Quality tier and proficiency are fixed. The training level goes up by one, to at most 10, for each week of training. A worker in training costs $200 that week and still works their scheduled hours, at the pace they had when the week began.

An earlier version of this section treated productive ÷ scheduled hours as part of a worker's efficiency. Discovery #29 replaces it: those hours are lost to setup, breakdowns and missing material.

#### The 28 workers (Discovery #28)

- Every company starts with workers 1 to 9, already part-trained (Discovery #23).
- Scheduling a number from 10 to 28 hires that worker for $300. They work the same week.
- A number is the same person in every company.
- A worker left off the plan costs $200. After two weeks off in a row they leave, for $400, and can't come back.
- A machine stands empty if its worker has left, doesn't exist, or is on another machine too.

Each worker's tier, starting level and proficiency are in `prosim/config/defaults.py:WORKERS`. All are marked as estimates. Workers 1 to 9 are fitted to `week1.txt`. Workers 10 to 28 come from SIMPRO's worker table (Discovery #32): days worked without training give the tier, days of training give the starting level, and the rating gives the proficiency (0.80, 0.90, 1.00, 1.05 or 1.10). For 13, 18 and 26 the proficiency is set to match their first week in the 2004 reports.

#### XTC Game State File Verification (Dec 2025)

Binary analysis of `prosim.xtc` (Week 9) and `prosim1.xtc` (Week 13) was used to check the training matrix and proficiency:

**XTC Float Format:**
- Each operator record contains two IEEE 754 floats after a `0x15` delimiter
- Float1: Proficiency (normalized by ~1.088)
- Float2: Unknown component (possibly tier-related)

**Key findings:**

1. **Float1 is close to proficiency for some workers** (scale factor 1.088, set from worker 3 before the proficiencies were corrected). The last column is the value in `prosim/config/defaults.py:WORKERS`:

   | Worker | Float1 | Float1 × 1.088 | `WORKERS` |
   |---|---|---|---|
   | 3 | 1.0312 | 1.122 | 1.111 |
   | 2 | 1.0192 | 1.109 | 1.070 |
   | 1 | 0.9667 | 1.052 | 0.972 |
   | 6 | 0.6397 | 0.696 | 0.827 |

2. **Float values are IDENTICAL across Week 9 and Week 13**:
   - Confirms proficiency is fixed at hire (never changes)
   - Suggests player may not have trained operators (user hypothesis)

3. **11 unique float pairs** for 9 operators:
   - 2 extra pairs may be defaults or represent hired operators

### 4. Cost Calculation Algorithm

**Location**: `prosim/engine/costs.py`

Costs are calculated in two categories:

#### Per-Product Costs (X, Y, Z)

| Category | Formula |
|----------|---------|
| Labor | `scheduled_hours × $10`, time and a half above 40 hours |
| Machine Setup | `setup_hours × $20` |
| Machine Repair | `breakdowns × $400` |
| Raw Materials | `units used × $1.1416` (an average; the original's volume pricing is not solved) |
| Purchased Parts | `bought parts used × price`: X' $2.55, Y' $4.43, Z' $6.45 |
| Equipment Usage | `scheduled_hours × $20`, $40 on the fifth assembly machine |
| Parts Carrying | `ending inventory × rate`: X' $0.05, Y' $0.09, Z' $0.13 |
| Products Carrying | `ending inventory × rate`: X $0.10, Y $0.23, Z $0.42 |
| Demand Penalty | `products late × price`: X $0.65, Y $1.50, Z $2.80 |

Bought parts are charged when assembly uses them, not when they arrive. This is inferred (Discovery #27).

#### Overhead Costs

| Category | Formula |
|----------|---------|
| Quality Planning | Decision input |
| Plant Maintenance | Decision input |
| Training Cost | `workers trained × $200` |
| Hiring Cost | `new hires × $300` |
| Layoff Cost | `workers left off × $200`, `workers who leave × $400` |
| RM Carrying | `ending inventory × $0.03` |
| Ordering Cost | `raw material orders × $1,200 + kinds of part ordered × $400` |
| Fixed Expense | `$1,500/week` |

### 5. Game Performance Efficiency (Distinguished from Operator Efficiency)

**Location**: `prosim/engine/scoring.py`

```
Efficiency = Standard cost ÷ Actual cost × 100%
```

Each good finished product earns its standard cost in the week it is made: X $3.22, Y $7.56, Z $13.93 (Discovery #25). Actual cost is everything the company spent.

- **Since week 1**: total standard cost over total actual cost, for every week played. Companies are ranked by this figure.
- **Variance per unit**: (standard cost - actual cost) ÷ good finished products.
- **On-time delivery**: units shipped on time ÷ units ordered, over the shipping weeks so far. This is our rule. Every surviving report prints "NA".

This is not the same as a worker's pace, which compares one worker's output with the standard rate.

### 6. Demand Generation Algorithm

**Location**: `prosim/engine/demand.py`

Every truck has a real order for each product, and every weekly report estimates it:

```
real order = base demand + normal draw (standard deviation 300)
estimate   = real order + normal draw (standard deviation by weeks to the truck)
```

| Weeks from the report to the truck | Standard deviation of the estimate |
|---|---|
| 3 or more | 300 |
| 2 | 200 |
| 1 | 100 |

- **Base demand**: X 8,467, Y 6,973, Z 5,475, the estimates on the original's week 1 report. That report is kept as printed, so the first truck's real order is a draw around it.
- **Luck**: the real order depends on the game's seed, the truck's week and the product. The estimate also depends on the week of the report. Every company in a game sees the same numbers.
- **Units**: orders and estimates are whole units and never negative.
- **Shipping**: the truck takes the real order plus anything carried over from the last truck. That week's report shows the real order. Carried-over units are never redrawn.
- **Secrecy**: the real order is worked out from the seed when the truck leaves. Until then it isn't in the company's saved state or its reports, and computer rivals plan from the estimate.

The 300, 200 and 100 come from an instructor's slide (Discovery #30). The spread of the real order (`order_std_dev`), the normal curve and a separate error each week are assumptions, because no surviving report covers a shipping week.

### 7. Machine Repair Algorithm

**Location**: `prosim/engine/simulation.py`

Each week every machine has a 10% chance of a breakdown. The draw depends on the game's seed, the company, the week and the machine, so a change of plan never shifts another machine's luck. A machine that isn't running can't break down. A breakdown costs $400, charged to the machine's product, and 10% of its scheduled hours.

The odds are an estimate. What the maintenance budget does is unknown, so it has no effect on them.

### 8. Inventory Management Algorithm

**Location**: `prosim/engine/inventory.py`

Inventory flow follows this sequence each week:

```python
class InventoryManager:
    def process_week(self, inventory, orders, production, demand) -> Inventory:
        # 1. Receive orders that are due this week
        inventory = self.receive_due_orders(inventory, orders, current_week)

        # 2. Consume raw materials for parts production
        inventory = self.consume_raw_materials(inventory, parts_production)

        # 3. Add parts production to inventory
        inventory = self.add_parts_production(inventory, parts_production)

        # 4. Consume parts for assembly
        inventory = self.consume_parts(inventory, assembly_production)

        # 5. Add assembly production to inventory
        inventory = self.add_products_production(inventory, assembly_production)

        # 6. Fulfill demand (on shipping weeks)
        if is_shipping_week:
            inventory = self.fulfill_demand(inventory, demand)

        return inventory
```

### 9. Computer Rivals

**Location**: `prosim/engine/ai_player.py`

A rival plays by the same rules as a student, and its plan goes through the same checks. It plans from its own reports, stock, orders and forecasts, and the rules in the settings. It works out each worker's pace and its reject share from past reports, and doesn't see training levels, proficiency or the seed.

Each week it:

1. Takes the next shipment, less the products in stock, and spreads it over the weeks left.
2. Works out the parts needed for this week and next, less the parts in stock.
3. Shares the machines out by hours of work, and gives the faster workers to assembly.
4. Shortens the hours if material or parts won't last.
5. Orders the parts that next week will lack.
6. Orders raw material for the week it will arrive, counting what is already on the way. Like a student, it knows the last week, and orders nothing that would arrive after it or cover weeks beyond it.
7. Trains workers in turn.

The three styles differ only in settings (`prosim/config/defaults.py:RIVAL_STYLES`): the two budgets, the most hours on a machine, how many workers are trained and until when, and how many weeks a raw material order covers.

---

## API Reference

### Simulation Class

```python
from prosim.engine.simulation import Simulation
from prosim.config.schema import ProsimConfig

# Create simulation with default config
simulation = Simulation()

# Create with custom config and seed
simulation = Simulation(config=custom_config, random_seed=42)

# Process a week
result = simulation.process_week(company, decisions)
# Returns: SimulationWeekResult

# Access result attributes
result.weekly_report     # WeeklyReport
result.updated_company   # Company
result.production_result # ProductionResult
result.weekly_cost_report # WeeklyCostReport
```

### Company Model

```python
from prosim.models.company import Company, GameState

# Create game state
game_state = GameState.create_single_player(
    game_id="abc123",
    company_name="My Company",
    max_weeks=16,
    random_seed=42,
)

# Get company
company = game_state.get_company(company_id=1)

# Access company state
company.current_week        # int
company.inventory           # Inventory
company.workforce           # Workforce
company.machines            # MachineFloor
company.orders              # OrderBook
company.total_costs         # float
company.latest_report       # WeeklyReport | None
```

### Decisions Model

```python
from prosim.models.decisions import Decisions, MachineDecision, PartOrders

decisions = Decisions(
    week=1,
    company_id=1,
    quality_budget=750.0,
    maintenance_budget=500.0,
    raw_materials_regular=10000.0,
    raw_materials_expedited=0.0,
    part_orders=PartOrders(x_prime=500.0, y_prime=400.0, z_prime=300.0),
    machine_decisions=[
        MachineDecision(operator_id=1, part_type=1, scheduled_hours=40.0),
        MachineDecision(operator_id=2, part_type=2, scheduled_hours=40.0),
        # ... more machines
    ],
)
```

### Configuration API

```python
from prosim.config.schema import ProsimConfig, get_default_config

# Get default config
config = get_default_config()

# Create from dictionary
config = ProsimConfig.from_dict({
    "production": {"share_of_new_parts_usable": 0.7},
    "workforce": {"costs": {"hiring_cost": 500.0}},
})

# Load from file
config = ProsimConfig.from_file("config.json")

# Save to file
config.to_file("config.yaml")

# Merge overrides
new_config = config.merge({"simulation": {"max_scheduled_hours": 50.0}})
```

### File I/O API

```python
from prosim.io import (
    parse_decs,
    write_decs,
    parse_rept,
    printed_report,
    write_rept,
    save_game,
    load_game,
    list_saves,
)

# Parse DECS file
decisions = parse_decs("DECS14.DAT")

# Write DECS file
write_decs(decisions, "output.DAT")

# Parse REPT file
report = parse_rept("REPT14.DAT")

# Lay out a report the way the original printed it
text = printed_report(report)

# Save/load game state
save_game(game_state, slot=1, save_name="Week 5")
saved = load_game(slot=1)
game_state = saved.game_state
```

---

## Configuration Guide

### Configuration Structure

The `ProsimConfig` class contains nested configuration sections:

```yaml
production:
  parts_rates: {X': 60, Y': 50, Z': 40}
  assembly_rates: {X: 40, Y: 30, Z: 20}
  bom: {X: {X': 1}, Y: {X': 1, Y': 1}, Z: {X': 1, Y': 1, Z': 1}}
  raw_materials_per_part: {X': 1.0, Y': 2.0, Z': 3.0}  # corrected Jul 2026 per Discovery #19 (was uniform 1.0/1.0/1.0)
  setup_hours: {X: 2.0, Y: 3.0, Z: 4.0}
  share_of_new_parts_usable: 0.8
  part_shortage_order: [Z', Y', X']

logistics:
  lead_times:
    raw_materials_regular: 3
    raw_materials_expedited: 1
    purchased_parts: 1
  raw_material_order_cost: 1200.0
  parts_order_cost: 400.0

workforce:
  costs:
    hiring_cost: 300.0
    layoff_cost_per_week: 200.0
    termination_cost: 400.0
    training_cost_per_worker: 200.0
  weeks_off_before_leaving: 2

equipment:
  repair:
    probability_per_machine_per_week: 0.10
    cost_per_repair: 400.0
    share_of_hours_lost: 0.10
  rates:
    per_scheduled_hour: 20.0
    higher_priced_assembly_machine: 5
    higher_priced_assembly_machine_per_hour: 40.0

costs:
  fixed:
    fixed_expense_per_week: 1500.0
  # Carrying costs are VALUE-SCALED per type, not flat (corrected Jul 2026 per
  # Discovery #19) — verified exactly against REPT14 ending inventories:
  carrying:
    raw_materials: 0.03
    parts: {X': 0.05, Y': 0.09, Z': 0.13}
    products: {X: 0.10, Y: 0.23, Z: 0.42}
  labor:
    regular_hourly: 10.0
    overtime_multiplier: 1.5
    # Basis corrected Jul 2026 per Discovery #19: charged on SCHEDULED hours
    # (not productive/efficiency-adjusted hours), plus 1.5x premium above 40h/week
  setup_per_hour: 20.0
  purchased_parts: {X': 2.55, Y': 4.43, Z': 6.45}
  late_products: {X: 0.65, Y: 1.50, Z: 2.80}
  standard: {X: 3.22, Y: 7.56, Z: 13.93}

demand:
  base_demand: {X: 8467, Y: 6973, Z: 5475}
  forecast_std_dev_weeks_out: {4: 300, 3: 300, 2: 200, 1: 100, 0: 0}

simulation:
  parts_machines: 4
  assembly_machines: 5
  min_scheduled_hours: 20.0
  max_scheduled_hours: 60.0
  regular_hours: 40.0
  shipping_frequency: 4
  random_seed: null

rivals:
  conservative: {quality_budget: 875, maintenance_budget: 650, most_hours: 40, trainees_per_week: 1, last_training_week: 12, weeks_of_raw_material: 2}
  balanced: {quality_budget: 1000, maintenance_budget: 700, most_hours: 48, trainees_per_week: 2, last_training_week: 12, weeks_of_raw_material: 2}
  aggressive: {quality_budget: 1200, maintenance_budget: 800, most_hours: 60, trainees_per_week: 9, last_training_week: 10, weeks_of_raw_material: 3}
```

### Parameter Sources

Parameters are marked as **verified** or **estimated**:

| Parameter | Status | Source |
|-----------|--------|--------|
| Production rates | Verified | Case study, REPT files |
| Reject rate formula | Verified | 15.14% of gross at $750, floor ~1.5% at $2,500 (corrected Jul 2026 per Discovery #19; old 17.8% was a net-vs-gross artifact) |
| Raw materials per part (X'=1, Y'=2, Z'=3) | Verified | REPT14 replay, Discovery #19 |
| Labor basis (scheduled hrs + overtime >40h @1.5x) | Verified | REPT14 replay exact ($4,000), Discovery #19 |
| Equipment usage ($20/scheduled hr, fifth assembly machine $40) | Verified | All four reports, Discovery #22 |
| Recipes (X'; X'+Y'; X'+Y'+Z') | Verified | All four reports, Discovery #20 |
| Carrying costs (value-scaled: parts 0.05/0.09/0.13, products 0.10/0.23/0.42) | Verified | REPT14 replay exact per-type, Discovery #19 |
| Raw material storage ($0.03) | Verified | Week 2 reports, Discovery #27 |
| Lead times | Verified | Course materials |
| Hiring cost ($300) | Verified | Four reports, Discovery #27 |
| Ordering ($1,200 raw material, $400 per kind of part) | Verified | Four reports, Discovery #27 |
| Bought parts ($2.55, $4.43, $6.45) | Verified | Reports and price list, Discovery #27; charged when used is inferred |
| Layoff cost ($200) | Verified | Week 2 reports, Discovery #28 |
| Leaving ($400) | Price list and slides only | Discovery #28 |
| Late products ($0.65, $1.50, $2.80) | Price list and slides only | Discovery #27 |
| Standard costs ($3.22, $7.56, $13.93) | Verified | Four reports, Discovery #25 |
| Fixed expense ($1,500) | Verified | week1.txt |
| Repair cost ($400) | Verified | week1.txt |
| Labor rate ($10/hr) | Verified | PPT materials |
| Setup (X 2, Y 3, Z 4 hours at $20) | Verified | Week 2 reports, Discovery #27 |
| Training cost ($200, while working) | Verified | Two decision/report pairs, Discovery #21 |
| Hours lost to a breakdown (10%) | Inferred from one case | Discovery #29 |
| Machine repair probability | Estimated | 10-15% |
| Worker profiles (1 to 28) | Estimated | Discoveries #23, #28 |

### Customizing Configuration

**Example: changing a price and the breakdown odds**

```python
config = ProsimConfig.from_dict({
    "workforce": {"costs": {"training_cost_per_worker": 250.0}},
    "equipment": {"repair": {"probability_per_machine_per_week": 0.05}},
})
```

---

## File Formats

### DECS File Format

Decision files contain weekly player decisions:

```
Line 1: [Company#] [Week] [QualityBudget] [MaintBudget] [RMOrderReg] [RMOrderExp]
Line 2: [PartOrderX'] [PartOrderY'] [PartOrderZ']
Lines 3-11: [OperatorID] [TrainFlag] [PartType] [Hours]
```

**Example (DECS14.DAT, company 14, week 2):**
```
14            2             750           600           10000         0
 0             0             0
 3             1             1             40
 5             1             2             40
 2             1             1             40
 7             1             1             40
 4             1             1             50
 6             1             2             50
 1             1             1             50
 26            1             2             50
 18            1             2             20
```

**Field definitions:**
- `OperatorID`: any whole number, 0 = nobody. The machine is the row's position: rows 1-4 are the parts machines, rows 5-9 the assembly machines
- `TrainFlag`: 1 = train this week while working, 0 = work only (Discoveries #21, #28)
- `PartType`: 1 = X/X', 2 = Y/Y', 3 = Z/Z'
- `Hours`: scheduled hours, 0 or 20 to 60 (Discovery #28)

### REPT File Format

Report files contain simulation results:

```
Line 1:     [Company] [Week] [?] [PartsMachines] [AssemblyMachines]
Lines 2-11: Cost data by product (X, Y, Z, Total) × 2 (weekly, cumulative)
Line 12:    [WeeklyTotal] [CumulativeTotal]
Lines 13-14: Overhead costs breakdown (weekly, cumulative)
Lines 15-23: Production data per machine
Line 24:    Raw materials inventory
Lines 25-31: Pending orders
Lines 32-37: Parts and products inventory
Lines 38-40: Demand estimates
Lines 41-42: Performance metrics
```

- **Line 1** ends in `4 4 5` in every surviving file. The first 4 is unknown.
- **Lines 2-11** are labor, setup, repair, raw materials, purchased parts, equipment, parts carrying, products carrying, demand penalty and the subtotal.
- **Lines 13-14** are quality, maintenance, training, hiring, layoff and firing, raw materials carrying, ordering, fixed expense and the subtotal.
- **Lines 15-23** are operator, part type, scheduled hours, productive hours, good pieces and rejects.
- **Line 24** is the raw material at the start, received, used and left.
- **Lines 25-31** are seven slots of week due and amount, `0. 0.` when empty: one rush order, three regular orders, then X', Y' and Z'.
- **Lines 32-37** alternate parts and products: X', X, Y', Y, Z', Z. A part has its starting stock, received, used, made and left. A product has its starting stock, made, shipped and left.
- **Lines 38-40** are the estimate, what is still owed and the total, for X, Y and Z.
- **Lines 41-42** are the standard cost, efficiency, variance per unit and on-time delivery, for the week and since week 1.

### Save File Format

Game state is saved as JSON, in `~/.local/share/prosim/saves` (or under `XDG_DATA_HOME`), and in `%APPDATA%` on Windows. Slots are `save_01.json` and up. `autosave.json` is slot 0.

```json
{
  "version": "1.0.0",
  "metadata": {
    "save_id": "abc123",
    "save_name": "Week 5",
    "created_at": "2025-12-09T10:30:00Z",
    "updated_at": "2025-12-09T12:45:00Z",
    "game_id": "xyz789",
    "company_name": "My Company",
    "current_week": 5,
    "total_costs": 45000.0,
    "save_slot": 1
  },
  "game_state": {
    "game_id": "xyz789",
    "mode": "single_player",
    "current_week": 5,
    "max_weeks": 16,
    "random_seed": 42,
    "companies": [
      {
        "company_id": 1,
        "name": "My Company",
        "inventory": { ... },
        "workforce": { ... },
        "machine_floor": { ... },
        "order_book": { ... }
      }
    ]
  },
  "config": { ... }
}
```

---

## Appendix A: ProsimTable.xls Spreadsheet Structure

The original reverse-engineering spreadsheet (`archive/spreadsheets/ProsimTable.xls`) was the primary tool used to analyze and predict PROSIM behavior. This section documents its structure for preservation purposes.

### Tabs Overview

| Tab | Purpose |
|-----|---------|
| `DECS14` | Decision entry (mirrors DECS file format) |
| `Week Sumary` | Weekly summary with current/last week tracking |
| `Weekly Planing` | Production planning calculations |
| `Entry` | Operator assignments and comparison data (includes Andy/Shorty data) |
| `Results` | Production predictions with daily (Mon-Fri) breakdown |
| `Eff` | Cost breakdown and efficiency calculations |
| `Operators` | Training matrix, operator tracking, efficiency lookups |
| `Forcasting` | Demand forecasting calculations |
| `Graph` | Reject rate analysis (source of logarithmic formula) |
| `Cost` | Detailed cost calculations |
| `Data` | Raw data and machine production tracking |

### External Dependencies

The spreadsheet references an external file `Nelson.xls` for DGET/DSUM database lookups. The formulas follow this pattern:

```
=DGET($A$6:$E$34,$C$6,$J21:$J22)  -- "days w/o" lookup
=DGET($A$6:$E$34,$D$6,$J21:$J22)  -- "days with" lookup
```

**Database structure required in Nelson.xls:**
- Row 6: Headers (`op`, `base`, `days_wo`, `days_with`, `op`)
- Rows 7-15: Operator data keyed by operator number in column E

**What the rebuilt file holds** (`archive/spreadsheets/Nelson.xls`, `Sheet1`; the original is lost, see Discoveries #2 and #10):

| Rows | Columns | Headers | Contents |
|---|---|---|---|
| 2-30 | A-B | `op`, `base` | One row for each of the 28 workers |
| 34-62 | A-D | `op`, `week`, `not_trained`, `total` | Training history |
| 34-62 | G-H | `op`, `trained` | Weeks trained |

`ProsimTable.xls` looks for the file at `C:\Operators\Nelson.xls`. If it is somewhere else, change the link in Excel under Data → Edit Links.

### Operators Tab Structure

The Operators tab contains the **Training Matrix** (verified source for `prosim/config/defaults.py`):

**Location**: Rows 6-16, Columns K-U (headers: "not trained", "A" through "J")

| Training Level | Not Trained | A | B | C | D | E | F | G | H | I | J |
|----------------|-------------|-----|-----|-----|-----|------|------|------|------|------|------|
| 0 | 20% | 61% | 79% | 89% | 96% | 100% | 103% | 106% | 108% | 109% |
| 1 | 21% | 63% | 81% | 91% | 98% | 103% | 106% | 109% | 111% | 112% |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| 9 | 22% | 67% | 87% | 98% | 105% | 110% | 113% | 116% | 118% | 120% |

**Operator tracking section** (Rows 21-38):
- Column I: Operator number
- Column J: "Not Trained" weeks (calculated via DGET)
- Column K: "Trained" weeks (calculated via DGET)
- Column L-M: Capped values (max 9 for lookup)
- Column N: Training level lookup (A-J)
- Column O: "days w/o" (from Nelson.xls)
- Column P: "days with" (from Nelson.xls)

### Results Tab Structure

Production planning with Material Requirements Planning (MRP):

**100% Estimated Section** (Rows 2-13):
- Operator efficiency and production calculations
- Formula: `Production = Hours × Efficiency × Rate`

**Material Based Estimate Section** (Rows 15-26):
- Adjusted production based on material availability
- Prime component (X', Y', Z') inventory tracking

**Daily Breakdown** (Columns L-AJ):
- Monday through Friday production scheduling
- "Next Day" inventory projections
- Reduction percentages for material constraints

### Reconstruction Notes (December 2025)

To restore full functionality of ProsimTable.xls:

1. **Nelson.xls** was reconstructed with seed data derived from:
   - Existing values in the Operators tab (Not Trained/Trained columns)
   - Formula reverse-engineering to determine required database structure
   - Training data: Op 3=18/9, Op 7=21/9, Op 26=15/5, Op 2=20/5, Op 6=18/10, Op 4=16/5, Op 1=13/6, Op 5=16/5, Op 18=12/6

2. **Column C and D** in the Operators tab (rows 6-15) were populated with training history data to support local DGET lookups

3. The spreadsheet was designed to compare multiple players' games - the Entry tab contains sections labeled "andy" and "Shorty" with their operator assignments

---

## Appendix B: Calibration Data

See [calibration_report.md](calibration_report.md) for detailed calibration findings from comparing the simulation against original REPT files.

Key findings:
- Production rates match documentation exactly
- Reject rate (of gross output) varies 1.5% - 15.14% (influenced by quality budget, floor at ~1.5%; corrected Jul 2026 per Discovery #19 — old 17.8% was a net-vs-gross artifact)
- All verified cost constants match original files
- A worker's number is the same person, at the same pace, in every company

---

*This documentation is part of the PROSIM Reconstruction Project. For player documentation, see [game_manual.md](game_manual.md).*
