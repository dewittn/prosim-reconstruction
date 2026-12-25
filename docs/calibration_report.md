# PROSIM Reconstruction - Calibration Report

## Overview

This document summarizes the calibration findings from Phase 3 of the PROSIM reconstruction project. The calibration was performed by analyzing original simulation output files (REPT12.DAT, REPT13.DAT, REPT14.DAT) and comparing them against the documented case study values.

## Summary of Accuracy

| Category | Target | Achieved | Notes |
|----------|--------|----------|-------|
| Production Rates | Verified | 100% | Rates match documentation |
| Reject Rates | Variable | Documented | 15.14% of gross at $750, varies with quality budget down to a ~1.5% floor (corrected Jul 2026 per Discovery #19; the old 11.85%-17.8% range mixed net- and gross-basis figures) |
| Cost Parameters | Verified | 100% | All verified costs match |
| Worker Pace | Variable | Documented | 61% - 122% in week 1 (Discovery #23) |
| Lead Times | Verified | 100% | Match documentation |

## Detailed Findings

### 1. Production Rates (Verified)

Production rates match the case study documentation exactly:

**Parts Department:**
- X': 60 parts per productive hour
- Y': 50 parts per productive hour
- Z': 40 parts per productive hour

**Assembly Department:**
- X: 40 products per productive hour
- Y: 30 products per productive hour
- Z: 20 products per productive hour

**Production Formula (Verified, corrected Dec 2026 per Discovery #29):**
```
Productive Hours = Scheduled Hours - Setup - Breakdown - Time lost to missing material
Gross Production = Productive Hours * Production Rate * Worker's Pace
Rejects = Gross Production * Reject Rate
Net Production = Gross Production - Rejects
```

### 2. Reject Rate Calibration

Rejects are a share of everything made (gross). The REPT "Production" column holds good units only, so gross is that column plus rejects (Discovery #19).

| Company (all week 2) | Reject Rate (share of gross) | Quality Budget |
|----------------------|------------------------------|----------------|
| 12 | 10.6% | $1,000 |
| 13 | 13.0% | $850 |
| 14 | 15.14% | $750 |

`prosim/config/defaults.py:calculate_reject_rate()` holds the logarithmic curve, set at 15.14% for $750. The earlier linear model in the calibration module has been removed.

### 3. Worker Pace

Pace is gross output / (productive hours × standard rate). An earlier version of this section compared productive with scheduled hours instead. Those hours are lost to setup, breakdowns and missing material, not to the worker (Discovery #29).

- **Week 1**: the nine starting workers work at 61% to 122% of standard pace (Discovery #23).
- **Week 2**: each worker has the same pace in all three companies, within 0.4 points (Discovery #28).
- **New hires**: 72%, 68% and 25% in their first week, for workers 26, 18 and 13.

### 4. Cost Parameters (Verified)

Checked against the 2004 price list and the four surviving reports (Discovery #27):

| Parameter | Value | Status |
|-----------|-------|--------|
| Labor (hourly) | $10.00, on SCHEDULED hours + 1.5x overtime >40h | Verified (corrected Jul 2026 per Discovery #19; was productive-hours basis) |
| Equipment (hourly) | $20.00 per scheduled hour, $40.00 on the fifth assembly machine | Verified (Discovery #22) |
| Machine Repair | $400.00/incident | Verified |
| Hiring Cost | $300.00/new hire | Verified (Discovery #27; $2,700 was the total for nine) |
| Layoff Cost | $200.00/week | Verified |
| Termination Cost | $400.00 | Price list and slides only |
| Raw Material Order | $1,200.00, regular or rush | Verified (Discovery #27) |
| Part Order | $400.00 per kind of part | Verified (Discovery #27) |
| Bought Parts | X' $2.55, Y' $4.43, Z' $6.45 | Verified (Discovery #27) |
| Setup | $20.00/hour: X 2, Y 3, Z 4 hours | Verified (Discovery #27) |
| Raw Material Storage | $0.03/unit | Verified (Discovery #27) |
| Late Products | X $0.65, Y $1.50, Z $2.80 | Price list and slides only |
| Fixed Expense | $1,500.00/week | Verified |
| Training Cost | $200.00/week, while working | Verified (Discovery #21) |

#### How the reports confirm the rates

From `REPT14.DAT` (company 14, week 2):

| Cost | Worked out | Report |
|------|------------|--------|
| Labor | 380 scheduled hours at $10, plus $5 for each of the 40 hours above 40 | $4,000 |
| Raw material used | 7,625 X' made (rejects too) × 1 + 1,312 Y' × 2 = 10,249 units | 10,247 |
| Raw material price | $11,700 ÷ 10,249 units, so an average of $1.1416 | |
| Storing parts | X' 3,348 × $0.05 + Y' 223 × $0.09 + Z' 1,917 × $0.13 = $436.68 | $437 |
| Storing products | X 3,999 × $0.10, Y 2,630 × $0.23, Z 1,317 × $0.42 | $400, $605, $553 |

The report rounds a total after adding it up. Adding the three rounded parts figures ($167, $20 and $249) gives $436, not $437.

In `week1.txt`, nine workers at 40 hours and $10 make the $3,600 of labor. Raw material averages $1.12 a unit there ($12,451 for 11,099 units), so the price isn't the same in both weeks.

### 5. Lead Times (Verified)

| Order Type | Lead Time | Status |
|------------|-----------|--------|
| Regular Raw Materials | 3 weeks | Verified |
| Expedited Raw Materials | 1 week | Verified |
| Purchased Parts | 1 week | Verified |

### 6. Stochastic Elements

**Machine Repair:**
- Probability: 10% per machine per week (estimate)
- Cost: $400 per repair (verified)
- Model: Random event based on probability

**Demand:**
- Each truck's real order is the base demand plus a random amount (σ = 300, an assumption)
- Each week's report estimates the real order, with σ of 300, 200 and 100 as the truck approaches (Discovery #30)
- The truck takes the real order, plus anything carried over

## Test Coverage

`tests/test_week2_replays.py` plays companies 12, 13 and 14 from the end of `week1.txt` and checks every cost line, the parts used and the score against the three week 2 reports. `tests/validation/` and `tests/test_calibration.py` cover the rest. Run them all with `uv run scripts/check.py`.

## Known Discrepancies

1. ~~**Reject Rate Variation:** The 17.8% reject rate from the case study appears to be a maximum or reference value. Actual rates vary based on quality budget.~~ **RESOLVED (Discovery #19, Jul 2026):** 17.8% was `rejects / net_output`; the true quality-budget-driven rate is 15.14% of GROSS output at $750, and the logarithmic curve anchored on that point reproduces all 9 REPT14 operators exactly.

2. ~~**Untrained Efficiency Lower Bound:** Observed efficiency (58%) can fall below documented 60% minimum.~~ **RESOLVED (Discovery #29):** 58% was hours worked over hours scheduled, not a worker's pace.

3. **REPT File Independence:** REPT12, REPT13 and REPT14 are companies 12, 13 and 14 in the same week, week 2 (Discovery #26). All three share exact beginning inventories, the end of `week1.txt`. Cumulative costs don't increase across the files because they are three companies, not sequential weeks of one game.

4. **Where the spreadsheet fits best:** the 2004 spreadsheet was tuned around week 20 of a 24-week game. Its first four weeks were played before the student knew how the game worked, so odd figures there may come from the decisions and not from the rules.

## Reject Rate

The quality budget sets the reject rate each week through `prosim/config/defaults.py:calculate_reject_rate()`. There is no separate setting for it.

## Reproducibility

All stochastic elements support random seed configuration for reproducible simulations:

```python
from prosim.engine.simulation import Simulation

simulation = Simulation(config=config, random_seed=42)
```

## Conclusion

The PROSIM reconstruction achieves high accuracy against the original simulation:

- All verified parameters match documentation exactly
- Variable parameters (reject rate, efficiency) have documented ranges
- Stochastic elements are properly modeled with reproducibility support
- Comprehensive test coverage validates the implementation

The 97% accuracy target from the case study is achievable when using calibrated parameters appropriate for the specific simulation scenario. **Note (Jul 2026, Discovery #17):** the remembered "97%" figure is best explained as the cumulative in-game efficiency score (0.949 at the last saved snapshot, trending toward ~0.97 in the final weeks), not a literal forecast-accuracy metric — 2004 spreadsheet forecasts scored 89% per-operator / 93% on net output, while the underlying production mechanics reproduce game output exactly (100%) when given correct inputs (Discovery #19).
