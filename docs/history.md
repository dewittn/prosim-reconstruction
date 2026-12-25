# PROSIM: A History of Preservation

> Preserving 55+ years of educational software history

## The Story of PROSIM

PROSIM (Production Simulation) is one of the pioneering educational simulation games in the field of operations management. This document tells the story of its origins, evolution, and the reconstruction that began in 2025 based on forensic analysis of files preserved from a 2004 college course.

---

## Origins (1968)

### The Birth of Business Simulations

In the late 1950s and 1960s, computer-based business simulations emerged as a new educational tool. The first business simulation game was created by the American Management Association in 1956, followed by computer-based versions developed by McKinsey & Company in 1957.

By 1968, universities were increasingly interested in simulation-based teaching methods for business courses. It was in this environment that **PROSIM** was created.

### The Original Authors

**Paul S. Greenlaw** and **Michael P. Hottenstein** created PROSIM in 1968 at Penn State University. The simulation was designed to teach production and operations management concepts through hands-on decision-making.

| Author | Contribution |
|--------|--------------|
| **Paul S. Greenlaw** | Original co-author (1968), continued involvement through Windows versions |
| **Michael P. Hottenstein** | Original co-author (1968), Penn State faculty member |

The simulation was originally written in FORTRAN for IBM 700/7000 series mainframes, one of the dominant computing platforms of the era.

### Original Design Philosophy

