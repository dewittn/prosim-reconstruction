# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- The plant runs by the original 1996 rules and prices: recipes, hiring by number, training while working, no-shows, 20 to 60 hours on a machine, setup, ordering, bought parts, storage and late products (Discoveries #20 to #23, #27, #28)
- Productive hours are the hours a machine really ran. Missing material cuts the hours of every machine that needs it, and nothing is made without material (Discovery #29)
- The estimate of what customers will order is redrawn every week and closes in on the real order as the truck approaches. The truck takes the real order, which stays hidden until then (Discovery #30)
- Companies are scored by efficiency: the standard cost of the good products they made, divided by what they spent, for the week and since week 1 (Discovery #25)
- A new game starts from the original week 1, so the first plan is for week 2
- Games saved before this version aren't supported: their running scores were kept by the old rule
- Decision and report files are read and written with the company first and the week second (Discovery #26). In decision files, a training flag of 1 means train
- Luck depends only on the game's seed, so a saved game plays out the same after it is loaded
- Computer rivals plan with the same rules, prices and checks as students, and from their own reports. They now play each week along with the student
- The game manual and help page list the rules and prices, without playing advice. The checks on a plan no longer give any
- Rivals know the last week of the game and order nothing that would arrive too late
- The reject rate comes only from the quality budget. The separate `reject_rate` setting did nothing and is gone

### Added
- Any worker can go on any machine, new hires included, on the command line and on the web
- The web and the command line list a game's companies by efficiency since week 1

### Fixed
- Web pages load with the current version of Starlette
- A refused plan on the web comes back as it was typed
- Budgets and orders on the command line refuse negative numbers and text, and ask again
- A game on the command line ends after its last week
- `prosim process` saves the week before it shows the report, and no longer waits for Enter
- The shipping week was announced a week late on the web
- Rivals keep playing in games longer than 16 weeks
- Rivals plan for the same truck the engine sends when the shipping frequency in the settings isn't 4
- A student's week and the rivals' weeks are saved together, or not at all

### Removed
- The `--lang` option, which changed nothing. The game is in English

### Added earlier
- Initial project structure
- Implementation plan document
- Archive of original course materials
  - DECS/REPT data files from 2004 coursework
  - Reverse-engineered spreadsheets
  - Course presentations and documentation
  - Historical case study

### Documentation
- README with project overview
- Implementation plan with detailed roadmap
- MIT License

## [0.1.0] - TBD

### Planned
- Data models for game state
- DECS file parser
- REPT file parser
- Core simulation engine
- CLI interface

---

## Version History Context

This project reconstructs PROSIM, which had its own version history:

| Version | Year | Platform |
|---------|------|----------|
| PROSIM (Original) | 1968 | IBM Mainframe |
| PROSIM | 1969 | IBM Mainframe |
| PROSIM III | 1996 | Windows 3.1/95 |

This reconstruction (2025) aims to preserve and modernize the simulation for educational use.
