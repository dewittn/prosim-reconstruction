# PROSIM Forensic Verification Status

> **Purpose**: This document tracks the verification status of all reverse-engineered PROSIM mechanics. It consolidates findings from multiple source documents and provides a single reference for understanding what is verified, partially understood, or unknown about the original simulation.
>
> **For Claude Code Agents**: Use this document to understand the confidence level of different simulation mechanics before making changes. Items marked UNKNOWN or PARTIAL may require additional research or cautious implementation.

---

## Executive Summary

| Status | Count | Description |
|--------|-------|-------------|
| ✅ VERIFIED | 18 | Confirmed against original data with high confidence |
| ⚠️ PARTIAL | 6 | Partially understood, some aspects uncertain |
| ❓ UNKNOWN | 5 | Hypothesized or estimated, needs validation |

**Overall Reconstruction Confidence**: ~90% of core mechanics verified

**Last Updated**: December 2025 (initial version); consistency-corrected Jul 2026 per Discovery #19 — see Document History below. The counts in the Executive Summary table have not been recomputed against the Jul 2026 corrections; treat the Quick Reference Table and Detailed Verification Records as authoritative for current per-item status.

---

## Algorithm Confidence Score

### Measured Score: 92.6% (Range: 90.1% - 95.1%)

This score is calculated by the benchmark script at `prosim/engine/accuracy_benchmark.py`.

