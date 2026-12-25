# PROSIM - Production Management Simulation

> **A modern open-source reconstruction of the classic PROSIM business simulation game (1968-1996)**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Status: In Development](https://img.shields.io/badge/Status-In%20Development-orange)]()

## What is PROSIM?

**PROSIM** (Production Simulation) is a computer-based business simulation game that teaches production and operations management. Originally developed in **1968** by **Paul S. Greenlaw** and **Michael P. Hottenstein** at Penn State University, it was one of the pioneering educational simulations of its era.

The simulation was later updated and published as **"PROSIM: A Production Management Simulation"** with **Chao-Hsien Chu** joining as co-author for the Windows version (1996). The accompanying textbook was published by Prentice Hall.

### The Original Software

- **PROSIM (1968)** - IBM mainframe version written in FORTRAN
- **PROSIM II** - Updated mainframe version
- **PROSIM III for Windows (1996)** - Final commercial release by Chu, Hottenstein, and Greenlaw

The simulation was used in Operations Management courses at universities including Penn State, Wentworth Institute of Technology, and others throughout the 1970s-2000s. Players manage a manufacturing company producing three products (X, Y, Z), making weekly decisions about:

- **Production scheduling** - Assigning operators to machines
- **Inventory management** - Ordering raw materials and parts
- **Workforce planning** - Hiring, training, and scheduling workers
- **Budget allocation** - Quality control, maintenance, and other overhead
- **Demand forecasting** - Predicting customer orders

### Why This Reconstruction?

The original PROSIM software is now **abandonware** - no copies are known to exist online, and the original authors have either retired or passed away (Dr. Chu passed in 2021). This project aims to:

1. **Preserve** the educational value of this classic simulation
2. **Reconstruct** the game mechanics through forensic analysis
3. **Modernize** the interface while maintaining authenticity
4. **Open-source** the simulation for future educational use

## Project Status

🚧 **Under Development** - See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for roadmap.

This reconstruction is based on:

- Reverse-engineered spreadsheets achieving ~97% prediction accuracy
- Preserved DECS (decision) and REPT (report) files from actual gameplay
- Course materials, presentations, and textbook references
- Forensic analysis of game mechanics through input/output correlation

## Historical Timeline

| Year          | Event                                                                             |
| ------------- | --------------------------------------------------------------------------------- |
| **1968**      | Original PROSIM created by Greenlaw & Hottenstein (Penn State, IBM FORTRAN)       |
| **1970s-80s** | PROSIM II developed and widely used in business schools                           |
| **1996**      | PROSIM III for Windows released (Chu, Hottenstein, Greenlaw)                      |
| **1996**      | _"PROSIM: A Production Management Simulation"_ textbook published (Prentice Hall) |
| **2000s**     | Still in use at various universities                                              |
| **2021**      | Dr. Chao-Hsien Chu passes away                                                    |
| **2025**      | This reconstruction project initiated                                             |

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/prosim-reconstruction.git
cd prosim-reconstruction

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -e .
```

## Usage

### In the browser

```bash
pip install -e ".[web]"
uvicorn web.app:app
```

Then open http://localhost:8000. There are two ways to play:

- **Start a class.** A teacher names the class, picks 12, 16, 20 or 24 weeks and pastes the students' names. Every student gets their own plant and a private link to it, and the teacher gets a link to a page with all of them. Each week the students send their plans, the teacher runs the week for everyone, checks the results and sends them back. The teacher also sets the class rules: when plans are due, who sees the standings, what a missing plan does, whether the week runs by itself, whether students see forecasts, whether they are told how fast each worker is, and whether they use the floor, Classic or both.
- **Play alone** against one to three computer rivals, for 8 or 16 weeks. A new game offers to show you around: Lou, the foreman, sets up week 1 with you, plays it and reads its report with you, down to working out how fast one worker is. You can step back to anything you missed. It takes about five minutes and can be left at any time. Your game starts at week 2 either way. Pressing the button runs the week, plays it on the floor and opens the report.

A plant can be run in two ways, with a switch between them on every page. Both edit the same plan:

- **Floor** is a picture of the factory. Click a worker, a machine or a room to set that part of the plan. Drag a worker to another machine and the two trade places, and hire people at the gate. Each worker has a file for your own estimate of their pace and a note, and the truck shows how full it should be if the plan goes as you expect. When results arrive, the week plays from Monday to Friday, and a full report follows.
- **Classic** is the 1996 original's way: a decision sheet, the printed report and the standings, with numbers only. The report follows the original's layout. No picture of the original's decision screen is left, so the sheet is a reconstruction.

When the last week's results are in, the game is over and nothing in it can be changed. Every link keeps working. On the floor, a plant opens on "How it went", with the podium, the final place, every truck and every report, and in Classic on the final standings. The teacher can put the first three places on the big screen, on a podium with fireworks, look back at any week, download the results as a file for a spreadsheet, and start a new class. A solo player can play again with the same rivals.

The floor needs JavaScript. Without it, a plant opens in Classic. A device set to less motion skips the animations and opens the report at once.

The rules and prices are at `/rules`, open to anyone and linked from the front page and from every plant. The same guided week 1 can be practised from there, at `/week-1`, without a game. Nothing of it is kept.

There are no accounts. Whoever has a link can open what it leads to, so keep it: it's the only way back. See the [Deployment Guide](docs/deployment.md) for running it for a class.

### On the command line

```bash
# Start a new game
prosim new --name "My Company"

# Start with specific random seed (for reproducibility)
prosim new --name "My Company" --seed 42

# Load a saved game
prosim load 1              # Load from slot 1
prosim load --autosave     # Load from autosave

# List saved games
prosim saves

# Process a DECS file (batch mode)
prosim process --decs input.DAT --slot 1

# Show information about PROSIM
prosim info
```

## Documentation

- [Game Manual](docs/game_manual.md) - How to play, rules and prices, CLI reference. The website has its own rules page at `/rules`
- [Deployment Guide](docs/deployment.md) - Running the website, backups, finding a lost teacher link
- [Technical Documentation](docs/algorithms.md) - Algorithms, API reference, configuration
- [Calibration Report](docs/calibration_report.md) - Parameter verification and accuracy analysis
- [History & Preservation](docs/history.md) - The story of PROSIM, the 2004 reverse-engineering, and this reconstruction
- [Verification Guide](docs/verification_guide.md) - How to independently verify game mechanics
- [Implementation Plan](IMPLEMENTATION_PLAN.md) - Development roadmap and progress
- [Contributing](CONTRIBUTING.md) - How to contribute to the project

## 📢 Seeking PROSIM Data Files

**Did you play PROSIM in college?** We're looking for DECS (decision) and REPT (report) files from anyone who used PROSIM in courses or training programs. These files help us verify the accuracy of our reconstructed simulation.

**What we're looking for:**

- `DECS*.DAT` files (decision inputs)
- `REPT*.DAT` files (simulation reports)
- **State/save files** - We've **successfully decoded the `.XTC` file format** as PROSIM game state files! These contain hidden operator statistics (efficiency, proficiency) and weekly snapshots. If you have any `*.XTC` files, they would be extremely valuable for calibration!
- The original textbook: _"PROSIM: A Production Management Simulation"_
- Any documentation, manuals, or course materials
- Screenshots or printouts from the original software
- Memories of how the game worked!

**Important note about file usefulness:**

PROSIM is path-dependent - each week's output depends on all previous decisions. A REPT file from week 8 reflects 7 weeks of prior choices (training, inventory, hiring, etc.). This means:

- **Most valuable:** Complete game sequences (every week's DECS and REPT file, week 1 through week 24) from a single playthrough. The number in a file's name is the company, not the week
- **Very useful:** Week 1 REPT files (show initial state before player decisions)
- **Still helpful:** Partial sequences, even just 2-3 consecutive weeks
- **Limited use:** Isolated late-game files without preceding weeks

If you have any of these from the 1970s-2000s era, please [open an issue](https://github.com/yourusername/prosim-reconstruction/issues) or contact us.

### Keywords for Fellow Searchers

If you found this page searching for any of these terms, you're in the right place:

> PROSIM simulation, PROSIM III, PROSIM for Windows, Greenlaw Hottenstein simulation,
> Chao-Hsien Chu PROSIM, Penn State production simulation, production management simulation game,
> PROSIM Prentice Hall, PROSIM business simulation, PROSIM operations management,
> DECS DAT file, REPT DAT file, PROSIM course, Wentworth Institute of Technology PROSIM

## Contributing

Contributions are welcome! This project has a preservation mission, so we especially appreciate:

- **DECS/REPT Files** - Help validate our simulation accuracy (see above)
- **Historical Information** - Documentation about the original PROSIM
- **Testing** - Validation against any original PROSIM materials you may have
- **Code Contributions** - Help build the reconstruction

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Technical Details

### Simulation Mechanics (Discovered Through Forensic Analysis)

The reconstruction is based on detailed analysis of preserved game files. Key findings include:

- **Production rates**: Parts (60/50/40 per hour), Assembly (40/30/20 per hour)
- **Quality budget impact**: Higher quality budget reduces reject rate (15.14% at $750)
- **Workers**: 28 numbered people, the same in every company; training raises a worker's pace while they keep working
- **Score**: Efficiency is the standard cost of the good products made, divided by what the company spent
- **Demand**: The estimate is redrawn every week and closes in on the real order as the truck approaches (Discovery #30)
- **Cost structures**: Labor ($10/hr), overtime (1.5x), various overhead categories

For complete technical details, see the [Technical Documentation](docs/algorithms.md).

### File Formats

- **DECS files**: Weekly decision inputs (operator assignments, orders, budgets)
- **REPT files**: Simulation output reports (costs, production, inventory, performance)
- **XTC files**: Game state save files containing:
  - Hidden operator attributes (base efficiency 64-103%, proficiency 55-68%)
  - Weekly state snapshots appended as game progresses
  - The week number (header byte 9)
  - Evidence of "expert" operators who exceed 100% efficiency

## Acknowledgments

### Original Authors

- **Paul S. Greenlaw** - Original co-author (1968), Penn State University
- **Michael P. Hottenstein** - Original co-author (1968), Penn State University
- **Chao-Hsien Chu** (1951-2021) - Co-author of Windows version (1996), Penn State University

### Reconstruction

- **Nelson DeWitt** - Reverse engineering (2004), reconstruction (2025)

### Preservation Resources

- [Learning Games Initiative Research Archive (LGIRA)](https://www.lgira.mesmernet.org/items/show/2717) - Archive entry for PROSIM

## Related Projects & Resources

- [LGIRA](https://www.lgira.mesmernet.org/) - Learning Games Initiative Research Archive
- [Computer Simulation Archive](https://www.simulationarchive.org/) - General simulation preservation

**Note:** There are several unrelated products that share the "PROSIM" name:

- Fives ProSim (prosim.net) - Chemical process simulation
- ProSim Aviation (prosim-ar.com) - Flight simulator software
- KBSI ProSim - Business process workflow simulation

This project reconstructs the _educational production management simulation_, not any of the above.

## License

MIT License - See [LICENSE](LICENSE) for details.

This is a **clean-room reconstruction** based on observed behavior of the original software, not a copy or derivative of the original source code.

---

<p align="center">
<i>"Those who cannot remember the past are condemned to repeat it."</i><br>
But in this case, we're trying to make sure you <b>can</b> repeat it — for educational purposes.
</p>

<p align="center">
<b>Help preserve educational software history!</b><br>
⭐ Star this repo | 🔀 Fork and contribute | 📢 Share with former classmates
</p>