From the [Learning Games Initiative Research Archive (LGIRA)](https://www.lgira.mesmernet.org/items/show/2717):

> "Players manage the production operations of a firm by making periodic decisions across quality control, plant maintenance, job scheduling, workforce management, and inventory management."

The original PROSIM was designed as a companion to instructional texts, allowing students to apply theoretical concepts in a realistic simulated environment.

---

## Evolution (1969-1996)

### Publication History

| Year | Version | Publisher | Platform |
|------|---------|-----------|----------|
| 1968 | PROSIM (Original) | - | IBM Mainframe (FORTRAN) |
| 1969 | PROSIM | International Textbook Co. | IBM Mainframe |
| 1970s-80s | PROSIM II | Various | Updated mainframes |
| 1996 | PROSIM III for Windows | Irwin Professional Pub | Windows 3.1/95 |

### The Windows Era

By the mid-1990s, personal computers had become ubiquitous in education. The simulation was updated for Windows, with **Chao-Hsien Chu** joining as the third author.

**Chao-Hsien Chu** (1951-2021) was a native of Qiaotou, Taiwan, who earned his PhD from Penn State's Smeal College of Business in 1984. He was one of Hottenstein's graduate students and, as Hottenstein later wrote in a tribute: *"After he graduated we collaborated on the development of PROSIM, a computer based simulation. His computer skills were first rate."*

Chu later became one of the original five faculty members of Penn State's College of Information Sciences and Technology in 1999.

### Widespread Adoption

PROSIM was used in operations management courses at universities including:
- Penn State University
- Wentworth Institute of Technology
- Various other business schools

The simulation taught generations of students about:
- Material Requirements Planning (MRP)
- Inventory management
- Workforce planning
- Cost-benefit analysis
- Demand forecasting

---

## The Lost Software Problem

### Why PROSIM Disappeared

Despite nearly four decades of use, PROSIM effectively disappeared within a few years of the final Windows version. Several factors contributed:

1. **Proprietary Distribution**: The simulation was bundled with textbooks and required an "instructor diskette" to run - it was never sold as standalone software.

2. **Platform Lock-in**: The Windows 3.1/95 version was never updated for modern operating systems.

3. **Physical Media Dependency**: Distribution via 3.5" floppy disks meant copies degraded and became inaccessible as floppy drives disappeared.

4. **Publisher Changes**: Irwin was acquired by McGraw-Hill, and the product line was discontinued.

5. **No Source Release**: The algorithms and source code were never published or open-sourced.

6. **Author Retirements/Deaths**: As the original authors retired or passed away (Dr. Chu in 2021), institutional knowledge was lost.

### What Survives

As of December 2026, no copies of the PROSIM simulation software are known to exist online:
- The simulation executable is not archived
- The instructor diskette (required to run) is unavailable
- No source code was ever published
- The PROSIM manual is not preserved

A 1992 Ohio University thesis, "PROSIM VII: An Enhanced Production Simulation Model" by Louis Cadmon Alexander, does survive. Its text is in `docs/prosim_vii_thesis_1992.txt`. It describes the academic line of PROSIM, which is a different product from the one rebuilt here, so it isn't evidence for our rules.

What remains of the commercial version:
1. The [LGIRA archive entry](https://www.lgira.mesmernet.org/items/show/2717) describing the original 1968 version
2. Amazon listings for out-of-print books
3. Scattered course materials
4. **The reverse-engineered spreadsheet from 2004**

---

## The Reconstruction Project

### The 2004 Reverse-Engineering

In Summer 2004, a student in Wentworth Institute of Technology's MGMT 475 course (Managing the Production Process) reverse-engineered PROSIM. The course, taught by Peter Rourke and using "Operations Management, 7th Edition" by Jay Heizer and Barry Render as the textbook, assigned students to run virtual manufacturing companies using the PROSIM simulation.

Unable to see the simulation's internal algorithms, the student systematically:

1. Tracked all inputs and outputs across multiple simulation weeks
2. Identified patterns in production rates, costs, and efficiency
3. Built a predictive Excel spreadsheet
4. Validated predictions against actual simulation results
5. Achieved approximately **97% accuracy** in predicting simulation outcomes (see the
   Accuracy Analysis note below — Jul 2026 re-scoring found the underlying mechanics
   are exact and the "97%" best matches the game's own cumulative efficiency score)

This spreadsheet, **ProsimTable.xls**, became one of the most detailed surviving records of how PROSIM actually functioned.

#### How the Class Played It

In MGMT475 every student ran their own plant, and students competed against each other rather than working in teams. Whoever finished in first place won a prize. The prize was the instructor's idea and not part of the game. *(Source: the project owner's recollection, December 2026.)*

The instructor's slides (`475ProSim.ppt`, dated Summer 2003) agree with this. Each student had a company number and emailed in their own `DECS` file. The instructor ran the simulation for that company and emailed back the `REPT` file. The slides mention configuring the software for a number of "teams", but the class used one company per student. Students were ranked by efficiency, the main score on the report.

#### Evidence of Iterative Development

The preserved files show the spreadsheet evolved over multiple weeks:

| Version | Date | Size | Features |
|---------|------|------|----------|
| ProsimTable(Week3).xls | Jun 5, 2004 | 133 KB | Basic production tracking |
| ProsimTable.xls (final) | Jul 13, 2004 | 179 KB | Full model with 5th station, forecasting, training lookup |

Features added between versions include:
- 5th assembly station tracking
- Advanced demand forecasting (EWMA)
- Operator training lookup tables
- Consecutive scheduling tracking ("days w/o" / "days with")
- Raw material carrying cost calculations
- Cumulative tracking across weeks

The final spreadsheet also referenced data from classmates (Andy, Shorty), suggesting collaborative validation of the model against multiple companies' game data.

#### Accuracy Analysis

> **Corrected Jul 2026 per Discoveries #17 and #19**: this section's "97% verified"
> framing has been sharpened by the project's first quantitative re-scoring against
> actual game results. Forward *forecast* accuracy (what the spreadsheet predicted
> before seeing the outcome) was 89% per-operator / 93% on net output — the error
> came from coarse efficiency estimates, not wrong mechanics. Separately, the
> production *identity* itself (`gross = productive_hours × rate × efficiency`)
> reproduces game output exactly (100%) when given correct inputs. The remembered
> "97%" is best explained as the cumulative in-game efficiency score (0.949 at the
> last saved snapshot, trending toward ~0.97 in later weeks), not a literal
> forecast-accuracy metric — see `docs/key_discoveries.md` #17. The reject-rate row
> below is also corrected: 17.8% was `rejects / net_output`; the quality-budget-driven
> rate the spreadsheet models is 15.14% of GROSS output at $750 (Discovery #19).

| Metric | Predicted | Actual | Match |
|--------|-----------|--------|-------|
| Standard production rates (X'=60, Y'=50, Z'=40) | ✓ | ✓ | Exact |
| Reject rate (of gross output) | ~15% | 15.14% | Exact (corrected Jul 2026; the ~17-18%/17.8% pair previously shown here was the same data on a NET-output basis) |
| Inventory flow calculations | ✓ | ✓ | Exact |
| Cost category breakdowns | ✓ | ✓ | Exact |

**Sources of the remaining forecast variance (89-93%, not mechanics error):**
1. **Machine repairs** - Random events ($400 in some weeks, $0 in others)
2. **Operator efficiency curves** - Untrained workers showed variable productive hours
3. **Rounding differences** - Simulation used different decimal precision
4. **Demand randomness** - Forecasts had inherent uncertainty (σ=100-300)

### Why Reconstruct PROSIM?

**Educational Value**: PROSIM taught fundamental operations management concepts that remain relevant today. A modern reconstruction makes this educational tool accessible to new generations.

**Historical Preservation**: As one of the earliest computer-based business simulations (1968), PROSIM represents an important milestone in the history of educational technology.

**Open Access**: The original simulation was proprietary and required instructor involvement. An open-source reconstruction allows self-paced learning.

**Technical Challenge**: Reconstructing a simulation from limited evidence (output files, spreadsheets, course materials) is an interesting reverse-engineering challenge.

### Reconstruction Approach

This project uses a **clean-room reconstruction** methodology:

1. **No Original Code**: The reconstruction is based purely on observed behavior, not any original source code (which was never available).

2. **Evidence-Based**: All game mechanics are derived from preserved DECS/REPT files, the reverse-engineered spreadsheet, and course materials.

3. **Documented Uncertainty**: Parameters that couldn't be definitively determined are clearly marked as "estimated" and made configurable.

4. **Modern Technology**: The reconstruction uses modern Python with type hints, Pydantic models, and comprehensive testing.

### How the Reconstruction Went

| When | What happened |
|------|---------------|
| December 2025 | The engine, the command line game, the first website and these docs. The `.xtc` saved games were decoded in part |
| July 2026 | The first replay of real decisions against a real report. It showed which rules were wrong (Discovery #19) |
| December 2026 | Rules, prices and score follow the 2004 evidence. Companies 12, 13 and 14 play from `week1.txt` to their week 2 reports with every cost line within $1, raw materials within 0.5% (`tests/test_week2_replays.py`) |
| December 2026 | A new website: a class with a teacher, or one player against computer rivals, on a pixel-art floor or in the Classic view |

What was found along the way is in [key_discoveries.md](key_discoveries.md), and what changed in the program is in the [changelog](../CHANGELOG.md).

Still to do: offer the project to the Internet Archive, ask LGIRA whether they want the materials, and make release packages.

---

## Honoring the Original Authors

### Paul S. Greenlaw

Original co-author of PROSIM in 1968. Continued involvement through subsequent versions. His work in educational simulation contributed to the field of experiential learning in business education.

### Michael P. Hottenstein

Original co-author of PROSIM in 1968. Penn State faculty member who continued as author through PROSIM III. Maintained the simulation through multiple decades and platform transitions.

### Chao-Hsien Chu (1951-2021)

Added as co-author for the Windows version. Born in Qiaotou, Taiwan, he earned his PhD from Penn State's Smeal College of Business in 1984. He became one of the founding faculty members of Penn State's College of Information Sciences and Technology.

Dr. Chu passed away on January 15, 2021. His contributions to PROSIM and information sciences education are remembered by colleagues and students.

---

## Archive Resources

### Learning Games Initiative Research Archive (LGIRA)

The [LGIRA](https://www.lgira.mesmernet.org/) maintains a catalog entry for the original 1968 PROSIM:

**URL**: [https://www.lgira.mesmernet.org/items/show/2717](https://www.lgira.mesmernet.org/items/show/2717)

This entry documents the original publication, platform (IBM mainframes), and authors.

### Original Publications

| Title | Year | ISBN | Status |
|-------|------|------|--------|
| PROSIM: A Production Management Simulation | 1969 | 978-0700222247 | Out of print |
| PROSIM III for Windows | 1996 | 978-0256214352 | Out of print |

Amazon listings exist but no sellers typically have copies available.

### Preserved Materials in This Project

The `archive/` directory contains preserved materials from actual PROSIM gameplay:

| File | What it is | Came from |
|------|------------|-----------|
| `data/DECS12.txt` | Decisions, company 12, week 1 | Not certain. Company 12 was Andy's |
| `data/DECS14_Aroot.DAT` | Decisions, company 14, week 1 | Project owner |
| `data/DECS14.DAT` | Decisions, company 14, week 2 | Project owner |
| `data/DECS14_week3.DAT` | Decisions, company 14, week 3 | Project owner |
| `data/REPT12.DAT` | Report, company 12 (Andy), week 2 | Instructor |
| `data/REPT13.DAT` | Report, company 13 (Shorty), week 2 | Instructor |
| `data/REPT14.DAT` | Report, company 14 (Nelson), week 2 | Instructor |
| `data/week1.txt` | Printed report for week 1, the week before all three | Original game |
| `data/prosim.xtc`, `data/prosim1.xtc` | Saved games, weeks 9 and 13 | Original game, given by the instructor in 2005 |
| `docs/475ProSim.ppt` | Course introduction | Instructor |
| `docs/ProSim_intro.ppt` | Simulation mechanics | Instructor |
| `docs/prosim_forecasting.htm` | Forecasting lab, based on chapter 4 of the PROSIM book | Not recorded |
| `spreadsheets/ProsimTable.xls` | Reverse-engineered model, with two earlier versions beside it | Project owner |
| `spreadsheets/Nelson.xls` | Data file that `ProsimTable.xls` links to | Rebuilt in December 2025, the original is lost |
| `spreadsheets/Prosim spreadsheet.xls` | Earlier calculations, May 2004 | Not recorded |
| `spreadsheets/Prosim Template.xls` | Planning template | Not recorded |

The project owner has more files from 2004 that aren't in this repository. They include the tabs of `ProsimTable.xls` as CSV (`ProsimTable CVS Export/`), more decision and report files (`A/`), and `report.doc`, the printed version of `REPT14.DAT`.

---

## Contributing to Preservation

### Help Us Find More PROSIM Data

**Did you play PROSIM in college?** We're seeking:

- **DECS/REPT Files**: Any decision or report files from gameplay
- **Original Textbook**: "PROSIM: A Production Management Simulation"
- **Documentation**: Manuals, instructor guides, or course materials
- **Screenshots**: Images of the original software
- **Memories**: Descriptions of how the game worked

Even a single DECS/REPT pair would be valuable for validation.

### Contact

If you have any PROSIM materials or information:
- Open an issue on the [GitHub repository](https://github.com/dewittn/prosim-reconstruction)
- The LGIRA may also be interested in supplementary materials

### Preservation Partners

Consider contributing to:
- [Internet Archive](https://archive.org) - General software preservation
- [Learning Games Initiative Research Archive](https://www.lgira.mesmernet.org/) - Educational game history
- [Computer History Museum](https://computerhistory.org) - Computing history

---

## Timeline

| Year | Event |
|------|-------|
| 1956 | First business simulation game (AMA) |
| 1957 | First computer-based business game (McKinsey) |
| 1968 | **PROSIM created** by Greenlaw & Hottenstein |
| 1969 | First published textbook version |
| 1970s-80s | PROSIM II widely used in business schools |
| 1996 | PROSIM III for Windows released |
| 2004 | Reverse-engineered spreadsheet created |
| 2021 | Dr. Chao-Hsien Chu passes away |
| 2025 | This reconstruction begins |
| 2026 | The original's rules, prices and score are matched, and the website is rebuilt for a class |

---

## Acknowledgments

This reconstruction project acknowledges:

- **Paul S. Greenlaw**, **Michael P. Hottenstein**, and **Chao-Hsien Chu** for creating and maintaining PROSIM
- The LGIRA for preserving information about the original simulation
- **Wentworth Institute of Technology** where the 2004 reverse-engineering was performed
- **Peter Rourke** who taught MGMT 475 in Summer 2004
- All the students and instructors who used PROSIM over nearly four decades

---

## References & Sources

### Confirmed PROSIM References

| Source | URL | Information |
|--------|-----|-------------|
| **LGIRA Archive** | [lgira.mesmernet.org/items/show/2717](https://www.lgira.mesmernet.org/items/show/2717) | Original 1968 PROSIM catalog entry |
| **Amazon (1969 edition)** | [amazon.com/dp/0700222243](https://www.amazon.com/PROSIM-Production-Management-Paul-Greenlaw/dp/0700222243) | Original Greenlaw & Hottenstein textbook |
| **Amazon (1996 Windows)** | [amazon.com/dp/0256214360](https://www.amazon.com/Prosim-Windows-Production-Management-Simulation/dp/0256214360) | Windows version with Chu |
| **Penn State News** | [psu.edu/news/.../chao-hsien-chu...](https://www.psu.edu/news/information-sciences-and-technology/story/chao-hsien-chu-one-ists-original-five-faculty-members-has) | Obituary for Dr. Chao-Hsien Chu |
| **Chu Memorial** | [kochfuneralhome.com/.../Chao-Hsien-Chu](https://kochfuneralhome.com/tribute/details/2338/Chao-Hsien-Chu/condolences.html) | Hottenstein's tribute mentioning PROSIM collaboration |

### Inaccessible/Lost Resources

| Resource | Status (as of December 2025) |
|----------|------------------------------|
| PROSIM simulation executable | Not found online |
| Instructor diskette | Not found |
| PROSIM manual / Appendix A | Not found |

### Related But Different Products

Several other products share the "PROSIM" name but are unrelated to this educational simulation:

- **Fives ProSim** (prosim.net) - Chemical process simulation software
- **ProSim Training Solutions** (prosim-ar.com) - Flight simulator software
- **KBSI ProSim** - Business process workflow simulation

---

*"Those who cannot remember the past are condemned to repeat it." - George Santayana*

*But in this case, we're trying to make sure you CAN repeat it - for educational purposes.*

---

*This documentation is part of the PROSIM Reconstruction Project. For technical details, see [algorithms.md](algorithms.md).*
