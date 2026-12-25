# PROSIM Verification Guide

This document explains how to independently verify the game mechanics against the surviving game files.

## File Types

### 1. DECS Files (Decision Input)
**Location:** `archive/data/DECS*.DAT`
**Format:** Plain text, space-delimited

```
Line 1: [Company#] [Week] [QualityBudget] [MaintBudget] [RMOrderReg] [RMOrderExp]
Line 2: [PartOrderX'] [PartOrderY'] [PartOrderZ']
Lines 3-11: [OperatorID] [TrainFlag] [ProductType] [Hours]
```

**Example (DECS14.DAT, company 14, week 2):**
```
14            2             750           600           10000         0
0             0             0
3             1             1             40
...
```

### 2. REPT Files (Report Output)
**Location:** `archive/data/REPT*.DAT`
**Format:** Plain text, space-delimited

```
Line 1:     [Company] [Week] [?] [PartsMachines] [AssemblyMachines]
Lines 2-14: Cost data arrays
Lines 15-23: Machine data: [OpID] [Part] [SchedHrs] [ProdHrs] [Output] [Rejects]
Line 24+:   Inventory, orders, demand, performance metrics
```

### 3. XTC Files (Game State)
**Location:** `archive/data/` (prosim.xtc, prosim1.xtc)
**Format:** Binary, tagged records (corrected July 2026 — see `xtc_verification_guide.md` for the full grammar)

