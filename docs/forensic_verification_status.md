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
uv run python -m prosim.engine.accuracy_benchmark
```

### Why Production Rates Score Lower

The benchmark compares output with `Productive_Hours × Rate`, but a report's output also depends on the worker: `Productive_Hours × Rate × Pace`. The engine includes pace; the benchmark leaves it out.

The REPT data conflates rate and pace. This doesn't mean our rates are wrong (they're verified at 60/50/40 and 40/30/20), but the benchmark can't separate the pace component.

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
| Productive hours (scheduled less setup, breakdowns and missing material) | ✅ VERIFIED | 95% | Predicts every machine's hours in all four reports (Discovery #29). The 10% a breakdown takes is inferred from one case |
| Setup time (X 2, Y 3, Z 4 hours on part change) | ✅ VERIFIED | 99% | Hours and charges in the week 2 reports (Discoveries #27, #29) |
| Bill of Materials (nested: X=X'; Y=X'+Y'; Z=X'+Y'+Z') | ✅ VERIFIED | 99% | All four archived weeks within 1 unit (Discovery #20) |
| Raw materials consumed (gross parts × {X'=1, Y'=2, Z'=3}) | ✅ VERIFIED | 95% | REPT14 replay: 10249 ≈ reported 10247 (Discovery #19) |

### Operator System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Training matrix (11×10) | ✅ VERIFIED | 99.8% | XTC files, spreadsheet |
| Pace = training matrix × proficiency | ⚠️ PARTIAL | 80% | Each worker's pace is the same in every company (Discovery #28). How it splits into tier, level and proficiency is an estimate |
| Fixed operator profiles (ops 1-9) | ✅ VERIFIED | 90% | Cross-game REPT analysis + XTC constants (note: both XTC files are the SAME game — see key_discoveries.md #14) |
| Starting operator pace (61% to 122% in week 1) | ✅ VERIFIED | 95% | week1.txt (Discovery #23). Starting levels are estimates |
| Hired workers (numbers 10 to 28) | ⚠️ PARTIAL | 90% | The same person in every company, hired by number for $300 (Discovery #28). First-week pace known for 13, 18 and 26 only; the others follow SIMPRO's worker table (Discovery #32) |
| XTC Float2 component meaning | 🟡 PARTIAL | 60% | Fixed-at-hire efficiency-band coefficient (Jul 2026, see #14); exact formula open |
| Training progression (one level for each week of training) | ⚠️ PARTIAL | 65% | Inferred from matrix |

### Cost System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Hiring cost ($300 per worker) | ✅ VERIFIED | 99% | Four reports and the 2004 price list (Discovery #27). The $2,700 once listed here was the week 1 total for nine workers |
| Ordering ($1,200 per raw material order, $400 per part order) | ✅ VERIFIED | 99% | Four reports (Discovery #27) |
| Setup ($20/hour; X 2, Y 3, Z 4 hours) | ✅ VERIFIED | 99% | Exact per product in week 2 for three companies (Discovery #27) |
| Layoff cost ($200/week) | ✅ VERIFIED | 100% | Three week 2 reports (Discoveries #27, #28) |
| Termination cost ($400) | ✅ VERIFIED | 95% | `ProSim_intro.ppt` (Discovery #28). No surviving report charges it |
| Fixed expense ($1,500/week) | ✅ VERIFIED | 100% | week1.txt |
| Machine repair cost ($400) | ✅ VERIFIED | 100% | week1.txt |
| Labor rate ($10/hr) | ✅ VERIFIED | 100% | PPT materials |
| Labor basis (scheduled hrs × $10 + overtime >40h at 1.5×) | ✅ VERIFIED | 99% | REPT14 replay: exact 4000 (2300/1700/0), Discovery #19 |
| Raw material cost (units × ~$1.1416 weighted-avg unit price) | ✅ VERIFIED | 90% | REPT14 replay ≈ 11700 (Discovery #19); per-type RM prices unresolved |
| Equipment usage ($20 per SCHEDULED hour; assembly machine 5 is $40) | ✅ VERIFIED | 99% | Exact per product in all four archived weeks (Discovery #22) |
| Training cost ($200 per operator per week; operator keeps working) | ✅ VERIFIED | 95% | Two decision/report pairs (Discovery #21) |
| Carrying costs (value-scaled per type: parts 0.05/0.09/0.13, products 0.10/0.23/0.42) | ✅ VERIFIED | 95% | REPT14 replay exact per-type (Discovery #19) |
| Raw material storage ($0.03 per unit) | ✅ VERIFIED | 99% | Three week 2 reports (Discovery #27) |
| Bought parts (X' $2.55, Y' $4.43, Z' $6.45) | ✅ VERIFIED | 95% | week1.txt and REPT13 (Discovery #27). That they are charged when used is inferred |
| Late products (X $0.65, Y $1.50, Z $2.80) | ⚠️ PARTIAL | 85% | 2004 price list and slides (Discovery #27). No shipping-week report survives |

### Logistics System

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Regular RM lead time (3 weeks) | ✅ VERIFIED | 100% | Course materials |
| Expedited RM lead time (1 week) | ✅ VERIFIED | 100% | Course materials |
| Purchased parts lead time (1 week) | ✅ VERIFIED | 100% | Course materials |

### Stochastic Elements

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Machine repair probability | ❓ UNKNOWN | 40% | ~10-15% estimated |
| Maintenance budget effect | ❓ UNKNOWN | 20% | No data |
| Demand base values (8467/6973/5475) | ✅ VERIFIED | 100% | ProSim_intro.ppt, week1.txt |
| Demand variance by week | ⚠️ PARTIAL | 70% | PPT materials |
| Spread of the real order (300) | ❓ UNKNOWN | - | Assumption: no surviving report covers a shipping week (Discovery #30) |

### Game Mechanics

| Element | Status | Confidence | Source |
|---------|--------|------------|--------|
| Game efficiency (standard cost ÷ actual cost; X $3.22, Y $7.56, Z $13.93 for each good product) | ✅ VERIFIED | 99% | All four reports (Discovery #25) |
| On-time delivery since week 1 | ❓ UNKNOWN | - | Every surviving report prints "NA". The rule in use is ours: units shipped on time ÷ units ordered |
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
# From any REPT file:
# production + rejects = productive_hours × rate × the worker's pace
```

