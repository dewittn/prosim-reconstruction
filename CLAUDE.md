# CLAUDE.md - PROSIM Reconstruction

A rebuild of **PROSIM III for Windows** (1996), a production management game whose software is lost. The rules come from files saved from a 2004 college course. The goal is to give the same results as the original for the same decisions.

The target is the commercial line by Greenlaw, Hottenstein and Chu. The academic PROSIM V, VI and VII by Mize and others are a different product, so `docs/prosim_vii_thesis_1992.txt` is not evidence for our rules.

## Rules

- **Verified mechanics change only when the owner asks for it.** Look up the mechanic in `docs/forensic_verification_status.md` before you touch it. If it is partial, you can change it, but write down why. If it is unknown, make it a setting and mark it as an estimate.
- **Check rules against the original files** in `archive/`. Reports should look like the ones students got in 2004.
- **Record significant discoveries** about the original in `docs/key_discoveries.md`, using its template. Entries are a dated record. Later ones correct earlier ones, so check for a correction before you rely on an old entry.
- **No comments or docstrings in the code**, except docstrings on CLI commands, which are the help text. Quirks and evidence go in `docs/`.

## Commands

```bash
# Every check on the Python, scripts, styles and pages, browser tests included. Run before each commit.
uv run scripts/check.py

# Once per machine: the checks need Bun 1.5 or later, and this browser
uv run playwright install --only-shell chromium

# One test file
uv run pytest --no-cov tests/test_models.py

# Web interface
uv run uvicorn web.app:app --reload

# A script in analysis/ (the checks don't cover these)
uv run --group analysis python analysis/replay/r5_replay.py
```

`scripts/check_baseline.json` holds the type errors and comments that were there before the checks. New ones fail. After removing old ones, run `uv run scripts/check.py --update`. Never use it to let a new one in.

## Where to Look

| For | Read |
|---|---|
| How sure we are of each mechanic | `docs/forensic_verification_status.md` (start here) |
| What was found, with the evidence | `docs/key_discoveries.md` |
| How the engine works, file formats, `ProsimTable.xls` | `docs/algorithms.md` |
| Every price, rate and worker | `prosim/config/defaults.py` |
| Rules as a player sees them | `docs/game_manual.md` |
| Checking a mechanic against the original files | `docs/verification_guide.md`, `docs/xtc_verification_guide.md` |
| What each archive file is and who it came from | `docs/history.md`, "Preserved Materials" |
| How the project got here, and what is left to do | `docs/history.md`, "How the Reconstruction Went" |

Some 2004 files aren't in the repo, such as the CSV exports of `ProsimTable.xls`. On the owner's machine they are in `Prosim/`, next to the main checkout.