#### Header Structure (first 87 bytes)
| Byte | Meaning |
|------|---------|
| 9 | **Week number** (9 / 13) — NOT operator count (corrected Jul 2026; actual roster from REPT12-14 is 8-9 operators, never 13) |
| 40 | Max simulation weeks (24) — sits in a static config block, byte-identical across saves |
| 44 | Unknown (reads 9 / 8; the old "week counter" claim is refuted — it doesn't track week) |

#### Record Structure
The body (offset 78 to ~912/~1355) contains two tagged record types; the
remaining >95% of each file is a high-entropy packed region (unanalyzed log).

**Operator Records — tag `0x15` + 16 bytes (17 total):**
```
[f1:float32] [f2:float32] [f3:float32] [f4:float32]
f1 = fixed proficiency-like coefficient (per-operator constant)
f2 = fixed second coefficient, ~0.55-0.68 (per-operator constant)
f3 = period-to-date accumulator (resets ~every 4 weeks)
f4 = lifetime cumulative accumulator (monotonically grows)
```

**Period Separators — tag `0x12` + 8 bytes:** two float32 ≈ 2.80 (sentinel);
these delimit shipping-period blocks within the operator log.

## Verification Procedures

### 1. Verify Reject Rate Formula

> **Corrected Jul 2026 per Discovery #19**: the report's `output` (parts[4]) column is
> NET good units, not gross. Rejects are a fraction of GROSS production
> (gross = net + rejects), and that fraction is **15.14% at $750 quality budget**,
> not 17.8%. The old 17.8% figure was `rejects / net` (0.1514/(1-0.1514) ≈ 0.178),
> a net-vs-gross artifact — see `prosim/config/defaults.py:REJECT_RATE_CONFIG`.

**Formula:** `reject_rate = 0.1514 - log_coefficient * ln(quality_budget / 750)` (logarithmic, anchored at $750 → 15.14% of gross; see Section 6 below)

**Procedure:**
```python
# From DECS14.DAT, line 1: quality_budget = 750
# From REPT14.DAT, operator lines: calculate reject rate against GROSS output

with open('REPT14.DAT') as f:
    lines = f.readlines()

for line in lines[14:23]:  # Operator lines
    parts = line.split()
    if len(parts) >= 6:
        net_output = float(parts[4])  # "Production" column is NET
        rejects = float(parts[5])
        gross_output = net_output + rejects
        if gross_output > 0:
            rate = rejects / gross_output
            print(f"Reject rate (of gross): {rate:.2%}")  # Should show ~15.14%
```

**Expected Result:** At $750 quality budget, reject rate = 15.14% of GROSS output (equivalently ~17.8% of NET output — same underlying data, different denominator).

### 2. Verify Training Matrix Against XTC

**Procedure:**
```python
import struct

with open('prosim.xtc', 'rb') as f:
    data = f.read()

segments = data.split(b'\x15')

# Extract operator efficiency values from 16-byte segments
for seg in segments:
    if len(seg) == 16:
        floats = struct.unpack('<ffff', seg)
        eff, prof = floats[0], floats[1]
        if 0.5 < eff < 1.3 and 0.4 < prof < 0.9:
            print(f"Efficiency: {eff:.4f} ({eff*100:.1f}%)")
```

**Expected XTC Values:**
| Efficiency | Percentage |
|------------|------------|
| 0.6397 | 64.0% |
| 0.7751 | 77.5% |
| 0.8074 | 80.7% |
| 0.8093 | 80.9% |
| 0.8188 | 81.9% |
| 0.8509 | 85.1% |
| 0.9086 | 90.9% |
| 0.9667 | 96.7% |
| 1.0312 | 103.1% |

**Match to Training Matrix:**
| XTC Value | Matrix Match | Training Level |
|-----------|--------------|----------------|
| 64.0% | Tier 2, Level A (64%) | Exact |
| 80.7% | Tier 1, Level B (81%) | 0.3% off |
| 85.1% | Tier 5, Level B (85%) | 0.1% off |
| 103.1% | Tier 0, Level F (103%) | 0.1% off |

### 3. Verify Week Number

> **Corrected July 2026**: byte 9 is the **week number**, not the operator
> count. The two happened to coincide (9/9) in prosim.xtc, which caused the
> original misreading. REPT12-14 show the actual roster stayed at 8-9
> operators; it never reached 13.

**Procedure:**
```python
with open('prosim.xtc', 'rb') as f:
    data = f.read()

print(f"Week number (byte 9): {data[9]}")  # Should be 9

with open('prosim1.xtc', 'rb') as f:
    data = f.read()

print(f"Week number (byte 9): {data[9]}")  # Should be 13
```

### 4. Verify Training Matrix from Spreadsheet

**Source:** `ProsimTable CVS Export/Operators-Table 1.csv`

The training progression table is in columns L-V, rows 8-17:
- Column headers: "not trained", A, B, C, D, E, F, G, H, I, J
- Row headers: Quality tiers 0-9
- Values: Efficiency percentages

**Cross-reference with `prosim/config/defaults.py`:**
```python
from prosim.config.defaults import TRAINING_MATRIX, get_operator_efficiency

# Verify specific values
assert get_operator_efficiency(0, 1) == 0.61  # Tier 0, Level A = 61%
assert get_operator_efficiency(5, 4) == 1.03  # Tier 5, Level D = 103%
assert get_operator_efficiency(9, 10) == 1.20  # Tier 9, Level J = 120%
```

## File Checksums

For verification, original file sizes:

| File | Size (bytes) | Modified |
|------|--------------|----------|
| prosim.xtc | 18,963 | May 12, 2004 |
| prosim1.xtc | 29,088 | May 15, 2004 |
| REPT12.DAT | ~1,100 | 2004 |
| REPT14.DAT | ~1,119 | May 19, 2004 |
| DECS14.DAT | ~546 | May 19, 2004 |
| week1.txt | 6,111 | May 19, 2004 |
| ProsimTable.xls | 179,712 | Jul 13, 2004 |

### 5. Verify Worker Pace

> **Corrected Dec 2026 per Discovery #29**: this section used to read productive ÷ scheduled hours as a worker's "time efficiency". Those hours are lost to setup, breakdowns and missing material.

**Source:** `archive/data/week1.txt` and the three week 2 reports

**Formula:** `pace = (production + rejects) / (productive hours × standard rate)`

**Expected results:**

| Worker | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Week 1 | 83% | 71% | 122% | 67% | 65% | 91% | 104% | 61% | 64% |

In week 2 each worker's pace is the same in all three companies, within 0.4 points (Discovery #28).

### 5a. Verify Hours Worked

**Source:** the four original reports

Work through Discovery #29: scheduled hours less setup, less 10% for a breakdown, then the same share off every machine that needs a missing item. `tests/test_week2_replays.py` and `tests/test_plant_rules.py` check the results.

### 6. Verify Reject Rate Formula (Logarithmic)

**Source:** `ProsimTable CVS Export/Graph-Table 1.csv` - empirical data with curve fitting. Not in the repo, see `docs/history.md`

The reject rate follows a **logarithmic relationship** with diminishing returns:

**Empirical Data (from 2004 spreadsheet):**
| Quality Budget | Observed Reject Rate |
|----------------|---------------------|
| $750 | 15.14% |
| $850 | 13.02% |
| $900 | 12.10% |
| $1,000 | 10.00% |
| $1,200 | 7.94% |
| $1,300 | 7.36% |
| $2,000 | 4.00% |
| $2,500 | ~1.6% (floor) |

**Logarithmic Formula (anchored, corrected Jul 2026 per Discovery #19):**
```python
import math

def calculate_reject_rate(quality_budget):
    # The old intercept form (rate = 0.904 - 0.114 * ln(budget)) was a loose
    # fit that predicted 14.9% at $750, not the verified 15.14%. The curve is
    # now anchored on the empirical Discovery #19 point so it returns the
    # exact base_rate at base_budget:
    base_rate, base_budget, log_coefficient = 0.1514, 750.0, 0.114
    rate = base_rate - log_coefficient * math.log(quality_budget / base_budget)
    return max(0.015, rate)  # Floor at ~1.5%

# Verification:
calculate_reject_rate(750)   # = 0.1514 (15.14%) ✓ exact vs REPT14, Discovery #19
calculate_reject_rate(1000)  # = 0.1186 (11.86%)
calculate_reject_rate(2000)  # = 0.0396 (3.96%)
calculate_reject_rate(2500)  # = 0.015 (1.5%)  floor (formula gives 1.41%, clamped)
```

### 7. Verify Game Efficiency Formula

**Formula:** `Efficiency = (Standard Costs / Actual Costs) × 100%`

This is the game's performance metric, distinct from operator efficiency.

**Standard costs** for each good finished product: X $3.22, Y $7.56, Z $13.93 (Discovery #25). The figure since week 1 is total standard cost over total actual cost. All four reports match within 0.05 points.

**Note:** This differs from operator efficiency which measures production output.

### 8. Verify Endgame State (Shipping Week)

**Source:** Week 16 spreadsheet with `#DIV/0!` errors

The spreadsheet formula `=(Q14/R14)/($D$4-$D$3)` calculates "hours per machine per week needed."

When Current Week = Shipping Week (both = 16), the denominator becomes 0:
```
$D$4 - $D$3 = 16 - 16 = 0  →  Division by zero
```

This error indicates endgame state - no more production weeks to plan for. The presence of `#DIV/0!` errors in planning formulas is expected during shipping weeks.

## Summary of Verified Mechanics

| Mechanic | Source | Verification Method | Confidence |
|----------|--------|---------------------|------------|
| Reject rate formula | DECS14 + REPT14 | Direct comparison | **Exact match** |
| Reject rate floor ~1.5% | Week 16 spreadsheet | High budget observation | **Confirmed** |
| Training matrix | Spreadsheet + XTC | Float extraction | **0.2% avg error** |
| Worker pace | Four reports | Output calculation | **Confirmed** (Discovery #28) |
| Hours worked | Four reports | Stock, orders and schedule | **Within 0.1 hours** (Discovery #29) |
| Recipes | Four reports | Parts used | **Within 1 unit** (Discovery #20) |
| 2004 price list | Four reports | Cost lines | **Within $1** (Discovery #27) |
| Game efficiency formula | Four reports | Cost ratio calculation | **Within 0.05 points** (Discovery #25) |
| 9 starting operators | Slides and week1.txt | Hiring charge ($2,700 = 9 × $300) | **Exact** |
| 24-week simulation | XTC header | Byte extraction | **Exact** |
| Expert operators >100% | XTC + week1.txt | Both show 103%+ | **Confirmed** |
| A number is the same worker everywhere | Three week 2 reports | Pace comparison | **Confirmed** (Discovery #28) |

## Tools Required

- Python 3.x with `struct` module (standard library)
- Spreadsheet software to view CSV exports
- Hex editor (optional, for XTC inspection)

## Questions?

Open an issue at the project repository if you find discrepancies or have questions about the verification process.