**Source Files**:
- `archive/data/REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT` (production columns)
- `archive/spreadsheets/ProsimTable.xls` (Results tab)
- `prosim/config/defaults.py` (`PARTS_PRODUCTION_RATES`, `ASSEMBLY_PRODUCTION_RATES`)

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

**Outside the data**: nothing we have shows a budget below $750. The curve has no limit as the budget nears zero, so the engine never rejects more than 50%. That limit is a guard, not evidence.

**Verification Method**:
```python
# Parse REPT file and calculate: Rejects / Gross_Production
# where Gross_Production = reported "Production" (NET) + Rejects
# Compare against formula prediction for given quality budget from DECS file
```

**Source Files**:
- `ProsimTable CVS Export/Graph-Table 1.csv` (not in the repo, see `docs/history.md`)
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
    2: [21, 64, 82, 93, 100, 104, 108, 110, 112, 114, 114],
    3: [21, 64, 83, 94, 101, 106, 109, 112, 114, 116, 116],
    4: [21, 65, 84, 95, 102, 107, 110, 113, 115, 117, 117],
    5: [22, 66, 85, 96, 103, 108, 111, 114, 116, 118, 118],
    6: [22, 66, 85, 96, 104, 108, 112, 115, 117, 118, 118],
    7: [22, 66, 86, 97, 104, 109, 112, 115, 117, 119, 119],
    8: [22, 67, 86, 97, 104, 109, 113, 116, 118, 120, 120],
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
- `archive/data/prosim.xtc`, `archive/data/prosim1.xtc`
- `archive/spreadsheets/ProsimTable.xls` (Operators tab, rows 6-16, cols K-U)
- `prosim/config/defaults.py:TRAINING_MATRIX`

