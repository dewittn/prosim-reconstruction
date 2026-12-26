# PROSIM Game Manual

> A Production Management Simulation for Learning Operations Management

## Table of Contents

1. [Introduction](#introduction)
2. [Quick Start Guide](#quick-start-guide)
3. [Game Objective](#game-objective)
4. [Production System](#production-system)
5. [Weekly Decisions](#weekly-decisions)
6. [Understanding Reports](#understanding-reports)
7. [CLI Reference](#cli-reference)
8. [Glossary](#glossary)

---

## Introduction

PROSIM is a production management simulation game where you manage a manufacturing company that produces three products: X, Y, and Z. Originally developed in 1968 by Greenlaw, Hottenstein, and Chu at Penn State University, this reconstruction preserves the educational value of the classic simulation for modern use.

As a production manager, you will make weekly decisions about:
- **Production scheduling** - Which products to make and how many hours to allocate
- **Inventory management** - Ordering raw materials and parts
- **Workforce planning** - Training, hiring, and scheduling workers
- **Budget allocation** - Quality control and maintenance spending

This manual covers the rules and the command line. On the website a plant is run from a picture of its factory or from the Classic decision sheet, and both make the same plan. The website shows the rules and prices on its own page, `/rules`, with the figures taken straight from the game's settings. That page also links to a guided week 1 for practice, and a new solo game offers the same week before it starts. It numbers the machines as the 1996 report does: 1 to 4 for parts and 1 to 5 for assembly, where this manual counts on to 9.

The simulation runs for 16 weeks (configurable), with products shipping to customers every 4 weeks. Companies are ranked by efficiency since week 1.

### What You'll Learn

PROSIM teaches fundamental operations management concepts:
- Material Requirements Planning (MRP)
- Capacity planning and scheduling
- Inventory management and EOQ principles
- Workforce management and training economics
- Cost-benefit analysis of expediting options
- Demand forecasting under uncertainty

---

## Quick Start Guide

### Installation

```bash
# Clone the repository
git clone https://github.com/dewittn/prosim-reconstruction.git
cd prosim-reconstruction

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # or `.venv\Scripts\activate` on Windows

# Install the package
pip install -e .
```

### Starting Your First Game

```bash
# Start a new game
prosim new --name "My Company"

# Or with a specific random seed (for reproducibility)
prosim new --name "My Company" --seed 42
```

### Your First Week

Week 1 has been played for you, as it was in the original. You start with its stock, its orders on the way and its report, and your first plan is for week 2.

### Basic Workflow

1. **Review** your current inventory and pending orders
2. **Forecast** demand for the shipping period
3. **Plan** production to meet forecasted demand
4. **Order** materials with appropriate lead times
5. **Schedule** machines and operators
6. **Process** the week and review results

---

## Game Objective

Companies are ranked by **efficiency since week 1**:

```
Efficiency = Standard cost ÷ Actual cost × 100%
```

- **Standard cost** is a fixed amount for each good finished product, earned in the week it is made: X $3.22, Y $7.56, Z $13.93.
- **Actual cost** is everything the company spent.

The figure since week 1 is the total standard cost over the total actual cost, for every week played.

---

## Production System

### Production Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PRODUCTION FLOW                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Raw Materials                                                       │
│       │                                                              │
│       ▼                                                              │
│  ┌─────────────────────────────────────┐                            │
│  │       PARTS DEPARTMENT              │                            │
│  │       Machines 1-4                  │                            │
│  │                                     │                            │
│  │   Raw Materials ──► Parts           │                            │
│  │   • X' parts: 60/hour               │                            │
│  │   • Y' parts: 50/hour               │                            │
│  │   • Z' parts: 40/hour               │                            │
│  └─────────────────────────────────────┘                            │
│       │                                                              │
│       ▼                                                              │
│  ┌─────────────────────────────────────┐                            │
│  │      ASSEMBLY DEPARTMENT            │                            │
│  │      Machines 5-9                   │                            │
│  │                                     │                            │
│  │   Parts ──► Finished Products       │                            │
│  │   • X products: 40/hour             │                            │
│  │   • Y products: 30/hour             │                            │
│  │   • Z products: 20/hour             │                            │
│  └─────────────────────────────────────┘                            │
│       │                                                              │
│       ▼                                                              │
│  Finished Goods Inventory ──► Customer Shipments (every 4 weeks)    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Bill of Materials

| Product | Parts used |
|---------|------------|
| X | 1 X' |
| Y | 1 X' and 1 Y' |
| Z | 1 X', 1 Y' and 1 Z' |

Rejected products use parts too. Making a part takes raw material: 1 unit for X', 2 for Y' and 3 for Z'.

### Production Rates

| Department | Product/Part | Standard Rate |
|------------|--------------|---------------|
| Parts | X' | 60 parts/hour |
| Parts | Y' | 50 parts/hour |
| Parts | Z' | 40 parts/hour |
| Assembly | X | 40 products/hour |
| Assembly | Y | 30 products/hour |
| Assembly | Z | 20 products/hour |

### Production Formula

```
Productive Hours = Scheduled Hours - Setup - Breakdown - Time lost to missing material
Gross Production = Productive Hours × Standard Rate × Worker's Pace
Rejects = Gross Production × Reject Rate
Net Production = Gross Production - Rejects
```

### Setup Time

A machine that changes to another product, or its part, loses time first: 2 hours for X, 3 for Y and 4 for Z.

### Running Short

When raw material or a part runs short, every machine that needs it loses the same share of its hours. Assembly can use the parts in stock, the parts that arrive that week, and 80% of the good parts made that week.

### Reject Rate

Part of what each machine makes is rejected: about 15% with a quality budget of $750. A higher quality budget lowers the share, up to a point.

---

## Weekly Decisions

Each week you submit decisions in five categories:

### 1. Budget Allocations

| Budget | Effect |
|--------|--------|
| **Quality Planning** | Lowers the reject rate |
| **Plant Maintenance** | Not known. In this version it doesn't change the odds of a breakdown |

### 2. Raw Materials Orders

| Order Type | Lead Time | Cost per Order |
|------------|-----------|----------------|
| **Regular** | 3 weeks | $1,200 |
| **Expedited** | 1 week | $1,200 |

### 3. Purchased Parts Orders

| Part | Lead Time | Price Each |
|------|-----------|------------|
| **X'** | 1 week | $2.55 |
| **Y'** | 1 week | $4.43 |
| **Z'** | 1 week | $6.45 |

Ordering costs $400 for each kind of part. The price is charged when the part is used.

### 4. Machine Assignments

For each of the 9 machines, you specify:
- **Worker** (a number, or 0 for nobody)
- **Part type** (1=X/X', 2=Y/Y', 3=Z/Z')
- **Scheduled hours** (0 for off, or 20 to 60 hours per week)
- **Training** (whether the worker is trained that week)

**Department assignments:**
- Machines 1-4: Parts Department (produce X', Y', Z')
- Machines 5-9: Assembly Department (produce X, Y, Z)

### 5. Workers

- Workers 1 to 9 start with the company. Workers 10 to 28 can be hired.
- Schedule a new number to **hire** that worker for $300. They work that same week.
- A number is the same person in every company.
- **Training** costs $200 a week. The worker still works, and is faster the next week.
- A worker **left off the plan** costs $200 that week. After two weeks off in a row they leave for good, for $400.
- A machine **stands empty** if its worker has left, doesn't exist, or is on another machine too.

---

## Understanding Reports

After each week, you receive a detailed report with several sections:

### Cost Report

**Per-Product Costs (X, Y, Z):**
| Cost Category | Description |
|---------------|-------------|
| Labor | $10 per scheduled hour, time and a half above 40 |
| Machine Set-Up | $20 per hour of setup |
| Machine Repair | $400 per breakdown |
| Raw Materials | Materials used in production |
| Purchased Parts | Bought parts used in assembly |
| Equipment Usage | $20 per scheduled hour, $40 on machine 9 |
| Parts Carrying | Per part in stock: X' $0.05, Y' $0.09, Z' $0.13 |
| Products Carrying | Per product in stock: X $0.10, Y $0.23, Z $0.42 |
| Demand Penalty | Per product that ships late: X $0.65, Y $1.50, Z $2.80 |

**Overhead Costs:**
| Cost Category | Description |
|---------------|-------------|
| Quality Planning | Your quality budget decision |
| Plant Maintenance | Your maintenance budget decision |
| Training Cost | $200 per worker trained |
| Hiring Cost | $300 per new hire |
| Layoff Cost | $200 for each worker left off, $400 for each who leaves |
| RM Carrying Cost | $0.03 per unit of raw material in stock |
| Ordering Cost | $1,200 per raw material order, $400 per kind of part |
| Fixed Expense | $1,500/week (constant) |

### Production Report

Shows for each machine:
- Operator assigned
- Part/product type being made
- Scheduled hours
- Productive hours (hours the machine really ran)
- Good units produced
- Rejects

### Inventory Report

Shows for each inventory type:
- Beginning inventory
- Orders received (parts, raw materials)
- Production this week
- Used in production / shipped to customers
- Ending inventory

### Demand Report

Shows:
- Estimated demand for current shipping period. In a shipping week, this is the real order
- Carryover from previous periods (unfulfilled demand)
- Total demand to meet

### Performance Measures

| Measure | Description |
|---------|-------------|
| Standard Cost | Standard cost of the good products made |
| Actual Cost | Everything you spent |
| Efficiency % | Standard ÷ Actual × 100 |
| Variance/Unit | (Standard - Actual) ÷ good products made |
| On-Time % | Units shipped on time ÷ units ordered |

The first line is for the week, the second since week 1.

The report of the last week lists no orders on the way, since nothing arrives after the game.

---

## CLI Reference

### Commands

```bash
# Start new game
prosim new --name "Company Name" [--weeks 16] [--seed 42]

# Load saved game
prosim load <slot>           # Load from save slot
prosim load --autosave       # Load from autosave
prosim load --file game.json # Load from a file

# List saved games
prosim saves

# Process week with DECS file
prosim process --decs input.DAT [--slot 1] [--output report.txt]

# The same for a game in a file. The file stays as it is, and the slot gets the played week
prosim process --decs input.DAT --state game.json [--slot 1]

# Show information
prosim info

# Show help
prosim --help
```

### Interactive Mode Options

When playing interactively, you have these choices:
1. **Enter decisions** - Submit weekly decisions
2. **View last report** - Review previous week's results
3. **Save game** - Save to a slot
4. **Export files** - Write reports to files
5. **Settings** - Rename or list workers
6. **Help** - Show in-game help
7. **Quit** - Exit (with save option)

For each machine you are asked for a worker, hours and a part type. Add `t` to the hours to train the worker, as in `40t`. The game ends after its last week.

### Save System

- **Autosave**: Automatic save after each week
- **Manual saves**: Slots 1-99 available
- **Save location**: `~/.local/share/prosim/saves/`

### Language

The game in the terminal is in English. The website can be played in other languages.

---

## Glossary

| Term | Definition |
|------|------------|
| **Assembly Department** | Machines 5-9; converts parts into finished products |
| **Carrying Cost** | Cost of holding inventory over time |
| **DECS File** | Decision input file format |
| **Demand Penalty** | Cost of products that ship late |
| **Efficiency** | Standard cost divided by actual cost |
| **Expedited Order** | Rush order with 1-week lead time |
| **Lead Time** | Time between ordering and receiving materials |
| **Parts Department** | Machines 1-4; converts raw materials into parts |
| **Productive Hours** | Hours a machine really ran |
| **Reject Rate** | Percentage of production that fails quality |
| **REPT File** | Report output file format |
| **Scheduled Hours** | Hours assigned to a machine for the week |
| **Setup Time** | Time lost when switching product types |
| **Shipping Period** | Every 4 weeks, products ship to customers |

---

## Appendix: Default Configuration

### Starting Inventory

The stock at the end of the original week 1:

| Item | Starting Amount |
|------|-----------------|
| Raw Materials | 0 units (22,000 arrive in week 2, 10,000 in week 4) |
| X' Parts | 1,139 units (600 arrive in week 2) |
| Y' Parts | 492 units (500 arrive in week 2) |
| Z' Parts | 1,517 units (400 arrive in week 2) |
| X Products | 1,472 units |
| Y Products | 1,032 units |
| Z Products | 1,317 units |

### Default Demand

| Product | Average Demand per Period |
|---------|---------------------------|
| X | 8,467 units |
| Y | 6,973 units |
| Z | 5,475 units |

The real order for each truck varies around these averages, with a standard deviation of 300 units. That figure is an assumption, because no original report from a shipping week survives.

Each weekly report gives a new estimate of the real order. The standard deviation of its error is 300 units at 3 or 4 weeks before the truck, 200 at 2 weeks and 100 at 1 week. Every company in a game sees the same estimates and gets the same orders.

The truck takes the real order plus anything late from before. The real order is shown on the report for the shipping week.

---

*This documentation is part of the PROSIM Reconstruction Project. For technical details, see [calibration_report.md](calibration_report.md). For historical context, see [history.md](history.md).*