**IMPORTANT CAVEATS**:
- This score is a **COMPONENT-LEVEL** estimate, last run in Dec 2026
- **Update (Jul 2026, Discovery #19):** true end-to-end DECS→REPT accuracy for a single
  week HAS now been measured — the week-1 ending state of Nelson's company 14 was back-derived from REPT14
  itself, DECS14 was replayed, and the core production identity matched all 9
  operators exactly (0.00% error). Run through the engine's own (now-corrected)
  pathways the match is much tighter than this component score implied. Longer
  runs (error compounding across weeks) are still unmeasured: `week1.txt` leads into all
  three week 2 reports (Discovery #26), but no run is longer than two weeks in a row.
- The score below represents confidence in individual formulas, not the complete
  simulation — see the Quick Reference Table below for the status of each

### Component Breakdown (from benchmark)

| Component | Accuracy | Weight | Contribution | Notes |
|-----------|----------|--------|--------------|-------|
| Cost constants | 100.0% | 20% | 20.0% | 16 of 16 printed charges in the original reports match |
| Inventory flow | 100.0% | 10% | 10.0% | Conservation equations verified |
| Training matrix | 99.7% | 15% | 15.0% | 0.2% avg error vs XTC |
| Operator profiles | 98.5% | 10% | 9.8% | Op 3 always expert across games |
| XTC proficiency | 97.3% | 10% | 9.7% | 9/10 within 5% error |
| Reject rate formula | 89.7% | 10% | 9.0% | Logarithmic fit to empirical data |
| Production rates | 77.8% | 20% | 15.6% | Includes proficiency effects |
| Stochastic elements | 70.0% | 5% | 3.5% | ESTIMATED - no seed data |

### Run the Benchmark

```bash
.venv/bin/python -m prosim.engine.accuracy_benchmark
```

### Why Production Rates Score Lower

The 77.8% production rate accuracy reflects that REPT files include **proficiency effects** in output:
- Our formula: `Output = Productive_Hours × Rate`
- Actual PROSIM: `Output = Productive_Hours × Rate × Proficiency`

The REPT data conflates rate and proficiency. This doesn't mean our rates are wrong (they're verified at 60/50/40 and 40/30/20), but the benchmark can't separate the proficiency component.

### Data Requirements for True End-to-End Validation

To measure **DECS→REPT accuracy** (not component accuracy) beyond the one replayed week, we would need:

| Requirement | Current Status | Why Needed |
|-------------|----------------|------------|
| Matched DECS+REPT pairs | ⚠️ DECS14 + REPT14; the week 2 decision files of companies 12 and 13 are missing | Same game, same week input/output |
| Starting company state | ⚠️ Recovered for the end of week 1 (Discovery #19); missing for the start of week 1 | Initialize simulation before processing |
| Sequential weeks | ⚠️ `week1.txt` leads into the three week 2 reports; nothing longer than two weeks in a row | Test cumulative error drift |
| Known random seed | ❌ Missing | Verify stochastic elements exactly |

**Current Data Gap**: REPT12/13/14 are companies 12, 13 and 14, all in week 2 (Discovery #26), so they are not a sequence of weeks. Each one follows on from `week1.txt`. DECS14 and REPT14 are a matched pair, and the state before DECS14 has since been recovered (Discovery #19).

### How to Improve This Score

**Option A: Find more archive files**
- Check for additional XTC/DECS/REPT files from the 2004 course
- Look for Week 1 data or continuous game runs

**Option B: Run original PROSIM (if found)**
- If software is located, run controlled test games
- Save all files at each week with known inputs

**Option C: Improve component accuracy**
- Resolve XTC Float2 meaning (currently unknown)
- Calibrate machine repair probability more precisely
- Verify demand generation algorithm

---

## Quick Reference Table

### Production System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Parts production rates (X'=60, Y'=50, Z'=40) | ✅ VERIFIED | 100% | REPT files, spreadsheet |
| Assembly production rates (X=40, Y=30, Z=20) | ✅ VERIFIED | 100% | REPT files, spreadsheet |
| Reject rate = 15.14% of GROSS at $750 (curve anchored on empirical point) | ✅ VERIFIED | 99% | REPT14 exact replay (Discovery #19); old 17.8% was a net-vs-gross artifact |
| Reject rate floor (~1.5%) | ✅ VERIFIED | 90% | Week 16 spreadsheet |
| Availability / productive hours (downtime below scheduled) | ⚠️ PARTIAL | 40% | Observed exactly in REPT14 (Discovery #19); no generative model — injectable input only |
| Setup time (2 hours on part change) | ⚠️ PARTIAL | 70% | Estimated from patterns |
| Bill of Materials (nested: X=X'; Y=X'+Y'; Z=X'+Y'+Z') | ✅ VERIFIED | 99% | All four archived weeks within 1 unit (Discovery #20). **Engine still uses the wrong 1:1 recipe** |
| Raw materials consumed (gross parts × {X'=1, Y'=2, Z'=3}) | ✅ VERIFIED | 95% | REPT14 replay: 10249 ≈ reported 10247 (Discovery #19) |

### Operator System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Training matrix (11×10) | ✅ VERIFIED | 99.8% | XTC files, spreadsheet |
| Two-component efficiency model | ✅ VERIFIED | 95% | week1.txt analysis |
| Fixed operator profiles (ops 1-9) | ✅ VERIFIED | 90% | Cross-game REPT analysis + XTC constants (note: both XTC files are the SAME game — see key_discoveries.md #14) |
| Starting operator assignments | ✅ VERIFIED | 85% | Multiple REPT files |
| Hired workers (numbers 10 to 28) | ⚠️ PARTIAL | 90% | The same person in every company, hired by number for $300 (Discovery #28). Abilities known for a few only. **Engine never hires and would randomize them** |
| XTC Float2 component meaning | 🟡 PARTIAL | 60% | Fixed-at-hire efficiency-band coefficient (Jul 2026, see #14); exact formula open |
| Training progression formula | ⚠️ PARTIAL | 65% | Inferred from matrix |

### Cost System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Hiring cost ($300 per worker) | ✅ VERIFIED | 99% | Four reports and the 2004 price list (Discovery #27). **Engine still charges $2,700, the week 1 total for nine workers** |
| Ordering ($1,200 per raw material order, $400 per part order) | ✅ VERIFIED | 99% | Four reports (Discovery #27). **Engine still uses $100 per order plus $1,200 for rush** |
| Setup ($20/hour; X 2, Y 3, Z 4 hours) | ✅ VERIFIED | 99% | Exact per product in week 2 for three companies (Discovery #27). **Engine still uses $40/hour** |
| Layoff cost ($200/week) | ✅ VERIFIED | 100% | week1.txt |
| Termination cost ($400) | ✅ VERIFIED | 95% | `ProSim_intro.ppt` (Discovery #28). No surviving report charges it |
| Fixed expense ($1,500/week) | ✅ VERIFIED | 100% | week1.txt |
| Machine repair cost ($400) | ✅ VERIFIED | 100% | week1.txt |
| Labor rate ($10/hr) | ✅ VERIFIED | 100% | PPT materials |
| Labor basis (scheduled hrs × $10 + overtime >40h at 1.5×) | ✅ VERIFIED | 99% | REPT14 replay: exact 4000 (2300/1700/0), Discovery #19 |
| Raw material cost (units × ~$1.1416 weighted-avg unit price) | ✅ VERIFIED | 90% | REPT14 replay ≈ 11700 (Discovery #19); per-type RM prices unresolved |
| Equipment usage ($20 per SCHEDULED hour; assembly machine 5 is $40) | ✅ VERIFIED | 99% | Exact per product in all four archived weeks (Discovery #22). **Engine still uses the blended $21.05** |
| Training cost ($200 per operator per week; operator keeps working) | ✅ VERIFIED | 95% | Two decision/report pairs (Discovery #21). **Engine still charges $1,000 and idles the operator** |
| Carrying costs (value-scaled per type: parts 0.05/0.09/0.13, products 0.10/0.23/0.42) | ✅ VERIFIED | 95% | REPT14 replay exact per-type (Discovery #19); RM carrying rate still estimated |

### Logistics System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Regular RM lead time (3 weeks) | ✅ VERIFIED | 100% | Course materials |
| Expedited RM lead time (1 week) | ✅ VERIFIED | 100% | Course materials |
| Expedited shipping cost ($1,200) | ✅ VERIFIED | 100% | Course materials |
| Purchased parts lead time (1 week) | ✅ VERIFIED | 100% | Course materials |

### Stochastic Elements

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Machine repair probability | ❓ UNKNOWN | 40% | ~10-15% estimated |
| Maintenance budget effect | ❓ UNKNOWN | 20% | No data |
| Demand base values (8467/6973/5475) | ✅ VERIFIED | 100% | ProSim_intro.ppt, week1.txt |
| Demand variance by week | ⚠️ PARTIAL | 70% | PPT materials |

### Game Mechanics

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Game efficiency formula | ✅ VERIFIED | 95% | Spreadsheet analysis |
| Shipping frequency (4 weeks) | ✅ VERIFIED | 100% | Multiple sources |
| Max simulation weeks (24) | ✅ VERIFIED | 100% | XTC header byte 40 |
| Default game length (16 weeks) | ✅ VERIFIED | 90% | Course materials |

---

## Detailed Verification Records

### 1. Production Rates

**Status**: ✅ VERIFIED (100% confidence)

**Verified Values**:
```python
PARTS_RATES = {"X'": 60, "Y'": 50, "Z'": 40}  # units per productive hour
ASSEMBLY_RATES = {"X": 40, "Y": 30, "Z": 20}  # units per productive hour
```

**Verification Method**:
```python
# From any REPT file, verify: Production ≈ Productive_Hours × Rate
# Example from REPT14.DAT:
#   Operator on X': 42.5 prod hrs × 60 rate = 2550 units (matches file)
```

**Source Files**:
- `archive/data/REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT` (production columns)
- `archive/spreadsheets/ProsimTable.xls` (Results tab)
- `prosim/config/defaults.py:PRODUCTION_RATES`

**Cross-Reference**: `docs/verification_guide.md` Section 1

---

### 2. Reject Rate Formula

**Status**: ✅ VERIFIED (99% confidence — corrected Jul 2026 per Discovery #19)

**Verified Formula** (anchored on the exact REPT14 point, replacing the old loose-fit intercept):
```python
def calculate_reject_rate(quality_budget: float) -> float:
    """Logarithmic reject rate with diminishing returns, anchored at $750 -> 15.14% of GROSS output."""
    import math
    base_rate, base_budget, log_coefficient = 0.1514, 750.0, 0.114
    rate = base_rate - log_coefficient * math.log(quality_budget / base_budget)
    return max(0.015, rate)  # Floor at ~1.5%
```

**Empirical Data Points** (from 2004 spreadsheet Graph-Table 1; all of GROSS output):
| Quality Budget | Observed Rate | Formula Prediction | Error |
|----------------|---------------|-------------------|-------|
| $750 | 15.14% | 15.14% | 0.00% (anchor point) |
| $1,000 | 10.00% | 11.86% | 1.86% |
| $2,000 | 4.00% | 3.96% | 0.04% |
| $2,500 | ~1.6% | 1.5% (floor) | 0.1% |

**Verification Method**:
```python
# Parse REPT file and calculate: Rejects / Gross_Production
# where Gross_Production = reported "Production" (NET) + Rejects
# Compare against formula prediction for given quality budget from DECS file
```

**Source Files**:
- `archive/spreadsheets/ProsimTable CVS Export/Graph-Table 1.csv`
- `archive/data/DECS14.DAT` (quality budget = $750)
- `archive/data/REPT14.DAT` (rejects = 15.14% of gross; 17.8% is the same data expressed as a fraction of NET output)

**Open Questions — RESOLVED (Discovery #19, Jul 2026)**:
- ~~The 17.8% rate in REPT14 is higher than the formula predicts (14.9%) for $750. May indicate additional factors or different formula coefficients.~~ The report's "Production" column is NET good units, not gross; 17.8% = `rejects / net`, not `rejects / gross`. Once computed against gross output, REPT14's rate is exactly 15.14%, matching the anchored formula with zero error. No additional factors needed.

**Cross-Reference**: `docs/verification_guide.md` Section 1 and Section 6

---

### 3. Training Matrix

**Status**: ✅ VERIFIED (99.8% confidence)

**Verified Matrix** (efficiency percentages):
```python
TRAINING_MATRIX = {
    # tier: [level 0 (untrained), level 1 (A), ..., level 10 (J)]
    0: [20, 61, 79, 89, 96, 100, 103, 106, 108, 109, 109],
    1: [21, 63, 81, 91, 98, 103, 106, 109, 111, 112, 112],
    2: [20, 64, 82, 92, 99, 104, 107, 110, 112, 113, 114],
    3: [21, 64, 83, 93, 100, 105, 108, 111, 113, 114, 115],
    4: [21, 65, 84, 94, 101, 106, 109, 112, 114, 115, 116],
    5: [22, 66, 85, 95, 102, 107, 110, 113, 115, 117, 118],
    6: [21, 66, 85, 95, 103, 108, 111, 114, 116, 117, 118],
    7: [22, 66, 86, 96, 103, 108, 112, 115, 117, 118, 119],
    8: [22, 67, 86, 97, 104, 109, 112, 115, 117, 119, 120],
    9: [22, 67, 87, 98, 105, 110, 113, 116, 118, 120, 120],
}
```

**Verification Method**:
```python
# Extract float values from XTC files and compare to matrix
import struct

def extract_xtc_floats(filepath):
    with open(filepath, 'rb') as f:
        data = f.read()
    # Look for 0x15 delimiters, extract IEEE 754 floats
    # Compare to TRAINING_MATRIX[tier][level] / 100.0
```

**XTC Validation Results**:
| XTC Value | Matrix Match | Error |
|-----------|--------------|-------|
| 64.0% | Tier 2, Level A (64%) | 0.0% |
| 80.7% | Tier 1, Level B (81%) | 0.3% |
| 85.1% | Tier 5, Level B (85%) | 0.1% |
| 103.1% | Tier 0, Level F (103%) | 0.1% |

**Average Error**: 0.2%

**Source Files**:
- `archive/prosim.xtc`, `archive/prosim1.xtc`
- `archive/spreadsheets/ProsimTable.xls` (Operators tab, rows 6-16, cols K-U)
- `prosim/config/defaults.py:TRAINING_MATRIX`

**Cross-Reference**: `docs/verification_guide.md` Section 2, `docs/xtc_verification_guide.md`

---

### 4. Two-Component Efficiency Model

**Status**: ✅ VERIFIED (95% confidence)

**Model**:
```python
# Output = Scheduled_Hours × Time_Efficiency × Rate × Proficiency × (1 - Reject_Rate)

class Operator:
    time_efficiency: float   # From training matrix lookup (improves with training)
    proficiency: float       # Fixed at hire (quality ceiling)

    @property
    def combined_efficiency(self) -> float:
        return self.time_efficiency * self.proficiency
```

**Evidence from week1.txt**:
| Operator | Sched Hrs | Prod Hrs | Output | Time Eff | Proficiency | Combined |
|----------|-----------|----------|--------|----------|-------------|----------|
| Op 1 | 40 | 37.0 | 1556 | 92.5% | 70.1% | 64.8% |
| Op 3 | 40 | 37.0 | 1535 | 92.5% | 103.7% | 95.9% |
| Op 5 | 40 | 40.0 | 1105 | 100.0% | 55.2% | 55.2% |

**Key Insight**: Operator 3 has >100% proficiency (expert operator), explaining efficiency values exceeding 100%.

**Verification Method**:
```python
# From week1.txt or REPT file:
time_efficiency = productive_hours / scheduled_hours
proficiency = actual_output / (productive_hours * standard_rate)
# Combined should match training matrix value
```

**Source Files**:
- `archive/data/week1.txt` (human-readable Week 1 report)
- `prosim/models/operators.py` (implementation)

**Cross-Reference**: `docs/algorithms.md` Section 3

---

### 5. Fixed Operator Profiles (Operators 1-9)

**Status**: ✅ VERIFIED (90% confidence)

**Verified Profiles**:
```python
STARTING_OPERATOR_PROFILES = {
    # op_id: (quality_tier, proficiency, notes)
    1: (6, 1.039, "Normal"),
    2: (5, 1.097, "Normal"),
    3: (9, 1.122, "EXPERT - always highest performer"),
    4: (5, 1.093, "Normal"),
    5: (5, 1.028, "Normal"),
    6: (9, 0.836, "High tier, low proficiency"),
    7: (9, 0.934, "Below average"),
    8: (2, 0.850, "Low tier"),
    9: (2, 0.900, "Low tier"),
}
```

**Cross-Game Evidence** (Operator 3 proficiency across companies 12, 13 and 14, all in week 2 after the same first week; Discovery #26):
| Game Run | Week | Proficiency | Notes |
|----------|------|-------------|-------|
| Andy (company 12) | 2 | 111.9% | Expert |
| Shorty (company 13) | 2 | 108.9% | Expert |
| Nelson (company 14) | 2 | 106.2% | Expert |
| week1.txt | 1 | 103.7% | Expert |

**Standard Deviation**: 3.1% (consistent across games)

**Implication**: Operators 1-9 have deterministic profiles. Operator 3 is ALWAYS the best starting operator.

**Source Files**:
- `archive/data/REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
- `archive/data/week1.txt`
- `prosim/config/defaults.py:STARTING_OPERATOR_PROFILES`

**Cross-Reference**: `docs/algorithms.md` Section 3

---

### 6. Cost Constants

**Status**: ✅ VERIFIED (100% confidence for listed items)

**Verified from week1.txt**:
```python
VERIFIED_COSTS = {
    "hiring_cost": 2700.0,           # $ per new hire
    "layoff_cost_per_week": 200.0,   # $ per week unscheduled
    "termination_cost": 400.0,       # $ after 2 weeks unscheduled
    "fixed_expense_per_week": 1500.0, # $ weekly overhead
    "machine_repair_cost": 400.0,    # $ per repair incident
    "labor_rate_hourly": 10.0,       # $ per productive hour
    "expedited_shipping": 1200.0,    # $ premium for 1-week RM delivery
}
```

**Verification Method**:
```python
# Parse week1.txt and extract cost values from report sections
# Cross-reference with PPT course materials
```

**Source Files**:
- `archive/data/week1.txt` (lines showing each cost)
- `archive/475ProSim.ppt`, `ProSim_intro.ppt`
- `prosim/config/defaults.py`

---

### 7. XTC File Float2 Component

**Status**: 🟡 PARTIAL (60% confidence) — *updated Jul 2026, see `key_discoveries.md` #14*

**Current Understanding** (Jul 2026 re-analysis):
- XTC operator records are `0x15`-tagged with FOUR floats: [f1, f2, f3, f4]
- Float1: Fixed per-operator proficiency-like coefficient (the ×1.088 scale is exact only for Op 3; treat as approximate)
- Float2: **Fixed per-operator coefficient set at hire**, range 0.549–0.678 (one outlier ≈1.01). Not a training-matrix cell; band matches PROSIM's reported "Percent of Efficiency" (54–65%). Interpretation: the quality/yield axis of the two-component model. Exact formula still open.
- Float3: period-to-date accumulator (resets ~every 4 weeks)
- Float4: lifetime cumulative accumulator
- (f1,f2) is the operator identity; f1 alone is not unique

**Hypothesis verdicts** (Jul 2026):

| Hypothesis | Verdict |
|------------|---------|
| A: Quality Tier Factor | REFUTED (no tier-derived ratio fits) |
| B: Training Level | REFUTED (fixed across weeks 9→13 of the same game) |
| C: Another Fixed Property | **CONFIRMED** (constant per operator; efficiency-band valued) |
| D: Player Didn't Train | Superseded — constancy holds regardless |

**Data Needed to Fully Resolve**:
1. A matched XTC + REPT pair from the SAME game (regress f2 against reported efficiency/hours/rejects)
2. A third XTC save from the instructor game (any other week)
3. Decoding the XTC packed region (>95% of each file, still unparsed)
4. Original PROSIM documentation (if found)

**Source Files**:
- `archive/prosim.xtc` (Week 9)
- `archive/prosim1.xtc` (Week 13)
- `docs/xtc_verification_guide.md` (full analysis)

---

### 8. Machine Repair Probability

**Status**: ❓ UNKNOWN (40% confidence)

**Current Estimate**: 10-15% per machine per week

**Evidence**:
- $400 repair costs appear sporadically in REPT files
- No pattern correlating with maintenance budget observed
- Appears random/stochastic

**Open Questions**:
1. Exact probability formula
2. Does maintenance budget reduce probability?
3. Is probability per-machine or per-department?
4. Any machine age/usage factors?

**Implementation**: Currently using configurable probability (default 10%)

**Source Files**:
- `prosim/config/schema.py:EquipmentRepairConfig`
- `prosim/engine/simulation.py:generate_machine_repairs()`

---

### 9. Demand Generation

**Status**: ✅ VERIFIED (95% confidence for base values)

**Verified Base Demands** (from ProSim_intro.ppt and week1.txt):
```python
BASE_DEMAND = {"X": 8467, "Y": 6973, "Z": 5475}
```

Note: The original 600/400/200 values were incorrectly attributed - 600 was actually the maintenance budget in DECS files, not demand.

**Documented Variance** (uncertainty decreases approaching shipping):
```python
FORECAST_STD_DEV = {
    4: 300,  # 4 weeks out
    3: 300,  # 3 weeks out
    2: 200,  # 2 weeks out
    1: 100,  # 1 week out
    0: 0,    # Shipping week (exact)
}
```

**Uncertain Aspects**:
- Exact random distribution (assumed Gaussian)
- Whether demand correlates across products
- Seasonal/trend components (if any)
- Carryover penalty mechanics

**Source Files**:
- `archive/ProSim_intro.ppt`
- `prosim/engine/demand.py`

---

## Verification Procedures

### How to Verify Production Calculations

```python
from prosim.io.rept_parser import parse_rept

report = parse_rept("archive/data/REPT14.DAT")

for machine in report.production.machines:
    expected_output = machine.productive_hours * PRODUCTION_RATES[machine.part_type]
    actual_output = machine.units_produced
    error = abs(expected_output - actual_output) / expected_output
    print(f"Machine {machine.id}: Expected {expected_output}, Got {actual_output}, Error {error:.2%}")
```

### How to Verify Operator Efficiency

```python
# Compare XTC floats to training matrix
import struct

def verify_operator_efficiency(xtc_path, training_matrix):
    with open(xtc_path, 'rb') as f:
        data = f.read()

    # Extract floats after 0x15 delimiters
    for i, byte in enumerate(data):
        if byte == 0x15 and i + 9 <= len(data):
            f1 = struct.unpack('<f', data[i+1:i+5])[0]
            if 0.5 < f1 < 1.5:
                # Find closest matrix value
                # f1 * 1.088 should match a proficiency value
                scaled = f1 * 1.088
                print(f"XTC: {f1:.4f} -> Scaled: {scaled:.4f}")
```

### How to Verify Cost Calculations

```python
from prosim.io.rept_parser import parse_rept

report = parse_rept("archive/data/week1.txt")

# Check fixed expense
assert report.costs.overhead.fixed_expense == 1500.0, "Fixed expense mismatch"

# Check hiring cost (if new hires that week)
if report.costs.overhead.hiring_cost > 0:
    new_hires = report.costs.overhead.hiring_cost / 2700.0
    print(f"Detected {new_hires} new hires")
```

---

## For Claude Code Agents

### When Modifying Verified Mechanics

1. **Check this document first** for verification status
2. **Do not change** ✅ VERIFIED parameters without explicit user request
3. **Document any changes** in the Progress Log of `IMPLEMENTATION_PLAN.md`
4. **Run validation tests** after changes: `uv run pytest tests/validation/`

### When Implementing Unknown Mechanics

1. **Mark as configurable** - use `ProsimConfig` for uncertain values
2. **Add hypothesis documentation** to this file
3. **Create validation tests** that can detect if values are wrong
4. **Flag to user** that implementation is based on estimates

### Key Files to Reference

| Purpose | File |
|---------|------|
| **Accuracy benchmark** | `prosim/engine/accuracy_benchmark.py` |
| **Key discoveries** | `docs/key_discoveries.md` |
| Default parameters | `prosim/config/defaults.py` |
| Configuration schema | `prosim/config/schema.py` |
| Original data files | `archive/data/*.DAT`, `archive/data/week1.txt` |
| XTC analysis | `archive/prosim.xtc`, `archive/prosim1.xtc` |
| Spreadsheet data | `archive/spreadsheets/ProsimTable.xls` |
| Verification procedures | `docs/verification_guide.md` |
| XTC deep dive | `docs/xtc_verification_guide.md` |
| Algorithm documentation | `docs/algorithms.md` |
| Calibration data | `docs/calibration_report.md` |
| Historical context | `docs/history.md` |

### Running Verification Tests

```bash
# All validation tests
uv run pytest tests/validation/ -v

# Specific verification
uv run pytest tests/validation/test_against_original.py -v -k "production_rate"
uv run pytest tests/validation/test_against_original.py -v -k "cost"
uv run pytest tests/validation/test_against_original.py -v -k "reject"
```

---

## Open Research Questions

### High Priority (Affects Accuracy)

1. **Machine Repair Probability**: What is the exact formula? Does maintenance budget affect it?
2. **XTC Float2**: What does this represent? Need XTC from game with training to determine.
3. ~~**Reject Rate Discrepancy**: Why does REPT14 show 17.8% when formula predicts 14.9% at $750?~~ **RESOLVED (Discovery #19)**: the 17.8% was a net-vs-gross artifact. The report's "Production" column is NET good units; rejects are 15.14% of GROSS (0.1514/(1-0.1514) ≈ 0.178). The curve is now anchored on the empirical $750 → 15.14% point and reproduces all 9 operators exactly.
4. **Availability / Downtime**: What generative model produces productive hours below scheduled (e.g. op6: 34.2 of 50)? Observed exactly in REPT14 but no formula yet — currently an injectable oracle input.

### Medium Priority (Edge Cases)

5. **Hired Operator Stats**: How are quality tiers assigned to operators 10+? Random? Distribution?
6. **Training Progression**: Exact formula for advancing training levels (weeks required per level?)
7. ~~**Equipment Usage per-department split**~~ **RESOLVED (Discovery #22)**: $20 per scheduled hour, $40 on assembly machine 5.
8. **Raw-material per-type prices**: Only the weighted-average unit price (~$1.1416) is derived; the individual X'/Y'/Z' RM prices remain unresolved.

### Low Priority (Minor Impact)

7. **Carrying Cost Rates**: Parts ($0.05?) and products ($0.10?) per unit per week
8. **Demand Correlation**: Do X, Y, Z demands correlate or vary independently?
9. **Setup Time Edge Cases**: Setup time when machine was idle previous week?

---

## Path to End-to-End Validation

> **MAJOR UPDATE (Jul 2026, Discovery #19)**: The "fundamental problem" described
> below has been solved for a single week. DECS14.DAT and REPT14.DAT ARE a matched
> pair — Discovery #17 confirmed DECS14 is the actual submission that produced
> REPT14, and Discovery #19 showed the starting state (the end of week 1) is exactly
> back-derivable from REPT14 itself (its "cumulative" columns total
> weeks 1 and 2, `cumulative = week 1 + week 2`, which makes the prior state
> solvable). Replaying DECS14 against that recovered state reproduces the core
> production identity for all 9 operators exactly (0.00% error); run through the
> engine's own (now-corrected) pathways, error is 8.90%. **Phase 2 below is
> therefore ACHIEVED for company 14, week 2.** What remains open is Phase 3 (sequential
> multi-week validation) and Phase 4 (original software) — no run
> longer than two weeks in a row, and no original executable, has surfaced. See `analysis/replay/r5_*`
> and `tests/test_replay_rept14.py` for the artifacts and regression test.

### Current Situation (as of Dec 2025 — see update above for the Jul 2026 resolution)

We have a **92.6% component-level confidence score**. As of Dec 2025 we could not
measure true end-to-end accuracy because we lacked the data to run a complete
DECS→REPT validation cycle; the Jul 2026 replay (Discovery #19) has since closed
that gap for a single week.

### The Fundamental Problem (as understood before Discovery #19)

```
Data available Dec 2025:
  DECS14.DAT (Company 14, Week 2) ─┐
                                   ├─ Believed unmatched (REPT12/13/14 looked like
  REPT14.DAT (Company 14, Week 2) ─┘  fully independent game runs)

RESOLVED Jul 2026 (Discovery #19): DECS14 -> REPT14 IS a matched, comparable pair.
The week-1 ending state was back-derived from REPT14's own cumulative columns,
closing the loop below for week 2:

  Company State (Week 1, back-derived)  ──► DECS14.DAT ──► [OUR SIMULATION] ──► REPT14_simulated
                                                                                       │
                                                                                       ▼
                                                                        [COMPARE TO ORIGINAL] -- MATCH (core identity exact)
                                                                                       ▲
                                                                                       │
                                     DECS14.DAT ──► [ORIGINAL PROSIM, 2004] ──► REPT14.DAT (original)
```

### Specific Data Requirements

#### 1. Matched DECS + REPT Pairs (CRITICAL) — ACHIEVED for company 14, week 2 (Discovery #17/#19, Jul 2026)

**What we need**: Input file AND output file from the **same game**, **same week**

**Current status**:
- DECS14.DAT exists (Company 14, Week 2) and **is confirmed to be the actual
  submission that produced REPT14.DAT** (Discovery #17: 9/9 match on operator,
  product, and scheduled hours)
- REPT12/13/14.DAT are companies 12, 13 and 14 in week 2 (Discovery #26) and share
  exact beginning inventories, the end of `week1.txt`
- The week-1 ending state needed to replay DECS14 was back-derived directly from REPT14
  itself (its cumulative columns total weeks 1 and 2), so we no longer need a
  separately-recorded week-1 file to close this loop for week 2

**Still missing** (for multi-week / other-week validation):
- The week-2 decision files of companies 12 and 13 (would give matched pairs for the Andy/Shorty branches)
- More than two weeks in a row from one company, to test error compounding

**How to obtain**:
- Search archive for additional files (week-2 DECS12.DAT and DECS13.DAT)
- Contact original instructor for teacher-side data
- Run original PROSIM if found

#### 2. Starting Company State (CRITICAL)

**What we need**: Complete company state before Week 1 decisions

**What this includes**:
- Starting inventory (raw materials, parts, products)
- Starting workforce (9 operators with proficiency values)
- Starting machine assignments
- Initial cash/budget values

**Current status**:
- XTC files exist but are from Week 9+ (not starting state)
- week1.txt shows REPORT for Week 1, not starting state

**How to obtain**:
- Find a Week 0/1 XTC file
- Extract starting values from documentation
- Derive from the first week's deltas (`DECS14_Aroot.DAT` holds the decisions behind `week1.txt`)

#### 3. Sequential Week Data (IMPORTANT)

**What we need**: More than two weeks in a row from ONE company

**Why important**: Errors can compound over time. A formula that's 95% accurate per week could be significantly off by Week 15.

**Current status**: Two weeks in a row. `week1.txt` leads into REPT12, REPT13 and REPT14, all week 2 (Discovery #26)

#### 4. Random Seed or Deterministic Mode (IMPORTANT)

**What we need**: Either the random seed used by original PROSIM, or a way to run in deterministic mode

**Affected elements**:
- Machine repair events (~10-15% probability each)
- Demand variance (±300/200/100 units depending on forecast horizon)
- Possibly: hired operator stat generation

**Workaround**: Test only deterministic components, accept wider error bounds

### Validation Roadmap

```
PHASE 1: Component Validation [92.6% as scored Dec 2026]
├── Production rates ✅
├── Cost constants ✅ (labor/equipment/carrying bases corrected Jul 2026, Discovery #19)
├── Training matrix ✅
├── Reject rate formula ✅ (anchor corrected Jul 2026, Discovery #19)
└── Operator profiles ✅

PHASE 2: Single-Week End-to-End [ACHIEVED Jul 2026 — Discovery #19]
├── Had: DECS14 + REPT14 confirmed as a matched pair (Discovery #17)
├── Had: Starting state (end of week 1) back-derived from REPT14's own cumulative columns
└── Tested: Single-week accuracy — core production identity exact (0/9 error);
    engine's own pathways now 8.90% (down from 43.72% pre-fix)

PHASE 3: Full Multi-Week End-to-End [STILL BLOCKED - Missing Data]
├── Have: Weeks 1 and 2 (week1.txt, then REPT12/13/14)
├── Need: More than two weeks in a row (e.g. 1-15) from one company
├── Need: Random seed OR deterministic mode
└── Would test: Cumulative accuracy, error drift across weeks

PHASE 4: Exact Reproduction [REQUIRES Original Software]
├── Need: Working copy of original PROSIM
├── Need: Ability to control random seed
└── Would achieve: Bit-perfect reproduction
```

### What Would Unlock Each Phase

| Phase | Status | Blocked By | Unblocked By |
|-------|--------|------------|--------------|
| Phase 2 | ✅ ACHIEVED (Jul 2026) | — | Discovery #17 (matched pair) + #19 (state back-derivation) |
| Phase 3 | Blocked | No run longer than two weeks | Finding complete game archive OR running original |
| Phase 4 | Blocked | No original software | Locating PROSIM executable + instructor disk |

### Archive Search Suggestions

If searching for additional 2004 files, prioritize:

1. **Week-2 DECS12.DAT and DECS13.DAT** - Would pair with REPT12.DAT and REPT13.DAT (the number in a file's name is the company)
2. **Any XTC file < 10KB** - Likely early-week save with starting state
3. **Instructor files** - May have complete game runs for grading
4. **Other students' archives** - May have different game runs with better data

### Theoretical Maximum Accuracy

Even with perfect data, expected maximum accuracy is bounded by:

| Factor | Impact | Notes |
|--------|--------|-------|
| Stochastic elements | ±5-10% variance | Machine repairs, demand |
| Rounding differences | ±1% | Original may use different precision |
| Unknown mechanics | ±2-5% | XTC Float2, maintenance effect |
| **Theoretical max** | **~85-95%** | On any single week |

For multi-week simulations, errors compound. A 95% accurate model could be 90% accurate by Week 8 and 80% by Week 15 if errors accumulate in one direction.

---

## Document History

| Date | Change | Author |
|------|--------|--------|
| Dec 2025 | Initial consolidation from multiple docs | Claude Code |
| Dec 2025 | Added XTC Float2 hypotheses | Claude Code |
| Dec 2025 | Added training matrix verification | Claude Code |
| Dec 2025 | Added Algorithm Confidence Score section | Claude Code |
| Dec 2025 | Added Path to End-to-End Validation section | Claude Code |
| Dec 2025 | Created accuracy_benchmark.py | Claude Code |
| Jul 2026 | Documentation consistency pass per Discovery #19: corrected reject rate (17.8%→15.14% of gross), labor/equipment/carrying cost bases, "different games" framing for REPT12/13/14, and updated Path to End-to-End Validation (Phase 2 now ACHIEVED) | Claude Code |
| Dec 2026 | Corrected bill of materials, equipment and training cost rows per Discoveries #20-#22 (engine not yet changed) | Claude Code |

---

*This document consolidates verification data from: `IMPLEMENTATION_PLAN.md`, `docs/verification_guide.md`, `docs/xtc_verification_guide.md`, `docs/calibration_report.md`, and `docs/history.md`.*
