# PROSIM Reconstruction - Key Discoveries

> **Purpose**: This document chronicles the major discoveries made during the forensic reconstruction of PROSIM. Each discovery is documented with evidence, implications, and references.
>
> **For Claude Code Agents**: Review this document to understand critical context about the original data. Many discoveries reveal that our source data is more complex than it first appears.

---

## Adding New Discoveries

**IMPORTANT**: When you discover something significant about the original PROSIM simulation, **add it to this document**. A discovery is worth documenting if it:

1. **Reveals unexpected data characteristics** (e.g., files from different sources than assumed)
2. **Corrects a previous assumption** (e.g., formula is logarithmic not linear)
3. **Unlocks new understanding** (e.g., hidden data in binary files)
4. **Has strategic implications** (e.g., operator profiles are fixed)
5. **Recovers lost information** (e.g., reconstructing missing files)

### Template for New Discoveries

```markdown
## [N]. [Discovery Title]

**Date Discovered**: [Month Year]

**Category**: [Data Integrity | Core Mechanic | Formula Correction | etc.]

### The Discovery

[1-2 sentence summary of what was discovered]

### Evidence

[Concrete data, file references, calculations that prove the discovery]

### Implications

1. [Why this matters for the reconstruction]
2. [How it affects validation/implementation]
3. [Strategic insights if any]

### References
- [File paths and line numbers]
- [Related documentation]
```

### After Adding a Discovery

1. Update the **Discovery Index** table at the top
2. Increment the discovery number
3. Update the **Document History** at the bottom
4. Consider if `forensic_verification_status.md` needs updating

---

## Discovery Index