**Cross-Reference**: `docs/verification_guide.md` Section 2, `docs/xtc_verification_guide.md`

---

### 4. Worker Pace and Hours Worked

**Status**: ✅ VERIFIED for hours (Discovery #29), ⚠️ PARTIAL for what pace is made of

**Model**:
```
Gross output = Productive hours × Rate × Pace
Pace         = Training matrix [tier][level] × Proficiency
```

"Productive hours" are clock hours: scheduled hours less setup, breakdowns and time lost to missing material. They say nothing about the worker. An earlier version of this section read productive ÷ scheduled hours as a "time efficiency" that improves with training. Discovery #29 replaces it.

**How to check**: pace is (production + rejects) ÷ (productive hours × rate). It comes out the same for a given worker in all three week 2 reports, within 0.4 points (Discovery #28).

**Source Files**:
- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
- `prosim/models/operators.py`, `prosim/engine/production.py`

**Cross-Reference**: `docs/algorithms.md` Section 3

---

### 5. The 28 Workers

**Status**: ✅ VERIFIED that a number is the same person in every company (Discovery #28); ⚠️ PARTIAL for their abilities

- Workers 1 to 9 start part-trained. Their first-week pace is known from `week1.txt` (Discovery #23).
- Workers 10 to 28 are hired by scheduling their number. Only 13, 18 and 26 have a known first week.
- Tier, starting level and proficiency can't be separated from the reports, so every profile in `prosim/config/defaults.py:WORKERS` is marked as an estimate.
- SIMPRO's worker table predicts all twelve known first paces within 2.2 points (Discovery #32). The engine uses it for workers 10 to 28.

**Cross-Reference**: `docs/algorithms.md` Section 3

---

### 6. Cost Constants

**Status**: ✅ VERIFIED against the 2004 price list and the four reports (Discovery #27)

| Charge | Price |
|---|---|
| Hiring | $300 per worker |
| Training | $200 per worker per week |
| Left off the plan | $200 for the first week |
| Leaving after two weeks off in a row | $400 (price list and slides; no report charges it) |
| Raw material order | $1,200, regular or rush |
| Part order | $400 per kind of part |
| Bought parts | X' $2.55, Y' $4.43, Z' $6.45 |
| Setup | $20 per hour: X 2 hours, Y 3, Z 4 |
| Machines | $20 per scheduled hour, fifth assembly machine $40 |
| Labor | $10 per scheduled hour, time and a half above 40 |
| Raw material storage | $0.03 per unit |
| Late products | X $0.65, Y $1.50, Z $2.80 (no report charges it) |
| Fixed expense | $1,500 per week |
| Machine repair | $400 per breakdown |

The raw material price is still open: ~$1.1416 is an average, not the original's volume pricing.

**Source Files**:
- `archive/spreadsheets/ProsimTable.xls` (`Cost`), `archive/docs/ProSim_intro.ppt`
- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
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
- `archive/data/prosim.xtc` (Week 9)
- `archive/data/prosim1.xtc` (Week 13)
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
- `prosim/config/schema.py:MachineRepairConfig`
- `prosim/engine/simulation.py:draw_breakdowns()`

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
- Spread of the real order around the base demand (`order_std_dev`, assumed 300)
- Exact random distribution (assumed Gaussian)
- Whether demand correlates across products
- Seasonal/trend components (if any)

**Source Files**:
- `archive/docs/ProSim_intro.ppt`
- `prosim/engine/demand.py`

---

## Verification Procedures

### How to Verify Worker Pace

```python
from prosim.config.defaults import ASSEMBLY_PRODUCTION_RATES, PARTS_PRODUCTION_RATES
from prosim.io.rept_parser import parse_rept

rates = PARTS_PRODUCTION_RATES | ASSEMBLY_PRODUCTION_RATES
report = parse_rept("archive/data/REPT14.DAT")

for row in report.production.all_machines:
    if row.productive_hours:
        pace = row.gross_production / (row.productive_hours * rates[row.part_type])
        print(row.operator_id, f"{pace:.1%}")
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

`tests/test_week2_replays.py` starts from the end of `week1.txt`, plays each company's week 2 and checks every cost line against `REPT12`, `REPT13` and `REPT14`.

```bash
uv run pytest --no-cov tests/test_week2_replays.py
```

---

## For Claude Code Agents

### When Modifying Verified Mechanics

1. **Check this document first** for verification status
2. **Do not change** ✅ VERIFIED parameters without explicit user request
3. **Record what you found** in `docs/key_discoveries.md`, and update the status here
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
| XTC analysis | `archive/data/prosim.xtc`, `archive/data/prosim1.xtc` |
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
4. ~~**Availability / Downtime**: What produces productive hours below scheduled?~~ **RESOLVED (Discovery #29)**: setup, breakdowns and missing material.

### Medium Priority (Edge Cases)

5. **Hired Operator Stats**: Each number from 10 to 28 is a fixed person (Discovery #28). What are the abilities of the 16 with no known first week? Discovery #32 has a likely answer.
6. **Training Progression**: Exact formula for advancing training levels (weeks required per level?)
7. ~~**Equipment Usage per-department split**~~ **RESOLVED (Discovery #22)**: $20 per scheduled hour, $40 on assembly machine 5.
8. **Raw-material per-type prices**: Only the weighted-average unit price (~$1.1416) is derived; the individual X'/Y'/Z' RM prices remain unresolved.

### Low Priority (Minor Impact)

7. ~~**Carrying Cost Rates**~~ **RESOLVED (Discoveries #19, #27)**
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
> engine's own (July 2026) pathways, error was 8.90%. Since December 2026 the engine plays
> companies 12, 13 and 14 from the end of `week1.txt` and matches every cost line within $1
> (raw materials within 0.5%). **Phase 2 below is
> therefore ACHIEVED for company 14, week 2.** What remains open is Phase 3 (sequential
> multi-week validation) and Phase 4 (original software) — no run
> longer than two weeks in a row, and no original executable, has surfaced. See `analysis/replay/r5_*`
> and `tests/test_replay_rept14.py` for the artifacts and regression test.
>
> The regression test feeds two things in from the record: each worker's pace with their hours worked, and
> the stock at the end of week 1. The engine works out everything else. The test doesn't cover setup
> (REPT14 has $80 for X and $120 for Y) or repairs ($0 that week), and it compares equipment and raw
> materials as totals only.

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
- Part of the starting state can be read back from that report, and the guided week 1 on the website uses it (`prosim/models/opening.py`): Monday's stock, the orders placed before week 1, the workers and the plan, which equals `DECS14_Aroot.DAT`. Two things stay unknown and are assumed: what kind of order the 1,100 units of raw material that came in during week 1 were, and which estimate of the first truck was shown before week 1 (the report's own is used)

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
    engine's own pathways 8.90% in Jul 2026; every cost line within $1 since Dec 2026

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
| Dec 2026 | Corrected bill of materials, equipment and training cost rows per Discoveries #20-#22 | Claude Code |
| Dec 2026 | Feature 001 applied Discoveries #20-#23 and #25-#29 to the engine. Rows, records and procedures they overturn corrected here | Claude Code |
| Dec 2026 | Workers 10 to 28 set from SIMPRO's worker table (Discovery #32) | Claude Code |

---

*This document consolidates verification data from: `docs/verification_guide.md`, `docs/xtc_verification_guide.md`, `docs/calibration_report.md`, and `docs/history.md`.*
