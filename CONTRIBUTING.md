# Contributing to PROSIM Reconstruction

Thank you for your interest in contributing to the PROSIM Reconstruction Project! This document provides guidelines for contributing.

## Table of Contents

1. [Ways to Contribute](#ways-to-contribute)
2. [Development Setup](#development-setup)
3. [Code Guidelines](#code-guidelines)
4. [Translations](#translations)
5. [Reporting Issues](#reporting-issues)
6. [Submitting Changes](#submitting-changes)
7. [Historical Data Contributions](#historical-data-contributions)

---

## Ways to Contribute

### Code Contributions
- Bug fixes
- New features
- Performance improvements
- Documentation improvements

### Non-Code Contributions
- **Translations**: Add a language or correct one, see [Translations](#translations)
- **DECS/REPT Files**: Historical simulation data for validation
- **Documentation**: Improve guides, fix typos, add examples
- **Testing**: Report bugs, test on different platforms
- **Historical Information**: Documentation about the original PROSIM

---

## Development Setup

### Prerequisites

- Python 3.11 or higher
- Git
- [uv](https://docs.astral.sh/uv/)
- [Bun](https://bun.com) 1.5 or later, for the checks on scripts and styles
- Chromium for the browser tests, installed below

### Installation

```bash
# Clone the repository
git clone https://github.com/dewittn/prosim-reconstruction.git
cd prosim-reconstruction

# Install the browser for the browser tests, once
uv run playwright install --only-shell chromium

# Install everything else and run the checks
uv run scripts/check.py
```

### Development Tools

```bash
# Run every check: lint, format, types, comments, tests, browser tests, and the checks on scripts, styles and language files
uv run scripts/check.py

# Fix formatting and import order
uv run ruff format prosim web tests scripts
uv run ruff check --fix prosim web tests scripts
bun lint --no-script --fix web/static/js tests/js
bun fmt --no-script web/static/js tests/js web/static/css

# Run only the browser tests
uv run pytest --no-cov tests/browser

# Run tests with coverage
uv run pytest
```

---

## Code Guidelines

### Python Style

- **Python Version**: 3.11+
- **Type Hints**: Required for all public functions
- **Comments and docstrings**: None in the code, styles or templates, except docstrings on CLI commands. Quirks and evidence go in `docs/`
- **Website text**: Mark it for translation, as the code around it does (`web/saying.py`), then run `uv run scripts/languages.py update`
- **Formatting**: `ruff format`
- **Linting**: Ruff with project configuration
- **Testing**: Pytest with 80%+ coverage target

### Example Function

```python
def calculate_production(
    scheduled_hours: float,
    efficiency: float,
    production_rate: float,
) -> float:
    if not 0.0 <= efficiency <= 1.0:
        raise ValueError(f"Efficiency must be between 0 and 1, got {efficiency}")

    productive_hours = scheduled_hours * efficiency
    return productive_hours * production_rate
```

### Commit Messages

Follow conventional commits format:

```
type: short description

Longer description if needed.

Fixes #123
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation only
- `style`: Formatting, no code change
- `refactor`: Code restructuring
- `test`: Adding tests
- `chore`: Maintenance tasks

### Branch Naming

- `feature/description` - New features
- `fix/description` - Bug fixes
- `docs/description` - Documentation
- `refactor/description` - Code restructuring

---

## Translations

You can add a language, or correct one, without writing code. Each language is one text file in `web/languages/`.

The Spanish hasn't been read through by a fluent speaker yet. Corrections are welcome, even a single word. The Spanish words chosen for the game's terms are listed at the top of `web/languages/es.po`.

### Start a file

1. Get the project, as in [Installation](#installation). You only need Git and uv for this.
2. Copy `web/languages/template.pot`, which holds every text in English.
3. Name the copy after the [code of your language](https://en.wikipedia.org/wiki/List_of_ISO_639_language_codes), with `.po` at the end: `fr.po` for French, `pt_BR.po` for Brazilian Portuguese. Keep it in the same folder.
4. Run `uv run scripts/languages.py update`. It gives each count as many forms as your language has. If that isn't two, it tells you which numbers each form is for.

[Poedit](https://poedit.net) is a free program for these files. Open your copy in it, or any plain text editor. In Poedit, texts you mark "Needs work" stay in English in the game.

Translate as much as you like. Whatever is missing shows in English, and the game still works.

### What to watch for

- **Names in braces**, such as `{week}` or `{name}`, are filled in by the game. Keep them exactly as they are, but put them wherever your sentence needs them. The same goes for tags such as `<b>`.
- **Notes** say where a text is shown, or what a name in braces stands for. In a plain text editor they're the lines that start with `#.`. If a text still puzzles you, [ask](https://github.com/dewittn/prosim-reconstruction/issues). The notes are kept in `web/languages/notes.toml`, and you can add one there.
- **A context** tells two uses of one English word apart. "worker" with the context "changed on a machine" is one item in a list of changes.
- **Plurals** have a box for each form your language uses. Fill in all of them, even if they're the same. A count with an empty form stays in English.
- **Capitals**: when a sentence starts with a name in braces, the game gives it its capital.
- **Labels on the printed report** have a note such as "Room for 20 letters and spaces". Shorten the word if it doesn't fit, because the columns can't move.
- **Signs on the factory floor** are small. Keep "Storeroom", "Parts shelf", "Office", "Gate", "Truck", "Empty", "off" and "fix" about as short as the English.
- **Never translated**: PROSIM, the workers' names, and the products and parts (X, Y, Z, X', Y', Z'). Numbers stay as they are: 1,234.5.

### Words of the game

Pick one word for each of these and use it everywhere.

| English | What it means |
|---|---|
| plant | A player's factory |
| plan | A player's decisions for one week |
| raw material | What parts are made from |
| part (X', Y', Z') | Made on the four parts machines, or bought |
| product (X, Y, Z) | Put together from parts on the five assembly machines, and sold |
| regular order, rush order | Raw material that takes three weeks to arrive, or one week at a higher cost |
| rejects | Pieces that came out bad and are lost |
| quality checks | Money spent to have fewer rejects |
| machine upkeep | Money spent on maintaining the machines |
| changing over, set-up | Hours lost when a machine starts on another product |
| overtime | Hours above 40, which cost more |
| standard pace | The pieces an hour a job is supposed to give |
| estimate | A player's own guess of a worker's pace |
| standard cost | What the good pieces should have cost to make |
| efficiency | The standard cost divided by what the week really cost. It decides who wins |
| truck | Collects the customers' orders every four weeks |
| owed | Products that missed the truck and must go on the next one |

### See it in the game

```bash
uv run uvicorn web.app:app --port 8001
```

Open http://localhost:8001 and choose your language on the front page. Stop the game with Ctrl+C, and start it again after each change to your file.

### Check it

```bash
# Are all the names in braces there, and do the report's labels fit?
uv run scripts/languages.py check

# What isn't translated yet?
uv run scripts/languages.py missing
```

When the English changes, bring your file up to date. New texts are added empty, and what you translated is kept. A text whose English was reworded has to be translated again:

```bash
uv run scripts/languages.py update
```

### Send it in

Open a [pull request](#submitting-changes) with your file. If you don't use Git, zip the file and attach it to a [new issue](https://github.com/dewittn/prosim-reconstruction/issues). For a correction, an issue with the wrong text and the right one is enough.

---

## Reporting Issues

### Bug Reports

When reporting a bug, please include:

1. **Description**: What happened vs. what you expected
2. **Steps to Reproduce**: Minimal steps to trigger the bug
3. **Environment**: OS, Python version, PROSIM version
4. **Error Messages**: Full error text and stack traces
5. **Screenshots**: If applicable

**Template:**
```markdown
## Description
[What went wrong]

## Steps to Reproduce
1. Run `prosim new --name "Test"`
2. Enter decision values...
3. See error

## Expected Behavior
[What should have happened]

## Environment
- OS: macOS 14.0 / Windows 11 / Ubuntu 22.04
- Python: 3.11.5
- PROSIM: 1.0.0

## Error Output
```
[Paste error message here]
```
```

### Feature Requests

For feature requests, please describe:

1. **Use Case**: What problem does this solve?
2. **Proposed Solution**: How would it work?
3. **Alternatives**: Other approaches considered?
4. **Impact**: Who benefits from this feature?

---

## Submitting Changes

### Pull Request Process

1. **Fork** the repository
2. **Create** a feature branch from `main`
3. **Make** your changes with tests
4. **Run** every check (`uv run scripts/check.py`)
6. **Commit** with conventional commit messages
7. **Push** to your fork
8. **Open** a Pull Request

### Pull Request Template

```markdown
## Description
[What does this PR do?]

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Refactoring
- [ ] Other (describe)

## Testing
- [ ] Tests pass locally
- [ ] New tests added for new functionality
- [ ] Manual testing performed

## Checklist
- [ ] Code follows project style
- [ ] Self-review performed
- [ ] Documentation updated
- [ ] No breaking changes (or documented if breaking)
```

### Review Process

1. Maintainers will review your PR
2. Address any feedback or requested changes
3. Once approved, your PR will be merged

---

## Historical Data Contributions

### DECS/REPT Files

If you have original PROSIM decision or report files:

1. **Open an Issue** describing what you have
2. **Share the files** (attach to issue or email to maintainers)
3. We'll validate them against our simulation
4. Your contribution will be acknowledged

**What we're looking for:**
- DECS*.DAT files (decision inputs)
- REPT*.DAT files (simulation reports)
- Any sequence of files from continuous gameplay
- Files from different courses/universities

### Other Historical Materials

We're also interested in:
- Original textbook: "PROSIM: A Production Management Simulation"
- Instructor guides or manuals
- Course syllabi mentioning PROSIM
- Screenshots or printouts
- Academic papers referencing PROSIM
- Personal recollections of how the game worked

### Privacy

If your files contain personal information (names, email addresses), let us know and we can anonymize them before including in the project.

---

## Questions?

- **For questions about contributing**: Open a GitHub Discussion
- **For bugs or feature requests**: Open a GitHub Issue
- **For historical materials**: Open an Issue or contact maintainers directly

---

## Code of Conduct

### Our Pledge

We are committed to making participation in this project a welcoming experience for everyone, regardless of background or experience level.

### Our Standards

- Be respectful and inclusive
- Focus on constructive feedback
- Accept different viewpoints gracefully
- Prioritize what's best for the community

### Enforcement

Unacceptable behavior may result in temporary or permanent bans from the project.

---

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

*Thank you for contributing to the preservation of educational software history!*