| # | Discovery | Date | Impact |
|---|-----------|------|--------|
| 1 | [REPT Files Are From Different Games](#1-rept-files-are-from-different-games) | Dec 2025 | Critical - Affects validation |
| 2 | [ProsimTable.xls Links to External Nelson.xls](#2-prosimtablexls-links-to-external-nelsonxls) | Dec 2025 | Important - Spreadsheet dependency |
| 3 | [Reject Rate is Logarithmic](#3-reject-rate-is-logarithmic-not-linear) | Dec 2025 | Important - Formula correction |
| 4 | [Two-Component Efficiency Model](#4-two-component-efficiency-model) | Dec 2025 | Critical - Core mechanic |
| 5 | [Operator 3 is Always Expert](#5-operator-3-is-always-expert) | Dec 2025 | Important - Fixed profiles |
| 6 | [XTC Files Contain Hidden Operator Stats](#6-xtc-files-contain-hidden-operator-stats) | Dec 2025 | Critical - New data source |
| 7 | [Training Matrix Verified to 0.2% Error](#7-training-matrix-verified-to-02-error) | Dec 2025 | High confidence |
| 8 | [week1.txt is Rosetta Stone for REPT Format](#8-week1txt-is-rosetta-stone-for-rept-format) | Dec 2025 | Important - Format understanding |
| 9 | [Game Efficiency vs Operator Efficiency](#9-game-efficiency-vs-operator-efficiency) | Dec 2025 | Important - Terminology |
| 10 | [Nelson.xls Structure Reconstructed](#10-nelsonxls-structure-reconstructed) | Dec 2025 | Data recovery |
| 11 | [ProsimTable.xls Evolution Traced](#11-prosimtablexls-evolution-traced) | Dec 2025 | Archive insight |
| 12 | [PROSIM VII Doctoral Thesis Found (1992)](#12-prosim-vii-doctoral-thesis-found-1992) | Dec 2025 | Historical context |
| 13 | [Two Separate PROSIM Product Lines Identified](#13-two-separate-prosim-product-lines-identified) | Dec 2025 | **CRITICAL** - Changes project understanding |
| 14 | [XTC Format Fully Re-Analyzed](#14-xtc-format-fully-re-analyzed--same-game-tagged-grammar-float2-bounded) | Jul 2026 | Critical - Corrects #6; same-game saves; Float2 bounded |
| 15 | [XTC Packed Region Structure Decoded](#15-xtc-packed-region-structure-decoded) | Jul 2026 | Critical - The unread 95% of the saves has a mapped structure |
| 16 | [Departments, Deterministic Production, Event Flags](#16-departments-deterministic-production-event-flags) | Jul 2026 | Critical - Corrects f3/f4 model; 11 operators; deterministic weekly output |
| 17 | [Spreadsheet Prediction Accuracy Quantified](#17-spreadsheet-prediction-accuracy-quantified) | Jul 2026 | Important - 2004 model fidelity exact; DECS14↔REPT14 matched pair found |
| 18 | [Packed Payload Interiors Resist Decoding — Binary Frontier Closed](#18-packed-payload-interiors-resist-decoding--binary-frontier-closed) | Jul 2026 | Closure - Exhaustive transform hunt; clean negatives documented |
| 19 | [First End-to-End Replay: Core Exact, Engine Gaps Identified](#19-first-end-to-end-replay-core-exact-engine-gaps-identified) | Jul 2026 | **CRITICAL** - Production identity exact 9/9; concrete engine-fix list; shared scenario state found |
| 20 | [Bill of Materials Is Nested, Not 1:1](#20-bill-of-materials-is-nested-not-11) | Dec 2026 | **CRITICAL** - Y also uses X'; Z uses X', Y' and Z'. Applied |
| 21 | [Training Costs $200 and Operators Keep Working](#21-training-costs-200-and-operators-keep-working) | Dec 2026 | **CRITICAL** - $200 a worker each week, and the worker still works. Applied |
| 22 | [Equipment Is $20/Hour, Except Assembly Machine 5 at $40](#22-equipment-is-20hour-except-assembly-machine-5-at-40) | Dec 2026 | Important - Resolves the open per-department split |
| 23 | [Starting Operators Are Already Part-Trained](#23-starting-operators-are-already-part-trained) | Dec 2026 | Important - Workers 1 to 9 start with some training. Applied |
| 24 | [Students Had to Work Out Operator Efficiency Themselves](#24-students-had-to-work-out-operator-efficiency-themselves) | Dec 2026 | Important - Affects what the new interface should show |
| 25 | [How the Company Efficiency Score Is Calculated](#25-how-the-company-efficiency-score-is-calculated) | Dec 2026 | **CRITICAL** - Standard cost of the good products over what the company spent. Applied |
| 26 | [REPT12, REPT13 and REPT14 Are Three Companies in Week 2](#26-rept12-rept13-and-rept14-are-three-companies-in-week-2) | Dec 2026 | **CRITICAL** - Corrects #1 and #19. Applied |
| 27 | [The 2004 Price List Survives, and the Engine Disagrees With It](#27-the-2004-price-list-survives-and-the-engine-disagrees-with-it) | Dec 2026 | **CRITICAL** - 33 of 33 checked lines match. Applied |
| 28 | [Workers Were the Same People in Every Plant, and Hiring Meant Writing a New Number](#28-workers-were-the-same-people-in-every-plant-and-hiring-meant-writing-a-new-number) | Dec 2026 | **CRITICAL** - 28 numbered workers. Applied |
| 29 | [Running Short of Material Cut Everyone's Hours by the Same Share](#29-running-short-of-material-cut-everyones-hours-by-the-same-share) | Dec 2026 | **CRITICAL** - Explains every machine's hours in all four reports. Applied |
| 30 | [The Demand Estimate Moved Every Week](#30-the-demand-estimate-moved-every-week) | Dec 2026 | Important - Applied. The spread of the real order is an assumption |
| 31 | [Week 1 Printed a Standard Cost That the Next Week Did Not Carry On](#31-week-1-printed-a-standard-cost-that-the-next-week-did-not-carry-on) | Dec 2026 | Minor - The printed week 1 now equals the original line for line. Scores unchanged |

---

## 1. REPT Files Are From Different Games

**Date Discovered**: December 2025

**Category**: Data Integrity

> **CORRECTION (Dec 2026)**: The week and company numbers in this entry are swapped. The three
> files are companies 12, 13 and 14 in week 2. See Discovery #26.
>
> **UPDATE (Jul 2026)**: Two of this discovery's conclusions have since been revised.
> **Discovery #17** found that DECS14.DAT is confirmed to be the actual decisions
> submission that produced REPT14.DAT — so a matched pair DOES exist for week 14,
> partially easing point 1 below. **Discovery #19** went further: it back-derived
> the full week-13 company state directly from REPT14 itself (REPT14's "cumulative"
> columns are 2-week accounting-period totals, `cum14 = wk13 + wk14`, making the
> prior state exactly solvable) and used it to run the project's first true
> end-to-end replay — the core production identity reproduced all 9 operators'
> output exactly. Discovery #19 also revised the "different games" framing itself:
> REPT12/13/14 share exact beginning inventories and are better understood as
> divergent **branches of one instructor-distributed saved state**, not fully
> unrelated runs. The original evidence below (decreasing cumulative costs, distinct
> operator assignments) still correctly shows these are not sequential weeks of a
> single game — that part stands — but "end-to-end validation is impossible" (point 1)
> and "cannot do end-to-end validation" no longer hold. See Discoveries #17 and #19
> for the full account; this entry is left otherwise unchanged for the historical
> record.

### The Discovery

REPT12.DAT, REPT13.DAT, and REPT14.DAT are **NOT sequential weeks from the same game**. They are from **different game runs** by different players.

### Evidence

**Cumulative costs DECREASE between files** (impossible if sequential):

| File | Cumulative Total Cost | Player Label |
|------|----------------------|--------------|
| REPT12.DAT | Higher | "Andy" |
| REPT13.DAT | Middle | "Shorty" |
| REPT14.DAT | Lower | "Nelson" |

In a sequential game, cumulative costs can only increase. The decrease proves these are independent games.

**Additional evidence**:
- Different operator assignments visible in production sections
- Different inventory levels that don't flow logically
- The spreadsheet Entry tab shows columns labeled "andy" and "Shorty"

**XLS↔DAT file linkage verified (December 2025)**:
| XLS File | DAT File | First Row Match |
|----------|----------|-----------------|
| `AndyREPT.xls` | `REPT12.DAT` | `12.0, 2.0, 4.0, 4.0, 5.0` = Week 12, Company 2 |
| `ShortyREPT.xls` | `REPT13.DAT` | `13.0, 2.0, 4.0, 4.0, 5.0` = Week 13, Company 2 |
| `REPT.xls` | `REPT14.DAT` | `14.0, 2.0, 4.0, 4.0, 5.0` = Week 14, Company 2 |

**report.doc ownership confirmed**:
- File metadata: Author = "Nelson de Wilt", Created May 20, 2004
- Content matches REPT14.DAT exactly (field-by-field)
- Proves REPT14.DAT belongs to Nelson

**week1.txt ownership UNKNOWN**:
- Week 1 data (weekly costs = cumulative costs, proving no prior weeks)
- No author metadata in text format
- Likely instructor-provided sample or from different game context

### Implications

1. **Cannot do end-to-end validation**: We can't feed DECS14 into our simulation and compare to REPT14 because we don't know the state before DECS14 was processed
2. **Cross-game comparisons ARE valid**: Comparing Operator 3's proficiency across files reveals fixed profiles
3. **Need matched pairs**: True validation requires DECS + REPT from the SAME game run

### References
- `CLAUDE.md` line 30
- `docs/forensic_verification_status.md` "Path to End-to-End Validation" section
- `docs/calibration_report.md` "Known Discrepancies" section

---

## 2. ProsimTable.xls Links to External Nelson.xls

**Date Discovered**: December 2025

**Category**: Data Dependency

### The Discovery

The main reverse-engineering spreadsheet `ProsimTable.xls` contains formulas that reference an external file `Nelson.xls` for operator training history lookups. This file was **lost** but has been **reconstructed**.

### Evidence

**Formula patterns found in Operators tab**:
```excel
=DGET('C:\Operators\[Nelson.xls]Sheet1'!$A$6:$E$34,$C$6,$J21:$J22)
=DSUM('C:\Operators\[Nelson.xls]Sheet1'!$G$34:$H$62,$H$34,$I21:$I22)
```

**DGET/DSUM functions** require a database structure with:
- Headers in row 6
- Data in subsequent rows
- Lookup criteria matching column structure

### Reconstruction

Nelson.xls was reconstructed based on:

1. **Formula analysis** - Identified required columns: `op`, `base`, `days_wo`, `days_with`
2. **Existing values** - Some values were visible in the Operators tab
3. **Reverse-engineering** - Derived the database structure needed for DGET to return observed values

**Reconstructed Structure**:
```
Sheet1:
  Rows 2-30, Cols A-B: Operator base lookup (op, base)
  Rows 34-62, Cols A-E: Training accumulator (op, week, days_wo, days_with, op)
  Rows 34-62, Cols G-H: Trained weeks accumulator (op, trained)
```

### Implications

1. **Spreadsheet won't work without Nelson.xls**: Opening ProsimTable.xls shows #REF! errors without it
2. **Path dependency**: Original expected `C:\Operators\Nelson.xls` (Windows path)
3. **Other players' files existed**: Entry tab references suggest Andy.xls, Shorty.xls also existed

### References
- `CLAUDE.md` "Nelson.xls - External Data Dependency" section
- `docs/algorithms.md` "Appendix A: ProsimTable.xls Spreadsheet Structure"
- `archive/spreadsheets/Nelson.xls` (reconstructed file)

---

## 3. Reject Rate is Logarithmic, Not Linear

**Date Discovered**: December 2025

**Category**: Formula Correction

### The Discovery

The reject rate follows a **logarithmic relationship** with quality budget, not linear. This creates diminishing returns - each additional dollar of quality budget reduces rejects less than the previous.

### Evidence

**Empirical data from Graph-Table 1.csv** (2004 spreadsheet):

| Quality Budget | Observed Reject Rate |
|----------------|---------------------|
| $750 | 15.14% |
| $850 | 13.02% |
| $1,000 | 10.00% |
| $1,200 | 7.94% |
| $2,000 | 4.00% |
| $2,500 | ~1.6% (floor) |

**Linear model would predict**:
- $750 → 15%
- $2,000 → negative (impossible!)

**Logarithmic fit**:
```python
reject_rate = 0.904 - 0.114 * ln(quality_budget)
# Floor at ~1.5%
```

### Implications

1. **Diminishing returns**: First $250 (750→1000) saves ~5% rejects; next $1000 (1000→2000) saves only ~6%
2. **Strategy insight**: Spending above ~$1,500 has minimal benefit
3. **Floor exists**: Can't reduce below ~1.5% regardless of budget

### References
- `prosim/config/defaults.py:calculate_reject_rate()`
- `docs/verification_guide.md` Section 6
- `ProsimTable CVS Export/Graph-Table 1.csv` (not in the repo, see `docs/history.md`)

---

## 4. Two-Component Efficiency Model

**Date Discovered**: December 2025

**Category**: Core Mechanic

### The Discovery

Operator output is determined by **TWO separate hidden stats**, not one combined efficiency value:

```
Output = Scheduled_Hours × Time_Efficiency × Rate × Proficiency
```

| Component | Source | Behavior |
|-----------|--------|----------|
| **Time Efficiency** | Training level | Improves with training (64-103%) |
| **Proficiency** | Quality tier | Fixed at hire, never changes (51-122%) |

### Evidence

**From week1.txt operator data**:

| Operator | Sched Hrs | Prod Hrs | Output | Time Eff | Proficiency |
|----------|-----------|----------|--------|----------|-------------|
| Op 1 | 40 | 37.0 | 1556 | 92.5% | 70.1% |
| Op 3 | 40 | 37.0 | 1535 | 92.5% | **103.7%** |
| Op 5 | 40 | 40.0 | 1105 | 100.0% | 55.2% |

- **Time Efficiency** = Productive Hours ÷ Scheduled Hours
- **Proficiency** = Output ÷ (Productive Hours × Standard Rate)

**XTC file confirmation**: Two floats stored per operator (Float1 correlates with proficiency)

### Implications

1. **Training has limits**: Can't exceed proficiency ceiling through training
2. **Expert operators exist**: Proficiency >100% means exceeding "standard" rate
3. **Strategic hiring**: Low-proficiency operators (50-60%) will always underperform
4. **XTC stores both**: Binary files track both components separately

### References
- `docs/algorithms.md` Section 3 "Operator Efficiency Algorithm"
- `IMPLEMENTATION_PLAN.md` (removed December 2026, still in the git history), "Two-Component Efficiency Model" section
- `archive/data/week1.txt`

---

## 5. Operator 3 is Always Expert

**Date Discovered**: December 2025

**Category**: Fixed Profiles

### The Discovery

Starting operators (1-9) have **fixed profiles** that are consistent across ALL game instances. Operator 3 is ALWAYS an expert with >100% proficiency.

### Evidence

**Operator 3 proficiency across different games**:

| Game/Player | Week | Proficiency | Status |
|-------------|------|-------------|--------|
| Andy | 12 | 111.9% | Expert |
| Shorty | 13 | 108.9% | Expert |
| Nelson | 14 | 106.2% | Expert |
| week1.txt | 1 | 103.7% | Expert |

**Standard deviation**: 3.1% (remarkably consistent)

**Other operators show similar consistency**:
- Op 4, 5, 8, 9: Always low tier (50-60% ceiling)
- Op 7: Always strong (~110% ceiling)

### Implications

1. **Not random**: Starting operators have deterministic, reproducible profiles
2. **Strategy**: Always assign Operator 3 to highest-volume products
3. **Hired operators (10+) differ**: Appear to have randomized profiles
4. **Game balance**: Every player starts with same operator quality distribution

### References
- `prosim/config/defaults.py:STARTING_OPERATOR_PROFILES`
- `docs/forensic_verification_status.md` Section 5
- `IMPLEMENTATION_PLAN.md` (removed December 2026, still in the git history), "Operator Ceiling Concept" section

---

## 6. XTC Files Contain Hidden Operator Stats

**Date Discovered**: December 2025

**Category**: New Data Source

### The Discovery

The `.xtc` files (prosim.xtc, prosim1.xtc) are **PROSIM game state save files** containing hidden operator statistics not visible in REPT files. These files were obtained from Professor Rourke's computer during the **Summer 2005 senior project** (a first reconstruction attempt) but **never decoded until December 2025** - they sat as mystery binary files for over 20 years.

### Evidence

> **UPDATE (Jul 2026)**: See Discovery #14 — a full re-analysis corrected
> several claims below. Byte 9 is the **week number**, not operator count
> (the game never had 13 operators). Byte 44 is NOT a week counter. 0x15 is
> a record *tag*, not a delimiter, and the files are same-game saves whose
> operator log grows in shipping-period blocks, not weekly snapshots.

**File structure decoded** (as corrected by Discovery #14):
```
Header (87 bytes):
  Byte 9:  Week number (9 / 13)
  Byte 40: Max simulation weeks (24)
  Byte 44: Unknown (NOT a week counter)

Body records, tag byte + payload:
  0x15 + [Float1:4][Float2:4][Float3:4][Float4:4]  (operator record)
  0x12 + [~2.80:4][~2.80:4]                        (period separator)
```

**Float1 values correlate with proficiency** (scale factor 1.088):
```
XTC Float1 × 1.088 ≈ Derived Proficiency

1.0312 × 1.088 = 1.122 → Op 3 (Expert)  ✓ EXACT MATCH
0.9667 × 1.088 = 1.052 → Op 1           ✓
0.6397 × 1.088 = 0.696 → Op 6           ✓
```

**File size indicates game progress**:
- prosim.xtc (18,963 bytes) = Week 9 save
- prosim1.xtc (29,088 bytes) = Week 13 save (same game, later point — see #14)
- File grows ~2,000-2,100 bytes per game week (packed log region)

### Implications

1. **New validation source**: Can verify proficiency model against binary data
2. **Growing log**: File grows as game progresses (shipping-period blocks, not weekly snapshots — see #14)
3. **Float2 partially resolved**: See Discovery #14 — a fixed per-operator efficiency/quality coefficient
4. **Instructor data**: These are from Professor Rourke's computer (instructor-side files)
5. **Not used in 2004**: All original reverse-engineering was done without this data - the training matrix and efficiency formulas were derived purely from REPT/DECS observation
6. **Obtained in 2005**: Files grabbed during senior project reconstruction attempt, sat undecoded for 20 years

### References
- `docs/xtc_verification_guide.md` (complete analysis)
- `docs/history.md` (historical context)
- `archive/data/prosim.xtc`, `archive/data/prosim1.xtc`

---

## 7. Training Matrix Verified to 0.2% Error

**Date Discovered**: December 2025

**Category**: High-Confidence Verification

### The Discovery

The 11-level × 10-tier training matrix extracted from ProsimTable.xls was verified against XTC file data with only **0.2% average error**.

### Evidence

**Matrix structure** (efficiency percentages):
```
         Level 0   A     B     C     D     E     F     G     H     I     J
Tier 0:    20%   61%   79%   89%   96%  100%  103%  106%  108%  109%  109%
Tier 5:    22%   66%   85%   95%  102%  107%  110%  113%  115%  117%  118%
Tier 9:    22%   67%   87%   98%  105%  110%  113%  116%  118%  120%  120%
```

**XTC validation**:
| XTC Value | Matrix Match | Error |
|-----------|--------------|-------|
| 64.0% | Tier 2, Level A (64%) | 0.0% |
| 80.7% | Tier 1, Level B (81%) | 0.3% |
| 103.1% | Tier 0, Level F (103%) | 0.1% |

### Implications

1. **Highest confidence data**: This is our most reliable parameter set
2. **Exact values matter**: Small differences affect production calculations
3. **Expert efficiency**: Max 120% (Tier 9, Level J) confirmed

### References
- `prosim/config/defaults.py:TRAINING_MATRIX`
- `docs/verification_guide.md` Section 2
- `prosim/engine/accuracy_benchmark.py:benchmark_training_matrix()`

---

## 8. week1.txt is Rosetta Stone for REPT Format

**Date Discovered**: December 2025

**Category**: Format Understanding

### The Discovery

The file `week1.txt` is a **human-readable version** of a REPT file, containing identical data in a formatted layout. This allowed us to definitively decode the REPT file format.

### Evidence

**REPT file** (machine-readable):
```
14            2             0             4             5
2413.50       1200.00       ...
```

**week1.txt** (human-readable):
```
======================== PROSIM III WEEKLY REPORT ========================

WEEK: 1                                    COMPANY: 1

---------------------------- COST SUMMARY ------------------------------
                           PRODUCT                               WEEKLY
COST ITEM              X         Y         Z        TOTAL        TOTAL
```

**Field-by-field match confirmed** between REPT14.DAT and report.doc (Word version)

### Implications

1. **Format decoded**: Can write authentic REPT output
2. **Authentic display**: CLI uses original 2004 format
3. **Two formats exist**: Machine-readable (.DAT) and human-readable (.txt)

### References
- `prosim/io/printed_report.py`
- `archive/data/week1.txt`
- `IMPLEMENTATION_PLAN.md` (removed December 2026, still in the git history), "Authentic Report Format Verification"

---

## 9. Game Efficiency vs Operator Efficiency

**Date Discovered**: December 2025

**Category**: Terminology Clarification

### The Discovery

PROSIM uses "efficiency" for **two completely different metrics**:

| Metric | Formula | Range | Meaning |
|--------|---------|-------|---------|
| **Operator Efficiency** | Output ÷ Expected | 50-120% | Worker productivity |
| **Game Efficiency** | Standard Cost ÷ Actual Cost | 70-130%+ | Company performance |

### Evidence

**Spreadsheet Week 16 data** showed:
- Operators at 99-132% efficiency (output-based)
- Company scores on the `Eff` tab range from 54.86% to 131.22%

### Implications

1. **Don't confuse metrics**: Operator efficiency ≠ Game efficiency
2. A company score above 100% is achievable

### References
- `docs/algorithms.md` Section 5 "Game Performance Efficiency"
- `IMPLEMENTATION_PLAN.md` (removed December 2026, still in the git history), "Game Efficiency Formula" section

---

## 10. Nelson.xls Structure Reconstructed

**Date Discovered**: December 2025

**Category**: Data Recovery

### The Discovery

The lost external file `Nelson.xls` was **reconstructed** from formula analysis in ProsimTable.xls, allowing the spreadsheet to function again.

### Evidence

**Formulas revealed required structure**:
```excel
=DGET($A$6:$E$34,$C$6,$J21:$J22)  -- needs columns A-E with headers in row 6
=DSUM($G$34:$H$62,$H$34,$I21:$I22) -- needs columns G-H starting row 34
```

**Required data derived from**:
- Existing values visible in Operators tab
- DGET lookup criteria patterns
- Training accumulator logic

### Reconstructed File

**Sheet1 structure**:
```
A2:B30   - Operator base lookup (op, base)
A34:E62  - Training accumulator (op, week, days_wo, days_with, op)
G34:H62  - Trained weeks accumulator (op, trained)
```

**Seed data from spreadsheet**:
- Op 3: 18 days without supervisor, 9 days with
- Op 7: 21 days without, 9 days with
- Op 26: 15 days without, 5 days with
- (etc.)

### Implications

1. **Spreadsheet functional**: ProsimTable.xls now works with reconstructed Nelson.xls
2. **Path update needed**: Must update Excel links from `C:\Operators\Nelson.xls`
3. **Other files may exist**: Andy.xls, Shorty.xls referenced but not found

### References
- `archive/spreadsheets/Nelson.xls` (reconstructed)
- `CLAUDE.md` "Nelson.xls - External Data Dependency"
- `docs/algorithms.md` "Appendix A" sections on external dependencies

---

## 11. ProsimTable.xls Evolution Traced

**Date Discovered**: December 2025

**Category**: Archive Insight

### The Discovery

The main reverse-engineering spreadsheet `ProsimTable.xls` evolved through **four tracked versions** over 2 months (May-July 2004). A recovered floppy disk file (`C5A53900`) was identified as the earliest version.

### Evidence

**All versions share identical creation metadata**:
- Created: Fri May 14 23:55:43 2004
- Author: Shorty
- Last Saved By: Nelson de Wilt

**Version progression** (by save date):

| Version | File | Save Date | Size | Sheets |
|---------|------|-----------|------|--------|
| v1 | `A/week 2/C5A53900` | May 20, 2004 | 98 KB | 5 |
| v2 | `A/week 2/ProsimTable(Nelson).xls` | May 25, 2004 | 105 KB | 9 |
| v3 | `ProsimTable(Week3).xls` | Jun 5, 2004 | 133 KB | 11 |
| v4 | `ProsimTable.xls` | Jul 13, 2004 | 180 KB | 11 |

**Sheet evolution**:
```
v1 (May 20):  Sheet1, Entry, Results, Operators, Data
v2 (May 25):  + Graph, Cost, Forcasting, Sheet2
v3 (Jun 5):   + Week Sumary, Weekly Planing, Eff
v4 (Jul 13):  + DECS14 (final structure)
```

**C5A53900 identification**:
- Filename is Windows recovered file pattern (FAT filesystem)
- `BOOTEX.LOG` in same folder confirms floppy disk check
- Content structure matches later ProsimTable versions exactly
- Excel metadata links it to the lineage

**XTC files obtained later (Summer 2005)**:
- `prosim.xtc` and `prosim1.xtc` were obtained from Professor Rourke during a **Summer 2005 senior project** - an earlier reconstruction attempt with Shorty and one other student
- The May 2004 dates in the files reflect when the *games were played*, not when files were obtained
- Their binary format was **never decoded** until December 2025
- All 2004 spreadsheet analysis was done purely from REPT/DECS output observation, without these files

### Implications

1. **Shorty started the analysis**: Created the spreadsheet, passed to Nelson
2. **54 days of work**: Active reverse-engineering May 20 - July 13, 2004 (7 weeks, 5 days)
3. **Incremental discovery**: New tabs added as more PROSIM mechanics understood
4. **Collaboration evidence**: Spreadsheet passed between students via floppy disk
5. **Archive completeness**: We now have full development history
6. **No "answer key" used**: XTC files with hidden stats weren't obtained until a year later
7. **This is the third attempt**: 2004 (class), 2005 (senior project), 2025 (current reconstruction)

### References
- `Prosim/ARCHIVE_MANIFEST.md` "ProsimTable.xls Evolution" section
- `archive/spreadsheets/ProsimTable.xls` (final)
- `Prosim/A/week 2/C5A53900` (earliest, recoverable with .xls extension)

---

## 12. PROSIM VII Doctoral Thesis Found (1992)

**Date Discovered**: December 2025

**Category**: Academic Lineage / Historical Context

### The Discovery

The **1992 Master's Thesis** that created PROSIM VII was located - a 180-page academic document titled *"PROSIM VII: An Enhanced Production Simulation Model"* by **Louis Cadmon Alexander** at **Ohio University**. This establishes the complete academic lineage and reveals that the operator training/efficiency model was **NOT present in PROSIM VII**.

### Evidence

**Document metadata**:
- **Title**: PROSIM VII: An Enhanced Production Simulation Model
- **Author**: Louis Cadmon Alexander
- **Institution**: Ohio University, College of Engineering and Technology, Department of Industrial and Systems Engineering
- **Date**: August 1992
- **Advisor**: Dr. Ken Cutright
- **Source file**: `ohiou1171474745.rtf` (OCR conversion from PDF)

**PROSIM Version History** (documented in thesis):
| Version | Year | Platform | Author |
|---------|------|----------|--------|
| PROSIM V | 1971 | Mainframe/FORTRAN | Dr. Joe H. Mize, Auburn University |
| PROSIM VI | 1981 | Apple II Plus | Dr. Richard E. Ward, James C. Wright, WVU |
| PROSIM VII | 1992 | IBM PC/True Basic | Louis Cadmon Alexander, Ohio U |

**PROSIM VII Features** (documented in thesis):
- Stochastic process times (uniform, normal, exponential, gamma)
- Machine breakdown with exponential interbreakdown times
- Repair times (deterministic or stochastic)
- Defective incoming material and outgoing products
- Quality control plan (100% inspection vs sampling)
- Up to 25 work stations, 75 stock numbers, 5 work station tours

**Critical Negative Finding**:
The thesis contains **zero mentions** of:
- "efficiency" (as we use it for operators)
- "proficiency"
- "training" (for operators)
- "operator" training/skill development

This proves the **two-component operator efficiency model** we see in PROSIM III (2004) was **added after 1992** in a subsequent version.

### Thesis Chapter Structure

| Chapter | Content |
|---------|---------|
| I | Introduction - Background of project |
| II | Background of Production Control Education |
| III | Literature Review - Including detailed PROSIM V/VI documentation |
| IV | Statement of the Problem |
| V | Solution Methodology - **The enhancement formulas** |
| VI | Discussion of Results - Validation |
| VII | Conclusions and Recommendations |
| Appendix A | Example Problem without enhancements |
| Appendix B | Example Problem with enhancements |

### Key Formulas from Thesis

**Machine Breakdown** (Section 5.2):
- Interbreakdown times: Exponential distribution (based on busy time)
- Repair times: Uniform, normal, exponential, or gamma (administrator choice)

**Quality Control** (Section 5.4):
- 100% inspection OR lot sampling OR no inspection
- Defective percentage for each product (uniform random test)
- Penalty cost for bad products leaving factory

**Cost Structure**:
- Idle time costs (man + machine)
- Labor costs per shift (shift 1, 2, 3, overtime)
- Setup times, process times
- Carrying costs, order costs
- Out-of-stock costs

### Implications

> **UPDATE (Dec 2025)**: See Discovery #13 - PROSIM VII (Mize lineage) is a **completely separate product** from PROSIM III (Greenlaw lineage). The thesis below documents a different simulation system.

1. **NOT our ancestor**: PROSIM VII (Mize/Ohio U) is unrelated to PROSIM III (Greenlaw/commercial)
2. **Historical value**: Documents academic simulation development 1971-1992
3. **Architecture comparison**: Different approach - stock numbers vs operators
4. **Quality system different**: 1992 Mize version used inspection/sampling; Greenlaw version uses quality budget

### Historical Timeline (Mize Academic Lineage Only)

```
1971 - PROSIM V created (Auburn, mainframe) - Dr. Joe H. Mize
1981 - PROSIM VI (WVU, Apple II)
1992 - PROSIM VII thesis (Ohio U, IBM PC)
      ↓
    [This lineage does NOT lead to PROSIM III]
```

### References
- `docs/prosim_vii_thesis_1992.txt` (full extracted text, 180k chars)
- `Prosim/ohiou1171474745.rtf` (original OCR file, 2.8MB)
- `CLAUDE.md` PROSIM Archive documentation

---

## 13. Two Separate PROSIM Product Lines Identified

**Date Discovered**: December 2025

**Category**: **CRITICAL** - Foundational Project Understanding

### The Discovery

There are **TWO completely separate and unrelated PROSIM product lines** with similar names:

| Product Line | Our Target? | Origin | Focus |
|--------------|-------------|--------|-------|
| **Greenlaw PROSIM** | **YES** | Commercial (1969) | Operations Management |
| **Mize PROSIM** | No | Academic (1971) | Production Control |

**PROSIM III for Windows** (our reconstruction target) is part of the **Greenlaw commercial lineage**, NOT the Mize academic lineage documented in the 1992 thesis.

### Evidence

**Course materials from MGMT475 (Summer 2003)**:
- Presentation slide shows "PROSIM III - A Production Management Simulation"
- Same branding and graphics as the commercial textbook

**Amazon product listing**:
- **Title**: "Prosim III for Windows: A Production Management Simulation"
- **Authors**: Chao-Hsien Chu, Michael P. Hottenstein, Paul S. Greenlaw
- **Publisher**: Richard D. Irwin (McGraw-Hill imprint)
- **ISBN-10**: 0256214352
- **ISBN-13**: 978-0256214352
- **Edition**: Third Edition (1996)
- **Length**: 224 pages (textbook + software)

**Paul S. Greenlaw background** (from obituary):
- Pioneer in educational business simulations
- Co-authored PROSIM 1st edition in **1969** with Michael P. Hottenstein
- Also created MARKSIM, FINANSIM simulations
- Published through Prentice-Hall, Harper & Row, Irwin

### The Two Product Lines

#### Greenlaw Commercial Lineage (OUR TARGET)

| Version | Year | Authors | Publisher |
|---------|------|---------|-----------|
| **PROSIM** (1st ed) | **1969** | Greenlaw & Hottenstein | Harper & Row |
| PROSIM (2nd ed) | ~1979 | Greenlaw & Hottenstein | Harper & Row |
| **PROSIM III for Windows** | **1996** | Chu, Hottenstein, Greenlaw | Irwin/McGraw-Hill |

- **Commercial textbook + software bundle**
- Windows-based graphical interface
- Operator-focused simulation with training system
- Used at multiple universities (Wentworth, Ohio U, others)
- 224-page textbook included with software

#### Mize Academic Lineage (NOT our target)

| Version | Year | Author | Institution |
|---------|------|--------|-------------|
| PROSIM V | 1971 | Dr. Joe H. Mize | Auburn University |
| PROSIM VI | 1981 | Ward & Wright | West Virginia University |
| PROSIM VII | 1992 | Louis C. Alexander | Ohio University |

- **Academic research project** (thesis-based)
- Stock number / work station focused
- FORTRAN → Apple II → IBM PC/True BASIC
- Quality via inspection/sampling (not quality budget)
- No operator training/efficiency system

### Implications

1. **The 1992 thesis is NOT our ancestor** - Different product entirely
2. **Textbook may contain all formulas** - The 224-page PROSIM III manual likely documents everything we've been reverse-engineering
3. **Book ordered from Amazon** - ISBN 978-0256214352 ($44, temporarily out of stock)
4. **Author potentially contactable** - Chao-Hsien Chu appears to be at SMU Singapore
5. **Explains naming confusion** - "III" = Third Edition (1996), not related to "VII" = 7th academic version (1992)
6. **Commercial distribution** - Explains why same software used at Wentworth (MA) and Ohio University

### Why the Confusion Occurred

1. Both products named "PROSIM"
2. Both used for production/operations management education
3. Both used at Ohio University at different times
4. Similar publication timeframes (1990s)
5. The 1992 thesis was found in Ohio University repository, same institution where PROSIM III was used

### Historical Timeline (CORRECTED)

```
GREENLAW LINEAGE (Commercial) - OUR TARGET
==========================================
1969 - PROSIM 1st Edition (Greenlaw & Hottenstein, Harper & Row)
1979 - PROSIM 2nd Edition (Harper & Row)
1996 - PROSIM III for Windows (Chu, Hottenstein, Greenlaw, Irwin)
  ↓
2003 - Used at Wentworth Institute (MGMT475 Summer 2003)
2004 - Used at Ohio University (our archive files from this course)
  ↓
2025 - This reconstruction project


MIZE LINEAGE (Academic) - UNRELATED
===================================
1971 - PROSIM V (Mize, Auburn, mainframe)
1981 - PROSIM VI (WVU, Apple II)
1992 - PROSIM VII (Ohio U, IBM PC)
  ↓
[Different product, not our ancestor]
```

### Action Items

1. **Await PROSIM III textbook** - Ordered from Amazon, may contain complete documentation
2. **Contact Michael P. Hottenstein** - Professor Emeritus, Penn State Smeal College of Business (living co-author, best prospect for materials)
3. **Contact Dr. William D. Biggs** - Arcadia University, ABSEL Fellow (Greenlaw's doctoral student)
4. **Search WorldCat for Instructor's Manual** - ISBN 978-0256214369 (194 pages, detailed algorithms)
5. **Penn State Archives inquiry** - Special Collections may hold faculty papers
6. **Continue reverse-engineering** - Textbook delivery uncertain; maintain current approach

### Additional Research Findings (Dec 2025)

**Research report**: `docs/PROSIM - Tracking a lost educational simulation from 1968.md` (also available as PDF)

**Version history refined**:
- Chu joined the project in **1991** (2nd edition), not 1996
- Springer citation confirms: "Greenlaw, P.S., Hottenstein, M.P. and Chu, Chao-Hsien (1991) PROSIM, A Production Management Simulation. 2nd Ed., Harper Collins"

**Academic sources discovered**:
- ABSEL Proceedings archives (https://absel-ojs-ttu.tdl.org/absel/issue/archive)
- Johnson & Hendrick (1975): "OMSIM" paper references PROSIM V
- Biggs (1986): "Computerized Business Management Simulations" bibliography
- Greenlaw's 1962 foundational text: *Business Simulation in Industrial and University Education*

**Software preservation status**: Confirmed not preserved in any major archive (Internet Archive, WinWorld, Vetusware, etc.)

### References
- Amazon: https://www.amazon.com/Prosim-Windows-Production-Management-Simulation/dp/0256214360
- Paul S. Greenlaw obituary (2005): https://www.legacy.com/us/obituaries/centredaily/name/paul-greenlaw-obituary?id=26678227
- Chao-Hsien Chu profile: https://www.smu.edu.sg/faculty/profile/26277/CHU-Chao-Hsien
- Course presentation slide: `Prosim/475ProSim.ppt` (MGMT475 Summer 2003)
- ABSEL proceedings: https://absel-ojs-ttu.tdl.org/absel/issue/archive
- Springer citation: https://link.springer.com/chapter/10.1007/978-0-387-35089-9_17
- Research report: `docs/PROSIM - Tracking a lost educational simulation from 1968.pdf`

---

## 14. XTC Format Fully Re-Analyzed — Same Game, Tagged Grammar, Float2 Bounded

**Date Discovered**: July 2026

**Category**: Formula Correction / Format Understanding

### The Discovery

A systematic multi-agent re-analysis of `prosim.xtc` / `prosim1.xtc` (byte-accounting parse, cross-file diffing, REPT cross-reference) corrected several prior claims and established: **both files are saves of the SAME game** at weeks 9 and 13, the operator log is a **growing tagged record structure** (not weekly snapshots or a fixed table), and **Float2 is a fixed per-operator coefficient** in the 0.55–0.68 band (one outlier ≈1.01), complementary to Float1.

### Evidence

**Corrected file layout** (verified by exhaustive byte-accounting parse; scripts in `analysis/xtc/`):

| Region | prosim.xtc | prosim1.xtc | Content |
|--------|-----------|-------------|---------|
| Preamble | 0–16 | 0–16 | Byte 9 = week number; unknown counters at bytes 1-2, 6 (+5/wk), 8 (+26/wk) |
| Header TLV | 16–78 | 16–78 | ASCII-digit-tagged records ('5','2','3','8'); '8' holds a +Inf placeholder |
| Operator log | 78–912 | 78–1355 | `0x15`+4×float32 operator records; `0x12` period separators |
| Packed region | 912–EOF | 1355–EOF | >95% of file; high-entropy per-week log, unparsed (see below) |

**Key corrections to prior claims**:

| Prior claim | Verdict | Evidence |
|-------------|---------|----------|
| Byte 9 = number of operators | **REFUTED** | REPT12-14 rosters show 8-9 active operators, never 13. Byte 9 = week number; week and claimed headcount coincidentally matched (9/9, 13/13) |
| Byte 44 = week counter | **REFUTED** | Reads 9 (wk9 file) and 8 (wk13 file) |
| Byte 40 = max weeks (24) | **CONFIRMED** | 0x18 in a byte-identical static config block in both files |
| 0x15 = record delimiter | **CORRECTED** | 0x15 is a record *tag* (17-byte records); irregular gaps were 0x15 bytes inside float mantissas plus interleaved 9-byte `0x12` separator records |
| Files = weekly snapshots | **REFUTED** | Operator log has 48 records in runs [45,3] (wk9) vs 73 in runs [44,7,9,13] (wk13) — blocks track ~4-week shipping periods, not weeks |
| Float1 × 1.088 = proficiency | **WEAKENED** | Exact only for Op 3 (1.0312×1.088=1.122); does not reproduce the other documented proficiencies. Float1 is a fixed proficiency-*like* per-operator constant |
| Two files from different games | **REFUTED** | All 11 (f1,f2) identities appear byte-identically in both files, and the lifetime accumulator (Float4) advances for every operator wk9→wk13 — same game, later save |

**New understanding of the four floats** (moderate confidence;
> **Float3/Float4 interpretations below were superseded by Discovery #16** —
> f3 is a global running counter and f4 a group-scoped aggregate):

- **Float1**: fixed per-operator proficiency/speed coefficient (hire constant, does not change with training)
- **Float2**: fixed per-operator second coefficient, range 0.549–0.678 (outlier 1.0145). Not a training-matrix cell; best-fit rationals share no common denominator, so it is a *computed* value stored at hire. Its band coincides with PROSIM's reported "Percent of Efficiency" range (54–65% in REPT data). Interpretation: the quality/yield axis of the two-component operator model. Exact formula still open.
- **Float3**: period-to-date accumulator — resets every ~4 weeks (sawtooth visible when ordered by Float4); bounded ~16–18k in both saves
- **Float4**: lifetime cumulative accumulator — grows monotonically for every operator between the two saves (e.g. expert: 12,578 → 22,775 ≈ 1,752/week)
- One Float1 value (0.818824) is shared by **two different operators** with different Float2 values (0.549020 / 0.583333) — (f1,f2) is the identity, not f1 alone
- Records group into department teams (4 Parts + 5 Assembly slots); `f1=f2≈2.80` records are idle-slot sentinels, present at week 9 and filled by week 13

**The unparsed 95%**: the packed region grows ~2,000–2,100 bytes/game-week in both files, resists standard decodings (not fixed-width bit-packing, RLE, or deflate), but contains a 66-byte block repeated identically 3×/7× and a 414-byte block 4×/6× (counts scale with weeks), each preceded by the same 16-byte prefix and followed by a monotonically increasing counter — consistent with a custom-packed per-week state log. This is now the largest untapped data source in the archive.

### Implications

1. **The instructor game's operator history is recoverable**: full extraction with block structure is in `analysis/xtc/synth_full_table.csv` (125 records)
2. **Float2 hypothesis space narrowed**: it is fixed-at-hire and efficiency-band-valued; Hypotheses A/B from `xtc_verification_guide.md` (tier factor / training level) are effectively dead — it does not change across 4 game weeks
3. **Shipping-period (~4-week month) structure exists in the engine** — matches the "Demand This Month" concept in reports and should inform our simulation's month handling
4. **Validation caution**: any prior analysis that used the naive 0x15-scan extraction (value-filtered float pairs) sampled an incomplete record set
5. **Next unlock is the packed region**: decoding it would likely yield authoritative per-week state for 13 weeks of a real game — the matched DECS+REPT-equivalent data the project has been missing

### References

- `docs/xtc_verification_guide.md` (updated with corrected grammar)
- `analysis/xtc/` (all analysis scripts + `synth_full_table.csv`, `quads_history.csv`)
- `archive/data/prosim.xtc`, `archive/data/prosim1.xtc`

---

## 15. XTC Packed Region Structure Decoded

**Date Discovered**: July 2026

**Category**: Format Understanding / New Data Source

### The Discovery

The high-entropy "packed region" (>95% of each XTC file, flagged as undecoded in Discovery #14) is a **numbered sequence of per-entity state records aligned 1:1 with the operator log**. Each record's payload is an identity-keyed template with a dynamic queue-like suffix and an event-tail marker. The macro structure is now fully mapped; payload internals are partially decoded.

### Evidence

**Record framing (high confidence)**: Records are marked `[n][0x0a]` with n incrementing. Complete gap-free chains: prosim.xtc n=1–49 (first marker at offset 1350), prosim1.xtc n=1–76 (first at 2111). These counts equal the body-log entry counts exactly (48 `0x15` + 1 `0x12` = 49; 73 + 3 = 76), and the alignment is verified: stripping the 2-byte marker, identical payload contents map to the same body (f1,f2) identity with a **100% match rate** (54/54 same-content pairs in file a, 179/179 in file b).

**Identity-keyed templates (high confidence)**: Only ~12 distinct identities exist (consistent with 9 operator/machine slots — 4 Parts + 5 Assembly — plus 3 products). The same identity produces byte-identical payloads across different weeks and different f3/f4 accumulator values — the payload does NOT encode the body floats (searched; never found). Payload sizes cluster per identity (88–414 bytes core).

**Payload anatomy (medium-high confidence)**:
```
[n][0x0a]                          record marker
[varint][varint]                   two LEB128 constants per identity
                                   (e.g. 410/327, 304/212 — meaning unknown)
[0x86 or 0x87]                     tag byte
[u16be][u16be]                     paired values, usually consecutive (+1)
[dense body...]                    identity template (repeats when unchanged)
[transient suffix]                 grows/shrinks between occurrences (queue)
[event tail][0x17]                 decoration tokens 0x0d/0x1a/0x09,
                                   prepended per event; 0x17 = sentinel
```

**Dynamics (from consecutive same-identity diffs)**:
- Most identities: stable core, changes are pure append/remove at the end — e.g. one identity goes 248 → 927 → back to exactly 248 bytes (enqueue/dequeue behavior)
- ~~One identity oscillates between exactly two full templates (307 ↔ 339 bytes) — changeover hypothesis~~ **CORRECTED (see #18)**: the "oscillation" was the two f1-sharing operators alternating in the log under the f1-only labeler; each operator's own template is stable
- Occasional transient spikes (637–2,405 bytes) appear and vanish — discrete events
- The `f1=f2≈2.80` identities carry genuinely variable-length payloads with negative f3 — best hypothesis: **product records (X/Y/Z)** with order/demand queues

**Separator records**: all four body `0x12` separators (across both files) carry the event-tail decoration `0x0d _ 0x1a _ 0x09 _ 0x17` at payload end — a deterministic structural signature.

**Cross-file behavior (important)**: file b is a **full re-serialization**, not an append of file a — only 2/49 record positions have identical payloads (coincidence), and body identities at the same n match only ~8% between files. Record number n is a within-save key only. The body log order is therefore NOT a stable chronological history across saves.

**Preamble**: 438 bytes (a) / 756 bytes (b) before record 1 remain undecoded — dense varint-like data, not a sparse bitfield; b's does not contain a's.

### Implications

1. **The packed region is no longer a black box** — record boundaries, entity attribution, and change events are all extractable (`analysis/xtc/map_alignment.csv`)
2. **Per-entity event history is recoverable in principle**: change points in an identity's template sequence mark discrete game events (training/reassignment/repair candidates); the transient suffixes are queues whose contents are the next decode target
3. **The 9-slot + 3-product structure** visible here reframes the "operator records" as likely machine/slot records with assigned-operator constants — relevant to how the reconstruction models assignments
4. **The re-serialization finding constrains save semantics**: PROSIM rebuilt the whole state table each save (with dynamic ordering), so cross-save byte comparisons are only meaningful per-identity, never positional
5. Remaining unknowns: queue/suffix contents, the preamble, the two per-identity head varints, the event-tail token semantics, and the cross-save ordering rule

### References

- `docs/xtc_verification_guide.md` (packed-region section updated)
- `analysis/xtc/` — `lead_tiling.py`, `map_*.py` + `map_alignment.csv`, `pay_*.py`
- Discovery #14 (grammar and float model this builds on)

---

## 16. Departments, Deterministic Production, Event Flags

**Date Discovered**: July 2026 (round 2 of the packed-region analysis)

**Category**: Core Mechanic / Formula Correction

### The Discovery

Round two of the XTC analysis decoded the department encoding, corrected the Float3/Float4 model from Discovery #14, established that there are **11 operator identities** (not 10), and — most significantly — showed that **weekly production is deterministic given the crew configuration**: the same crew produces byte-identical production deltas in different weeks and even across the two save files.

### Evidence

**Department tag byte (high confidence)**: each packed payload carries a tag byte after its two head varints: `0x87` for exactly 4 identities, `0x86` for exactly 5 — matching `parts_machines=4` / `assembly_machines=5` in the engine config. Two further identities use variant tags `0x82`/`0x84` with much smaller payloads and out-of-band field values — best interpreted as **hired operators** with a different record scheme (unconfirmed).

**11 identities, not 10**: two different operators share the exact same Float1 (0.818824) but differ in Float2 (0.583333 vs 0.549020) and in every packed-record constant. Any analysis keying identity on f1 alone conflates them. Corrected table: `analysis/xtc/c2_constants_corrected.csv`.

**Float3/Float4 corrected** (supersedes #14's verdicts c and d):
- **Float3 is a GLOBAL running counter**, not per-operator: it increases monotonically across *consecutive log records regardless of identity* (~300–600 per record), with sawtooth resets. Same-identity records within one group show f3 values from the shared global sequence.
- **Float4 is a group-scoped aggregate**: nearly constant (±few %) across each run of consecutive records, then jumps to a new plateau. Plateaus are NOT monotonic (e.g. 9,200 → 2,500) — **not** a lifetime accumulator. Groups ≈ calendar buckets (likely week × department crew).

**Deterministic production signatures (high confidence, the headline)**: segmenting the log by f4 plateaus yields crew groups whose *identity sequence and exact f3 delta sequence repeat*:
- prosim1.xtc groups n=1–7 and n=23–29: same crew `ID02,ID09,ID03b,ID06,ID10,ID09,ID02`, same deltas `+416,+479,+487,+295,+539,+484` — different weeks, identical amounts
- Three distinct crew signatures each appear twice in prosim1.xtc; one five-record signature (`+469,+467,+386,+515`) appears in **both files**
- Implication: whatever randomness PROSIM has, per-event operator production amounts are **deterministic functions of the crew configuration**

**Event flags, not counters (high confidence)**: the small payload-tail changes are additions/removals of complete 2-byte tokens (`0x0d/0x1a/0x09` + gap byte), and they are **reversible** — a token appears at one occurrence and disappears at a later one. These behave as independent boolean event flags (repair / training / assignment-state candidates), refining round one's "counter" guess.

**66-byte repeated block resolved**: all 10 occurrences map 1:1 onto identity ID04's payloads at the same internal offset, byte-identical across weeks and files — compiled-in per-operator constant data, consistent with the fixed `STARTING_OPERATOR_PROFILES`.

**Negative results (documented so they aren't retried)**:
- The two per-identity head varints (V1,V2) match **no** arithmetic function of f1/f2/rates/training-matrix values (exhaustive search, <2% tolerance, all-identity requirement)
- The dense payload interiors and the preamble are not plaintext numerics (no varint/float/int16 structure, entropy ~7.3 bits/byte) — but share an internal grammar: `[0x80–0x87][0xF8–0xFE]` sub-headers every ~20–90 bytes and nested `[value][0x0a]` delimiters. A decoding transform (XOR/delta/bit-level code) is still needed.
- The preamble uses the same queue grammar globally (5 segments at week 9 → 11 at week 13); candidate: order backlog / global event queue / RNG buffer

### Implications

1. **Reconstruction constraint**: per-event production amounts must be modeled as deterministic functions of crew configuration — no per-week noise in operator output
2. **The f3 delta table is directly harvestable** as ground-truth production quantities per (crew, slot) — usable for calibrating the output formula once slots are tied to operators/machines
3. **Department membership per operator is now known exactly** — including that the two "same-f1" operators sit in *different* departments
4. **Known-plaintext attack is now possible** on the dense payload interiors: we know each payload's week produced specific f3 deltas, giving target values to search for under candidate transforms
5. Any prior analysis keying operators on Float1 alone (including parts of #14) needs the 11-identity correction

### References

- `analysis/xtc/c2_constants_corrected.csv` (identity table), `c2_*.py`, `q2_*.py`, `ev_timeline*.py`, `q2_spans.csv`
- Discovery #14 (float model — verdicts c/d superseded), #15 (packed-region structure)

---

## 17. Spreadsheet Prediction Accuracy Quantified

**Date Discovered**: July 2026

**Category**: Validation / Historical Record

### The Discovery

The 2004 ProsimTable.xls forecasting pipeline was scored against actual game results wherever prediction/actual pairs exist in the archive. **The spreadsheet's production formula reproduces game output EXACTLY when inputs are correct** (`gross = productive_hours × standard_rate × efficiency` holds to the unit for all 8 REPT12 operators). Forward *forecast* accuracy was 89% per-operator / 93% on net output — the error came from coarse efficiency estimates, not wrong mechanics. The remembered "97% accuracy" is best explained as the **cumulative game-efficiency score** (0.949 at the last saved snapshot, trending toward ~0.97 in the final weeks) fusing with the genuine experience of exact model fidelity.

### Evidence

**Workbook pipeline** (all three versions): paste last week's report (`Entry`/`Sheet1`) → derive per-operator efficiency (`Operators`) → forecast the coming week (`Results`, `Weekly Planing`, `Forcasting`) → emit decision (`DECS14` tab).

**Snapshot dating**: Nelson.xls-era version (May 25) holds an exact paste of REPT12.DAT; Week3 version (Jun 5) plans game week 6; final version (Jul 13) plans game week 16 — which is why its forecasts cannot be scored against REPT14 (week 14).

**Accuracy table** (`analysis/xtc/v3_accuracy.csv`):

| Category | n | Mean accuracy | Note |
|---|---|---|---|
| Per-operator efficiency forecast | 9 | 89.3% | round estimates vs actual, systematic −6.8% under-forecast |
| Per-operator production forecast | 9 | 89.3% | proportional to efficiency estimate |
| Aggregate net output | — | 93.2% | errors partially cancel |
| Mechanics fidelity (known inputs) | 8 | **100.0%** | exact to the unit, REPT12 operators |
| Cumulative game efficiency (score, not forecast) | — | 94.9% | `Eff` tab, weeks 1–14; last weeks 1.288/1.282 |

**Corrections to prior records**:
- REPT14.DAT's roster is {1,2,3,4,5,6,7,18,26}; the "op 13" roster belongs to REPT13 (Shorty's)
- **DECS14.DAT is the actual submission that produced REPT14** — 9/9 match on operator, product, and scheduled hours. The archive DOES contain one matched decisions→report pair (partially easing Discovery #1's constraint; full end-to-end replay still needs the week-13 starting state)
- DECS14_week3.DAT is a different scenario (0/9 vs REPT14); DECS14_Aroot.DAT is a generic template identical to DECS12.txt except the week number
- The Results tab's daily "Should/Actual" columns are an internal what-if (a modeled raw-material-shortage factor of 0.7828), NOT recorded game actuals

### Implications

1. **The 2004 reverse-engineering was mechanically correct** — the production identity was nailed 20 years ago; only the efficiency *inputs* were estimates
2. **The reconstruction's validation target sharpens**: match the exact identity `gross = productive_hours × rate × efficiency` (already implemented) and treat 2004 forecast error as input uncertainty, not model error
3. **DECS14 + REPT14 form a usable constraint pair** for the simulation: given any candidate week-13 state, processing DECS14.DAT must produce REPT14.DAT
4. The "97%" memory is a fusion of a real ~95% efficiency score and real exact-fidelity experience — both flattering in substance, neither literally a 97% forecast metric

### References

- `analysis/xtc/v3_accuracy.csv`, `v3_*.py` scripts
- `archive/spreadsheets/ProsimTable*.xls` (three versions), `archive/data/REPT12-14.DAT`, `DECS14*.DAT`
- Discovery #1 (matched-pair constraint, partially eased), #9 (game efficiency vs operator efficiency — the same conflation trap)

---

## 18. Packed Payload Interiors Resist Decoding — Binary Frontier Closed

**Date Discovered**: July 2026

**Category**: Negative Result / Project Closure

### The Discovery

A systematic "transform hunt" on the XTC packed-payload interiors — using **known-plaintext leverage** (each payload's exact associated float values and production deltas) — returned **clean negatives across every era-plausible encoding family**. The interiors are an application-specific opaque serialization. Without the original software, source, or documentation, further decoding of the remaining ~85% of payload bytes is not achievable from these two files. The binary analysis frontier is closed, deliberately and with the negatives documented so no future effort re-treads this ground.

### What was tested (all with chance-baseline controls)

| Family | Result |
|--------|--------|
| Bitstream / variable-bit-width packing | **REFUTED** — all within-identity payload variation is byte-aligned prefix/suffix growth (99.8–100% agreement at zero bit shift; ~55% chance ceiling); no cross-identity sub-byte sharing (0/66 pairs) |
| Microsoft Binary Format floats (MBF32/64) | Zero hits, both files, raw + all transforms |
| VB Currency (int64 ×10⁴), scaled ints, fixed-point 16.16/8.24, packed BCD | Zero surviving hits after multiple-comparison and identity-duplication corrections |
| Base-128 VLQ (MIDI-style) | 5,357 candidate sequences; zero decode to any known target value |
| Rice/Golomb (k=0–8), Elias gamma/delta, unary — both bit orders | No self-consistent decode of the sparse regions |
| XOR (all 255 keys, positional, marker-derived), byte-delta, nibble-swap, bit-reverse | Every transform *increased* entropy; nothing dropped below 6 bits/byte |
| zlib/deflate, LZSS, RLE (round 1) | Already ruled out |

**Methodological notes worth keeping**: two false-positive machines were identified and corrected — zero-padding collisions (small ints as u32 match structural zero bytes) and identity-payload duplication (records sharing an identity share bytes, so "N confirmations" can be one coincidence replayed N times). Both are documented in `analysis/xtc/t4m_search.py` / `t4b_*.py`.

**Labeler bug found and fixed**: `map_common.py`'s original identity labeler keyed on f1 only, silently merging the two operators sharing f1=0.818824. This produced #16's now-corrected "template oscillation" claim. A corrected labeler (`build_identity_labeler2`, keyed on exact (f1,f2)) is now in `map_common.py`; the authoritative identity table remains `c2_constants_corrected.csv`.

### Implications

1. **What the XTC files can still give is already extracted**: format grammar, week numbers, 11 operator identities with departments, deterministic production signatures, event flags, the identity constants, and the queue/growth dynamics (Discoveries #14–#16)
2. **The remaining unknowns route through non-binary paths**: the PROSIM III textbook/Instructor's Manual, author outreach (Hottenstein, Biggs), or an original installation surfacing
3. **The negatives are an asset**: any future analyst (or a future model with better tooling) can start from `analysis/xtc/t4*_*.py` knowing exactly which hypothesis space is exhausted

### References

- `analysis/xtc/t4m_*.py` (known-plaintext encoding search, `t4m_hits.csv` raw data), `t4b_*.py` (bit-level and transform sweep)
- Discoveries #14–#16 (what *was* decoded), #13 action items (the non-binary paths)

---

## 19. First End-to-End Replay: Core Exact, Engine Gaps Identified

**Date Discovered**: July 2026

**Category**: Validation / Engine Audit

### The Discovery

The project's first end-to-end replay was run: Nelson's week-13 state was **fully back-derived from REPT14 itself**, his actual DECS14 decisions were fed through the reconstruction, and the output was diffed field-by-field against the actual historical report. **The core production identity reproduces all 9 operators' output exactly (0.00% error)** given true efficiency and productive hours. Run through the engine's own pathways, error is 8.90% (oracle efficiency) / 43.72% (native profiles) — and the diff localizes exactly which engine mechanics are wrong. Artifacts: `analysis/replay/r5_*`.

### Structural findings (corrections to project understanding)

1. **DECS column 1 is the OPERATOR id, not the machine id** — operators map to machine slots by position (rows 1–4 Parts, 5–9 Assembly). The engine's `apply_decisions_to_machines` misreads this (drops ops 18/26).
2. **The report "Production" column is NET good units** (gross = production + rejects) — this flips reject arithmetic.
3. **The flat 17.8% reject rate in the engine hot path is a net-vs-gross artifact.** True rate at $750 quality = **15.14%** of gross (mean 0.1515 across all 9 operators) — which matches Discovery #3's own curve. The unused `calculate_reject_rate()` in defaults.py is closer to correct than the hot path.
4. **REPT12/13/14 share exact beginning inventories** — all three "different games" (Discovery #1) descend from **one instructor-distributed saved state**. They are divergent branches of a common scenario, not unrelated runs.
5. **"Cumulative" columns are 2-week accounting-period totals** (period weeks 13–16, resets at 13), not game-lifetime totals — `cum14 = wk13 + wk14`, which is what makes week-13 state recovery exact. *(Corrected Dec 2026: they are weeks 1 and 2. See #26.)*

### Verified vs broken (from the diff)

| Mechanic | Verdict |
|---|---|
| Production identity (hours × rate × efficiency, rejects at 15.14% of gross) | **EXACT — 9/9 operators, 0 units error** |
| Week-13 state recoverability from REPT14 | **EXACT** (all balance identities close) |
| Reject rate in engine hot path (17.8% flat) | **WRONG** — use 15.14% @ $750 applied to gross |
| Availability/downtime (productive < scheduled hours) | **MISSING** — dominant production-error source (e.g. op6: 34.2 of 50 hrs) |
| Labor cost | WRONG basis — real: scheduled hrs × $10 + overtime >40h at 1.5× (matches 4000 exactly) |
| Raw-material cost | WRONG — real: gross parts × {X′:1, Y′:2, Z′:3} units × ~$1.14 weighted avg |
| Equipment cost | WRONG — real ≈ $20–25 per *scheduled* hour (engine ~3–4× high) |
| Carrying costs | WRONG — value-scaled per type (parts 0.05/0.09/0.13; products 0.10/0.23/0.42), engine flat |
| Setup costs | Unreconstructable without week-13 assignments (state gap, not engine bug) |

### Ranked engine fixes (by match improvement; all applied in July 2026; 2 and 4 replaced in December 2026, feature 001)

1. Reject rate → 15.14% @ $750 applied to gross
2. Add availability/productive-hours model (distinct from scheduled × efficiency)
3. Raw-material costing (per-type units + weighted valuation)
4. Equipment rate/basis
5. Labor: scheduled hours + overtime premium
6. Value-scaled carrying rates
7. DECS operator-id column mapping in `apply_decisions_to_machines`

### Implications

1. **The replay methodology works** — REPT-based state recovery is exact, making any future matched pair immediately usable
2. **The engine has a concrete, prioritized punch list** derived from ground truth rather than inference
3. **Discovery #1 revised**: the three REPT files are branches of one shared scenario — cross-file comparisons are better-grounded than previously thought (common ancestor state), and the "shared scenario" model strengthens the fixed-demand-scenario hypothesis
4. After fixes 1–6, the reconstruction should reproduce the historical week's deterministic fields exactly — the strongest claim the project has ever been positioned to make

### References

- `analysis/replay/r5_replay.py`, `r5_week13_state.md`, `r5_diff.csv`, `r5_production_check.csv`, `r5_rept14_fields.csv`
- Discovery #17 (the matched pair), #3 (reject curve — vindicated), #1 (revised)

---

## 20. Bill of Materials Is Nested, Not 1:1

**Date Discovered**: December 2026

**Category**: Formula Correction

> **Engine status**: Applied in December 2026 (feature 001). The "engine" described below is the one before the change.

### The Discovery

Each product uses its own part plus the parts of every simpler product. X uses X'. Y uses X' and Y'. Z uses X', Y' and Z'.

### Evidence

Parts used should equal gross assembly output (production + rejects) under the correct recipe. All four archived weeks:

| Week | Gross X / Y / Z | Nested recipe predicts X' / Y' / Z' | Reported "Used in Production" | 1:1 recipe predicts |
|---|---|---|---|---|
| week1.txt | 1658 / 1092 / 1470 | 4220 / 2562 / 1470 | 4220 / 2562 / 1470 | 1658 / 1092 / 1470 |
| REPT12 | 2407 / 2584 / 0 | 4991 / 2584 / 0 | 4991 / 2584 / 0 | 2407 / 2584 / 0 |
| REPT13 | 1533 / 1071 / 1090 | 3694 / 2161 / 1090 | 3695 / 2161 / 1090 | 1533 / 1071 / 1090 |
| REPT14 | 2977 / 1882 / 0 | 4859 / 1882 / 0 | 4860 / 1883 / 0 | 2977 / 1882 / 0 |

The nested recipe is exact to within 1 unit (report rounding). The instructor deck `ProSim_intro.ppt` states the same recipe.

### Implications

1. X' demand is far higher than the engine assumes (2.5x in week 1), so parts planning in the current engine is much too easy.
2. The "verified 100%" status on the 1:1 recipe was wrong. The Discovery #19 replay did not catch it because it checked production and costs, not parts consumption.
3. Any strategy or demand calibration done against the current engine needs to be redone after this is fixed.

### References

- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`; `archive/docs/ProSim_intro.ppt`
- `prosim/config/defaults.py` (`BOM`)

---

## 21. Training Costs $200 and Operators Keep Working

**Date Discovered**: December 2026

**Category**: Formula Correction

> **Engine status**: Applied in December 2026 (feature 001). Before that, the engine charged $1,000 per operator and set their hours to 0.

### The Discovery

A training flag of 1 in the DECS file costs $200 for the week. The flagged operator still works their scheduled hours.

### Evidence

| Decisions file | Operators flagged | Matching report | Training cost | Per operator |
|---|---|---|---|---|
| `DECS14_Aroot.DAT` (same decisions as `DECS12.txt`) | 5 (ops 2, 3, 6, 7, 9) | week1.txt | $1,000 | $200 |
| `DECS14.DAT` | 9 (all) | REPT14 | $1,800 | $200 |

- All 9 flagged operators in REPT14 have scheduled hours and output. So do the 5 in week1.txt.
- `DECS14_Aroot.DAT` matches week1.txt on operator, part, hours, budgets and orders, so it is the decision file for that week.
- REPT12 ($1,600) and REPT13 ($1,800) are also multiples of $200. Their decision files are missing, so they are consistent but not proof.
- The $1,000 estimate probably came from reading week 1's total as a per-operator price.

### Implications

1. Training is a small running cost, not a week of lost output. That changes the main strategic trade-off in the early weeks.
2. `tests/test_replay_rept14.py` passes `training_cost=0.0`, so the replay test does not cover this.

### References

- `archive/data/DECS14.DAT`, `DECS14_Aroot.DAT`, `DECS12.txt`, `REPT14.DAT`, `week1.txt`
- `prosim/config/defaults.py` (`training_cost_per_worker`), `prosim/engine/workforce.py` (`send_to_training`)

---

## 22. Equipment Is $20/Hour, Except Assembly Machine 5 at $40

**Date Discovered**: December 2026

**Category**: Formula Correction

> **Engine status**: Applied in December 2026 (feature 001). Before that, the engine used a blended ~$21.05 per scheduled hour.

### The Discovery

Equipment usage is $20 per scheduled hour on every machine except the fifth assembly machine, which costs $40.

### Evidence

| Week | Predicted X / Y / Z | Reported X / Y / Z | Flat $20 predicts |
|---|---|---|---|
| week1.txt | 2400 / 1600 / 4000 | 2400 / 1600 / 4000 | 2400 / 1600 / 3200 |
| REPT12 | 4000 / 4000 / 0 | 4000 / 4000 / 0 | 4000 / 4000 / 0 |
| REPT13 | 2800 / 2000 / 3940 | 2800 / 2000 / 3940 | 2800 / 2000 / 2740 |
| REPT14 | 4400 / 3600 / 0 | 4400 / 3600 / 0 | 4400 / 3200 / 0 |

Exact in every column. REPT12 ran only four assembly machines, so it cannot tell the two rules apart; the other three weeks can.

### Implications

1. Replaces the blended $21.05 rate from #19, which only fits a week with REPT14's exact hours.
2. The fifth assembly machine is deliberately expensive capacity, so using it is a real decision.

### References

- `archive/data/` (same four reports); Discovery #19
- `prosim/config/defaults.py` (`EQUIPMENT_USAGE_COST_PER_SCHEDULED_HOUR`)

---

## 23. Starting Operators Are Already Part-Trained

**Date Discovered**: December 2026

**Category**: Core Mechanic

> **Engine status**: Applied in December 2026 (feature 001). Before that, all nine operators started at training level 0, the "engine" figures below. Their starting levels are estimates.

### The Discovery

In week 1 the nine starting operators work at 61-122% of standard pace. The engine starts them at 18-25%.

### Evidence

Pace is gross output / (productive hours x standard rate), from week1.txt:

| Operator | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Real week 1 | 83% | 71% | 122% | 67% | 65% | 91% | 104% | 61% | 64% |
| Engine week 1 | 23% | 24% | 25% | 24% | 23% | 18% | 21% | 18% | 19% |

### Implications

1. The engine's first weeks are several times less productive than the original's.
2. The exact starting training level of each operator is still an estimate. The closest fit to the training matrix is levels 2, 1, 5, 1, 1, 5, 5, 1, 1 for operators 1-9, but tier, level and proficiency cannot be separated from one week of data.

### References

- `archive/data/week1.txt`; Discoveries #4, #5, #7
- `prosim/models/company.py` (`at_opening_week`)

---

## 24. Students Had to Work Out Operator Efficiency Themselves

**Date Discovered**: December 2026

**Category**: Gameplay / Interface

### The Discovery

The weekly report never states an operator's efficiency. Students were taught a formula and calculated it from the report each week.

### Evidence

1. **The report**: `week1.txt` lists scheduled hours, productive hours, production and rejects per operator, with no efficiency column. The REPT files returned to students hold the same fields and nothing more. The only "Percent of Efficiency" is the whole company's score.
2. **The instructor's slide**: "Worker Proficiency" in `ProSim_intro.ppt` works an example: scheduled 40 hours on Y', worked 38 (machine breakdown), produced 1400. The embedded equation reads `1400 / (38 x 50) x 100 = 73.7%`. The slide adds "Training will improve proficiency" and "See figure 2.4 for human resource records".
3. **The 2004 spreadsheets**: `Prosim spreadsheet.xls` (saved May 19, 2004) has an "Operator Effeciency" table for week 1. All nine values equal `(production + rejects) / (productive hours x standard rate)`.
4. **Unknown workers**: the same sheet plans with "Oper Effec (Ex .75)", and the `Operators` tab of the final `ProsimTable.xls` holds exactly 75.00% for operators with no data.
5. **Estimates were often wrong**: that tab compares "Actual" with "Estimated" for each operator (Op 3: 132.40% against 118%; Op 6: 98.62% against 118%).

### Implications

1. An interface that shows efficiency, a training ceiling or an output forecast gives students more than the original did.
2. The training ceiling was never disclosed in any surviving material. The 2004 training table was inferred by counting trained weeks.

### Open Question

Figure 2.4 is in the PROSIM III textbook, which has not been obtained. It could be a blank record form or a table of starting values for the nine operators.

### References

- `archive/docs/ProSim_intro.ppt`; `archive/data/week1.txt`
- `archive/spreadsheets/Prosim spreadsheet.xls`, `ProsimTable.xls` (`Operators`)
- Discoveries #4, #7, #17, #23

---

## 25. How the Company Efficiency Score Is Calculated

**Date Discovered**: December 2026

**Category**: Scoring

> **Engine status**: Applied in December 2026 (feature 001).

### The Discovery

The score that ranked the class is `standard cost / actual cost`. Standard cost is a fixed amount for each good finished product made that week: **X $3.22, Y $7.56, Z $13.93**.

### Evidence

Finished products net of rejects, against the "Total Std. Costs" on each report:

| Report | X | Y | Z | Rule | Report | Score by rule | Score on report |
|---|---|---|---|---|---|---|---|
| `week1.txt` | 1407 | 927 | 1247 | $28,909 | $28,913 | 64.68 | 64.7 |
| `REPT12.DAT` | 2152 | 2310 | 0 | $24,393 | $24,395 | 54.28 | 54.29 |
| `REPT13.DAT` | 1333 | 931 | 948 | $24,536 | $24,540 | 58.61 | 58.62 |
| `REPT14.DAT` | 2527 | 1597 | 0 | $20,210 | $20,214 | 54.86 | 54.86 |

The three amounts are also in the 2004 spreadsheet. The standard costs on the `Eff` tab divide exactly: 1923 x 3.22 = 6192.06, 2136 x 7.56 = 16148.16, 2563 x 13.93 = 35702.59. The reports run $2 to $4 higher (for week 1, see #31), so the original amounts probably had more decimals (a fit gives about 3.222, 7.559 and 13.931).

The cumulative score is total standard cost over total actual cost, not an average of the weekly scores: 53304 / 89631 = 59.47% on `REPT12.DAT`.

The project owner confirms that the 2004 class was ranked on efficiency.

### Implications

1. The engine did not do this: it used a placeholder of $10 per unit, and its cumulative score repeated the current week's.
2. The surviving cumulative columns cover two weeks only (see #26), so they can't show whether the total ever resets.

### References

- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`; `archive/spreadsheets/ProsimTable.xls` (`Eff`)

---

## 26. REPT12, REPT13 and REPT14 Are Three Companies in Week 2

**Date Discovered**: December 2026

**Category**: Data Integrity (corrects #1 and #19)

> **Engine status**: Applied in December 2026 (feature 001).

### The Discovery

The first number in a REPT or DECS file is the **company** and the second is the **week**. The project has read them the other way round. The three reports are companies 12, 13 and 14, all in week 2, straight after the week 1 in `week1.txt`.

### Evidence

1. **The costs**: cumulative minus current week equals `week1.txt` on all 35 cost lines, in all three files. The total is $44,693 each time.
2. **The instructor's slides** (`475ProSim.ppt`): files are named `DEC#.dat` and `REPT#.dat`, "with the # being your company number", and "Week one has been done for you".
3. **The headers**: `DECS14.DAT` starts `14 2`, `DECS14_week3.DAT` starts `14 3`, and the last decision sheet in `ProsimTable.xls` starts `14, 16`.
4. **The folder**: the original copies of all three reports sit in a folder called `week 2`.
5. **The 2004 score list** (`Eff` tab) gives 54.86% for week 2, the score on `REPT14.DAT`.
6. **Opening stock**: all three reports open with exactly what `week1.txt` closes with (X' 1139, Y' 492, Z' 1517, X 1472, Y 1032, Z 1317, no raw materials).
7. **Order due dates**: the open orders on these reports are due in weeks 3, 4 and 5. In a week 12 to 14 report they would be long past.
8. **The first number stays put as the weeks move on**: decision files exist headed `14 1`, `14 2` and `14 3`, and the last two sit in folders named `week 2` and `Week 3`.

### Implications

1. **#1**: the reports are three students in the same week of the same class, not different games at weeks 12 to 14. That is why cumulative costs fall from file to file.
2. **#19, point 4**: the shared starting state is the end of `week1.txt`. **Point 5** is wrong: the columns total weeks 1 and 2, not a two-week accounting period, and the "week 13" recovered there is week 1. The arithmetic and the exact replay still hold.
3. `week1.txt` is the shared opening week, so three separate week 1 to week 2 transitions can now be checked.
4. The parsers, some tests and several documents used the old labels.

### References

- `archive/data/`; `archive/docs/475ProSim.ppt`; `prosim/io/rept_parser.py`, `prosim/io/decs_parser.py`

---

## 27. The 2004 Price List Survives, and the Engine Disagrees With It

**Date Discovered**: December 2026

**Category**: Formula Correction

> **Engine status**: Applied in December 2026 (feature 001).

### The Discovery

The `Cost` tab of `ProsimTable.xls` is a price list for the whole game. Knowing that the REPT files are week 2 (#26) makes week 1 the previous week for all three, so almost every price can be checked.

| Charge | 2004 price | Engine before | Checked on the reports |
|---|---|---|---|
| Hiring | $300 per worker | $2,700 | Yes. Week 1 is 9 starting workers x $300; week 2 is 2 hires = $600 |
| Raw material order | $1,200 per order, regular or rush | $100, plus $1,200 if rush | Yes |
| Finished part order | $400 per kind of part | $100 | Yes |
| Finished parts, each | X' $2.55, Y' $4.43, Z' $6.45 | $4.25, $6.20, $8.06 | Yes |
| Setup | $20 per hour: X 2 hours, Y 3, Z 4 | $40 per hour | Yes, for each product |
| Raw material storage | $0.03 per unit | $0.01 | Yes |
| Late products, each | X $0.65, Y $1.50, Z $2.80 | $10 | No shipping-week report survives. The instructor's slides give the same prices |
| Idle worker | $200 per week | $200 | Yes |
| Letting a worker go | $400 | $400 | No. Slides give the same price |

The tab also confirms #21 (training $200), #22 (machines $20, "5th station" $40) and #25 (standard costs).

### Evidence

33 of 33 checked lines agree within $1: ordering, hiring, training and bought parts in `week1.txt`, and hiring, idle workers, ordering, raw material storage, setup and bought parts in `REPT12`, `REPT13` and `REPT14`.

### Implications

1. #19 called setup costs unreconstructable because the previous week's machine assignments were missing. They are in `week1.txt`.
2. The $2,700 hiring cost marked verified was the week 1 total for nine workers, the same mistake as training in #21.
3. Bought parts appear to be charged when they are used. Companies 12 and 14 received 400 Z' in week 2, made no Z, and were not charged for them.

### Still Open

The raw material price. All three week 2 reports average $1.1418 per unit. The slides list volume prices ($1.120, $1.085, $1.035, plus $0.10 for rush orders), and no combination tried so far gives that average.

### References

- `archive/spreadsheets/ProsimTable.xls` (`Cost`); `archive/docs/ProSim_intro.ppt`; the four archived reports
- `prosim/engine/costs.py`, `prosim/config/defaults.py`

---

## 28. Workers Were the Same People in Every Plant, and Hiring Meant Writing a New Number

**Date Discovered**: December 2026

**Category**: Core Mechanic

> **Engine status**: Applied in December 2026 (feature 001). Before that, the engine never hired, gave hired workers random abilities, capped hours at 50, and read training flag 0 as "train". The abilities of workers 10 to 28 are estimates.

### The Discovery

There were 28 numbered workers. Every company started with 1 to 9 and could hire from 10 to 28 by writing that number on the decision sheet. A given number was the same person, with the same pace, in every company.

| Rule | Value | Source |
|---|---|---|
| Hiring | $300, by scheduling a new number | Reports, #27 |
| Left off the sheet for a week | Laid off, $200 | Slides, reports |
| Left off two weeks in a row | Let go, $400 | Slides |
| Scheduling someone already let go | No one shows up | Slides |
| A number that doesn't exist (the slide's example is 82 instead of 28) | No one shows up | Slides |
| The same worker on two machines | No one shows up | Slides |
| Hours | 20 minimum, time and a half above 40 | Slides |
| Highest hours seen | 60 (three workers in REPT13) | Reports |

### Evidence

1. **Same pace everywhere**: pace is gross output / (productive hours x standard rate), from the three week 2 reports. The widest gap for any worker is 0.3 points, although they were on different machines and products.

| Worker | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 13 | 18 | 26 |
|---|---|---|---|---|---|---|---|---|---|---|
| Company 12 | 84.0% | 91.4% | 125.2% | 67.6% | | 92.7% | 105.5% | | 67.5% | 72.2% |
| Company 13 | 84.0% | 91.4% | 125.2% | 67.5% | 65.3% | 92.7% | 105.6% | 24.9% | | 72.2% |
| Company 14 | 84.0% | 91.5% | 125.2% | 67.6% | 65.6% | 92.7% | 105.6% | | 67.8% | 72.2% |

2. **Hiring and layoffs to the dollar**: each company used two numbers above 9 and was charged $600 for hiring. Company 12 left off workers 5, 8 and 9 and paid $600. Companies 13 and 14 left off 8 and 9 and paid $400.
3. **By number**: the first column of `DECS14.DAT` (3, 5, 2, 7, 4, 6, 1, 26, 18) is the operator column of REPT14, in the same order (first noted in #19).
4. **28 workers**: the `Operators` tab of `ProsimTable.xls` and `ProsimTable(Week3).xls` lists operators up to 28, with 75% for the unknown ones.
5. **The slide** "9 operators needed" in `ProSim_intro.ppt` states the layoff, no-show and hours rules.
6. **Training flag**: in `DECS14.DAT` all nine flags are 1 and REPT14 charges 9 x $200, so 1 means train (#21). `decs_parser.py` read 0 as train.

### Implications

1. Pace belongs to the worker, not the job. Nobody is better at one product than another.
2. Students in one class could compare notes about workers. Companies 12 and 14 both hired 18 and 26.
3. Hired workers start at very different levels: 72%, 68% and 25% in their first week.

### Still Open

- The abilities of the other 16 workers (#32 has a likely answer). The 2004 sheets hold figures for 10, 11, 13 and 19 (82%, 67%, 76%, 91%), after an unknown amount of training.
- The highest hours the original allowed.

### References

- `archive/docs/ProSim_intro.ppt`; `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`, `DECS14.DAT`
- `prosim/io/decs_parser.py`, `prosim/engine/simulation.py`, `prosim/engine/workforce.py`

---

## 29. Running Short of Material Cut Everyone's Hours by the Same Share

**Date Discovered**: December 2026

**Category**: Core Mechanic

> **Engine status**: Applied in December 2026 (feature 001). Before that, the engine made products even when there was no material for them, and printed hours x pace as "productive hours".

### The Discovery

"Productive hours" on the report are clock hours worked. They fall below scheduled hours for three reasons, in this order:

1. **Setup**: 2 hours for X, 3 for Y, 4 for Z (#27).
2. **A breakdown**: 10% of the machine's scheduled hours. One case only.
3. **Not enough material**: every machine that needs the missing item is cut by the same share.

Assembly can use opening stock, parts received, and **80% of the good parts made that week**. The parts department can use all raw material on hand.

### Evidence

Hours predicted from each report's stock, orders, pace and schedule, against the hours printed on it. Every assembly machine that ran in week 2:

| Company | Short of | Scheduled less setup | Predicted | Printed |
|---|---|---|---|---|
| 12 | X' | 48, 50, 47, 48 | 43.1, 44.9, 42.2, 43.1 | 43.1, 44.9, 42.2, 43.1 |
| 13 | Y' (X is unaffected) | 33, 60, 60 | 21.2, 38.5, 38.5 | 21.2, 38.5, 38.5 |
| 14 | Y' (X is unaffected) | 50, 47, 17 | 34.2, 32.1, 11.6 | 34.2, 32.1, 11.6 |

With all of the week's parts available instead of 80%, none of the three fits.

In `week1.txt` the parts department ran out of raw material (stock ends at 0). Taking 10% off worker 2's machine, whose product was charged the $400 repair, gives one share for all four machines, 92.5%, and hours of 37.0, 33.3, 37.0 and 37.0. The report prints exactly those.

Company 13 also shows the order: with Z and Y already cut for Y', there was enough X' for everyone, and its X machines ran full hours.

### Implications

1. Output is limited by the scarcest part, and one short part slows every product that uses it.
2. The reject rates on the three reports are 10.6% at $1,000, 13.0% at $850 and 15.1% at $750. The logarithmic curve (#3) gives 11.9% and 13.7% for the first two. The curve has not been changed.

### Still Open

- Whether a breakdown always costs 10%, or that was one week's luck.
- What happens when two different parts run short together.

### References

- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
- `prosim/engine/production.py`, `prosim/engine/inventory.py`

---

## 30. The Demand Estimate Moved Every Week

**Date Discovered**: December 2026

**Category**: Core Mechanic

> **Engine status**: applied (December 2026). Every report redraws the estimate around the real order, and the truck takes the real order. Three things are assumptions: real orders have a standard deviation of 300 around the base demand, the draws follow a normal curve, and each week's error is drawn on its own. No surviving report covers a shipping week.

### The Discovery

The estimated demand on the report was redrawn each week, and closed in on the real order as the truck approached. Every company in a class saw the same estimate.

### Evidence

| Product | `week1.txt`, 3 weeks before the truck | REPT12, 13 and 14, 2 weeks before | Change |
|---|---|---|---|
| X | 8,467 | 8,127 | -340 |
| Y | 6,973 | 6,720 | -253 |
| Z | 5,475 | 5,147 | -328 |

An instructor's slide on the sales forecast gives the spread: "300, 200 the 100 as you approach shipping day".

### Implications

1. A plan made in the first week of a month aims at a number that will change.
2. `forecast_std_dev_weeks_out` in the config holds the 300, 200 and 100. `order_std_dev` holds the assumed spread of the real order.

### Still Open

- What the real order was drawn from. No surviving report covers a shipping week.

### References

- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
- `prosim/engine/demand.py`

---

## 31. Week 1 Printed a Standard Cost That the Next Week Did Not Carry On

**Date Discovered**: December 2026

**Category**: Data Integrity

> **Engine status**: applied (December 2026) to the printed report only. Scores are unchanged.

### The Discovery

`week1.txt` prints a total standard cost of $28,913. All three week 2 reports count on from $28,909. The files can't say which figure is the odd one. The order in which the reports list regular raw material orders fits a table of three reused slots. That is inferred from two different cases.

### Evidence

Standard cost since week 1, less the standard cost of week 2, is what each company brought from week 1:

| Report | Since week 1 | Week 2 | Brought from week 1 |
|---|---|---|---|
| `REPT12.DAT` | 53,304 | 24,395 | 28,909 |
| `REPT13.DAT` | 53,449 | 24,540 | 28,909 |
| `REPT14.DAT` | 49,123 | 20,214 | 28,909 |

The amounts behind the standard costs had more decimals than we know (see #25), and the week 2 reports don't settle which figure they lead to. Solving for the three amounts from those reports gives, for week 1:

| Products counted from | Week 1 comes to |
|---|---|
| The machine lines | $28,913.1 to $28,914.6 |
| The stock lines | $28,909.4 to $28,910.9 |

The two differ by one X on `REPT13.DAT` (1333 or 1334) and one Y on `REPT14.DAT` (1597 or 1598), which looks like rounding in the reports. That alone moves the answer from one figure to the other.

$28,909 is what the products of week 1 come to at the round amounts, X $3.22, Y $7.56 and Z $13.93. Why week 1 and the week 2 reports differ by $4 is unknown.

`week1.txt` lists the regular order due in week 4 before the one due in week 2. The three week 2 reports all list week 4 before week 5, so there are two different cases, not four. Sorting by `(week due - 1) mod 3` fits both. A regular order takes 3 weeks, so a table of three reused slots is inferred, not shown.

### Implications

1. The engine keeps $28,909 as the figure for week 1, so later scores match the originals.
2. The printed week 1 shows $28,913 (`printed_standard_costs` in `opening_week.json`). Every line of it now equals `week1.txt`.
3. The slot rule is a guess that fits the two cases there are. No surviving report has three regular orders on the way.

### References

- `archive/data/week1.txt`, `REPT12.DAT`, `REPT13.DAT`, `REPT14.DAT`
- `prosim/io/printed_report.py`, `tests/test_printed_report.py`

---

## 32. A Spanish Descendant of PROSIM Survives, and Its Worker Table Fits Our 28 Workers

**Date Discovered**: December 2026

**Category**: Core Mechanic

> **Engine status**: Applied to workers 10 to 28 in December 2026. Before that, their abilities were guesses. Workers 1 to 9 keep the figures fitted to `week1.txt`.

### The Discovery

SIMPRO, a Spanish-language simulator sold by Michelsen Labsag, is PROSIM under another name. Its public user manual lists all 28 workers, with the days each had worked, the days each had trained and a rating. Together with our training table, that list predicts the pace of all twelve workers the 2004 files give a first pace for.

The manual names neither PROSIM nor its authors. That one comes from the other is inferred from the rules they share.

### Evidence

**1. The same game at other prices.** SIMPRO plays in days, PROSIM III in weeks.

| Rule | SIMPRO | PROSIM III |
|---|---|---|
| Products and parts | X, Y, Z from X', Y', Z' | The same |
| Raw material per part | 1, 2, 3 | 1, 2, 3 |
| Regular and rush orders | 3 periods, 1 period | The same |
| Truck | Every 3rd period, with fines and backorders | The same |
| Workers | 28, hired by writing their number | The same |
| Left off the sheet | Suspended, then let go on the 3rd day | Laid off, then let go in the 2nd week |
| Least and most hours | 4 and 12 of a normal 8 | 20 of a normal 40. 60 is the most seen |
| Efficiency | Standard cost / actual cost | The same (#25) |
| Machines | 4 and 4 | 4 and 5 |
| One finished product takes | Its own part only | Nested parts (#20) |

**2. The worker table.** The two columns of days are the row and column of the training matrix (#4): days worked without training pick the row, and days of training pick the column. The rating is a factor on top.

| Worker | Days without, with training | Rating | Matrix | Predicted | Seen |
|---|---|---|---|---|---|
| 1 | 1, 2 | Average | 81 | 81% | 83% |
| 2 | 8, 1 | Good | 67 | 70% | 71% |
| 3 | 5, 6 | Excellent | 111 | 122% | 122% |
| 4 | 4, 1 | Good | 65 | 68% | 67% |
| 5 | 4, 1 | Average | 65 | 65% | 65% |
| 6 | 5, 7 | Poor | 114 | 91% | 91% |
| 7 | 7, 7 | Fair | 115 | 104% | 104% |
| 8 | 1, 1 | Average | 63 | 63% | 61% |
| 9 | 1, 1 | Average | 63 | 63% | 64% |
| 13 | 3, 0 | Excellent | 21 | 23% | 25% |
| 18 | 1, 1 | Excellent | 63 | 69% | 68% |
| 26 | 3, 1 | Excellent | 64 | 70% | 72% |

The average miss is 1.1 points. With the 28 people shuffled at random, none of 20,000 tries came as close, and the average miss was 22.5 points.

The factors are fitted to these twelve workers: poor 0.80, fair 0.90, average 1.00, good 1.05, excellent 1.10. The days are not fitted. Worker 13 is the only one of the three hired who had never been trained, and the only one who started at about 25%.

**3. The other 16 workers**, days without and with training:

| Worker | Days | Rating | Worker | Days | Rating |
|---|---|---|---|---|---|
| 10 | 3, 2 | Average | 20 | 4, 2 | Average |
| 11 | 8, 0 | Average | 21 | 3, 1 | Average |
| 12 | 4, 2 | Poor | 22 | 2, 1 | Good |
| 14 | 0, 2 | Fair | 23 | 5, 1 | Fair |
| 15 | 2, 4 | Poor | 24 | 1, 1 | Average |
| 16 | 3, 1 | Good | 25 | 0, 5 | Poor |
| 17 | 7, 1 | Fair | 27 | 5, 2 | Average |
| 19 | 2, 2 | Good | 28 | 3, 3 | Fair |

### Implications

1. The rows of the training matrix, which we called quality tiers, look like days or weeks already worked without training.
2. Workers 10 to 28 are now set from this table. For 13, 18 and 26 the factor is the one seen in the 2004 reports, not the one for their rating.
3. SIMPRO's manual gives period Spanish wording for the game's terms.
4. SIMPRO's prices, machines and recipes differ, so its other rules are hints, not evidence for PROSIM III.

### Still Open

- Whether the workers without a 2004 pace were the same in PROSIM III.
- The exact factor for each rating. Within a rating, the seen factors spread by up to 0.11.
- How SIMPRO came from PROSIM. The advanced manual, which this one refers to for worker ratings and training, has not been found.

### References

- Michelsen Labsag Ltd., *Gerencia de Operaciones, Manual del Usuario, Básico* (SIMPRO), figure 2.3: https://labsag.co.uk/manuales_v6/Manual_Simpro_Basico_Usuario.pdf (read December 2026. It is copyrighted, so no copy is kept here)
- Discoveries #4, #23, #25, #28; `prosim/config/defaults.py` (`TRAINING_MATRIX`, `WORKERS`)

---

## Future Discoveries Needed

### High Priority

1. ~~Decode XTC packed-record payload internals~~ **CLOSED (see #18)** — exhaustive transform hunt returned clean negatives; remaining payload bytes need the original software/docs, not more binary analysis
2. **XTC Float2 exact formula**: Now known to be a fixed-at-hire efficiency-band coefficient (see #14); exact computation still open
3. **Machine repair probability**: Exact formula and maintenance budget effect. Also whether every company in a class had the same breakdowns or its own
4. **Starting company state**: What are Week 0 values?
5. **PROSIM III Textbook** - Amazon order never arrived (as of Jul 2026); authors/archives not yet contacted (see #13 action items)

### Medium Priority

5. **Hired operator generation**: Each number from 10 to 28 is a fixed person (#28). What are the abilities of the 16 nobody left first-week data for? #32 has a likely answer
6. **Training progression**: Exact weeks required per training level
7. **Demand generation seed**: How is randomness seeded?
8. **Contact Chao-Hsien Chu**: Author may have source code or documentation

### Low Priority

9. **Carrying cost exact rates**: Parts and products per-unit costs
10. **Setup time edge cases**: Behavior when machine was idle
11. **PROSIM I and II history**: What were the earlier Greenlaw editions like?

---

## Document History

| Date | Change |
|------|--------|
| Dec 2025 | Initial creation with 10 key discoveries |
| Dec 2025 | Added #11: ProsimTable.xls evolution traced via recovered floppy file |
| Dec 2025 | Added #12: PROSIM VII thesis (1992) found - establishes academic lineage |
| Dec 2025 | **MAJOR UPDATE** - Added #13: Two separate PROSIM product lines identified. Updated #12 to clarify Mize lineage is NOT our ancestor. PROSIM III (Greenlaw, 1969-1996) is our actual target. |
| Dec 2025 | Added research report findings to #13: Living co-author contact (Hottenstein), Instructor's Manual ISBN, ABSEL archives, academic citations. |
| Jul 2026 | Added #14: Full XTC re-analysis (multi-agent). Corrected #6 (byte 9 = week number, not operator count; log grows in shipping-period blocks, not weekly snapshots; same-game saves). Float2 bounded to fixed per-operator efficiency coefficient. |
| Jul 2026 | Added #15: Packed region structure decoded (numbered records 1:1 with body log, identity-keyed templates, queue suffixes, event tails). Archive sweep confirmed no third save / no original software; third DECS14 variant captured as `DECS14_Aroot.DAT`. |
| Jul 2026 | Added #16: Department tags, 11-identity correction, deterministic crew production signatures, reversible event flags, f3/f4 model corrected (supersedes #14 verdicts c/d). |
| Jul 2026 | Added #17: Spreadsheet prediction accuracy quantified (mechanics exact, forecasts 89-93%); DECS14↔REPT14 matched pair identified; REPT14 roster corrected. |
| Jul 2026 | Added #18: Transform hunt closed with documented clean negatives; #16 oscillation claim corrected (labeler bug, fixed in map_common.py). Binary frontier closed. |
| Jul 2026 | Added #19: First end-to-end replay (DECS14→REPT14). Production identity exact 9/9; engine cost/reject/downtime gaps identified with ranked fix list; REPT12/13/14 revealed as branches of one shared instructor state. |
| Jul 2026 | Engine corrections from #19's ranked fix list applied (commit `429913b`); 422 tests pass. Documentation consistency pass: added update banner to #1 (end-to-end validation achieved, shared-ancestor-state revision); corrected stale 17.8%-reject-rate, flat-carrying, and $100/hr-equipment claims across `verification_guide.md`, `algorithms.md`, `calibration_report.md`, `forensic_verification_status.md`, and `history.md`. |
| Dec 2026 | Added #20-#23, found while preparing gameplay prototypes: nested bill of materials, $200 training while working, $20/$40 equipment rates, part-trained starting operators. Engine NOT changed; status rows in `forensic_verification_status.md` corrected. |
| Dec 2026 | Added #27: 2004 price list found in `ProsimTable.xls`, 33 of 33 checked lines match. Engine NOT changed. |
| Dec 2026 | Added #25 (efficiency score rule, matches all four reports) and #26 (REPT12/13/14 are companies 12, 13 and 14 in week 2; corrects #1 and #19). Engine and parsers NOT changed. |
| Dec 2026 | Added #30: the demand estimate moved every week, the same for every company. Engine NOT changed. |
| Dec 2026 | Added #29: hours worked follow from setup, breakdowns and material on hand. Predicts every machine's hours in all four reports. Engine NOT changed. |
| Dec 2026 | Added #28: workforce rules from the instructor's slides and three reports. 28 numbered workers, the same in every company, hired by writing their number. Engine NOT changed. |
| Dec 2026 | Added #24: operator efficiency was calculated by students, not reported (instructor slide formula, 2004 spreadsheets). |
| Dec 2026 | #20 to #23 and #25 to #29 applied to the engine, parsers and documents (feature 001). |
| Dec 2026 | #30 applied to the engine. The spread of the real order (300) is an assumption. |
| Dec 2026 | Added #31: week 1 printed $28,913 but week 2 counts on from $28,909, and the order of regular orders fits three reused slots (inferred). Applied to the printed report. |
| Dec 2026 | Added #32: SIMPRO, a Spanish descendant of PROSIM, lists all 28 workers, and the list fits the twelve we can check. Engine NOT changed. |
| Dec 2026 | #32 applied to workers 10 to 28 in the engine. |

---

*This document is part of the PROSIM Reconstruction Project forensic documentation suite. See also: `forensic_verification_status.md`, `verification_guide.md`, `xtc_verification_guide.md`.*
