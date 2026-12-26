# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- Nothing about a finished game can be changed: not its plans, class rules, company names or worker files. A teacher can still replace a student's link
- The last report leaves out the orders that would arrive after the game, on the web and in the terminal
- A plant has two views of the same plan, the floor and Classic, and a switch between them on every page. Classic's pages look and work like the 1996 original: the decision sheet with its boxes in the original order, the printed report, and the standings, each on its own tab. A sheet starts from the last plan as it stood, with nothing ordered. Any whole number can be written in as a worker
- A plan with mistakes shows all of them at once, each beside its box, and going back or reloading works as usual
- Reports have the exact columns of the original, on the web and in the terminal. The finished week 1 equals `week1.txt` line for line (Discovery #31). A report prints on its own, on A4 or Letter paper
- The website has a new front page with two choices, start a class or play alone. It lists nobody's games
- A plant is opened by its private link. Its page, plan form and reports all sit under that link
- Standings show place, company, efficiency, and the places and points won or lost since last week, with a chart by week. Companies that are level share a place
- The website no longer shows how fast a worker really is. The reports show what each one made
- Web games are kept in a new file, `data/classes.db`. Games saved in `data/prosim.db` are not carried over, and that file is left alone
- The plant runs by the original 1996 rules and prices: recipes, hiring by number, training while working, no-shows, 20 to 60 hours on a machine, setup, ordering, bought parts, storage and late products (Discoveries #20 to #23, #27, #28)
- Productive hours are the hours a machine really ran. Missing material cuts the hours of every machine that needs it, and nothing is made without material (Discovery #29)
- The estimate of what customers will order is redrawn every week and closes in on the real order as the truck approaches. The truck takes the real order, which stays hidden until then (Discovery #30)
- Companies are scored by efficiency: the standard cost of the good products they made, divided by what they spent, for the week and since week 1 (Discovery #25)
- A new game starts from the original week 1, so the first plan is for week 2
- Games saved before this version aren't supported: their running scores were kept by the old rule
- Decision and report files are read and written with the company first and the week second (Discovery #26). In decision files, a training flag of 1 means train
- Luck depends only on the game's seed, so a saved game plays out the same after it is loaded
- Computer rivals plan with the same rules, prices and checks as students, and from their own reports. They now play each week along with the student
- The game manual and the website list the rules and prices, without playing advice. The checks on a plan no longer give any
- Rivals know the last week of the game and order nothing that would arrive too late
- The reject rate comes only from the quality budget. The separate `reject_rate` setting did nothing and is gone
- The settings `PROSIM_SECRET_KEY` and `PROSIM_HOST` did nothing and are gone. `PROSIM_PORT` only picks the port Docker opens on your computer

### Added
- The website can be played in Spanish, in both views and on the teacher's pages. The Spanish hasn't been read through by a fluent speaker yet. Anyone can add a language: it is one file in `web/languages/`, and [CONTRIBUTING.md](CONTRIBUTING.md#translations) explains how. The fonts have the letters of most European languages that use the Latin alphabet, such as Polish, Romanian and Turkish. A class has a language, each student can pick their own, and a class saved by the version before keeps everything and stays in English. `scripts/check.py` has a tenth check, for the language files
- A guide to week 1, for a new solo game. Lou, the foreman, sets the original week 1 up with the player on the floor, plays it and reads the real report with them: what was made, what it cost, what is in stock and what is on order. The player then works out one worker's pace and writes it in that worker's file. What the player writes in the workers' files is the only thing the game takes over. It can be left at any time and picked up on another device, and the game is the same without it. The rules page has it as practice, where nothing is kept
- An end to the game. On the floor, a finished plant opens on "How it went": the place, the efficiency by week, every truck and its fine, and a key for each week's report. Classic opens on the final standings. Both say which weeks were run without the student's plan
- A podium at the end of the game. A crane lowers third, second and first place onto their steps, then come night and fireworks. It opens "How it went", in a class and in a solo game, and the teacher can put the winners on the big screen. It follows the class rule on names: if students see only their own place, "How it went" has no podium, and the big screen asks the teacher first. On a device set to less motion it appears finished
- A finished class's teacher can download the results as a CSV file, look back at any week, and start a new class
- Play again, for a solo game: a new game with the same company, rivals and length, new luck and its own link
- The floor: a picture of the factory that runs the plant. Every box of the Classic sheet can be set from it. Workers trade places by dragging, by touch or with the keyboard, and are hired and laid off at the gate
- Worker files: a name and a face for each of the 28 workers, their last three weeks, the student's own estimate of their pace and a note
- A forecast of how full the next truck will be, what the plan costs and what will run out. It uses only the student's own estimates
- When results arrive, the week plays on the floor from Monday to Friday, once, and can be watched again. Nothing plays on a device set to less motion
- A full report in the game's look, with every figure of the printed one, what happened that week, what was expected, and costs beside the week before or since week 1
- Three more class rules: whether students see forecasts, whether they are told each worker's pace, and whether they use the floor, Classic or both
- A rules page at `/rules`, open to anyone and linked from the front page and every plant. Every price and rate on it comes from the game's settings. It also shows how to work out a worker's pace from a report
- A class plays each week together. Students send their plans and can take them back until the week is run. The teacher sees who is in, runs the week for everyone, checks the results, can undo the run, and sends each student their own report. The next week opens at the same moment
- When plans are missing, the teacher chooses whether those plants repeat the week before or stand idle. The student's report says so, and work they had started is offered as a start for the next plan
- Class rules: when plans are due, who sees the standings, what a missing plan does, and whether the week runs by itself at the due time
- A plan saves itself while it is filled in, in a class and in a solo game. An older window never overwrites newer work
- The website refuses a form that is far too long, and says so in plain words
- Classes: a teacher pastes a list of names, and every student gets their own plant and private link. A link can be copied, or replaced so that the old one stops working
- Solo games of 8 or 16 weeks against one to three computer rivals
- `python -m web.links` finds a lost teacher link
- The checks cover scripts, styles and templates too, and play through the website in a real browser
- Any worker can go on any machine, new hires included, on the command line and on the web
- The web and the command line list a game's companies by efficiency since week 1

### Fixed
- `prosim load --file` and `prosim process --state` open the file they are given. The first opened save slot 1 instead, and the second started a new game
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
- The public list of games, and deleting games from it
- The old teacher page, with its rivals list and automatic weeks
- Everything the website loaded from other hosts, web fonts included
- The three old looks and the switch between them, the help page and the old page layout. Addresses from the old site lead to the front page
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
