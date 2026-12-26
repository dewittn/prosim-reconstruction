from pathlib import Path

import web
from tests.unsaid_on_the_server import unsaid_in_python, unsaid_in_template
from web.games.crew import CREW
from web.games.due import PARTS_OF_WORLD
from web.games.solo import RIVAL_COMPANIES

FOLDER = Path(web.__file__).parent
KEYS = {"Middle of class", "Lowest", "Highest"}
NAMES = {*CREW.values(), *RIVAL_COMPANIES.values(), *PARTS_OF_WORLD}
CODES = {
    "app.py": {"static"},
    "config.py": {"WebConfig"},
    "database/session.py": {
        "ALTER TABLE \0 ADD COLUMN \0",
        "BEGIN IMMEDIATE",
        "PRAGMA foreign_keys = ON",
        "PRAGMA user_version = \0",
        "PRAGMA user_version",
        "language VARCHAR(16)",
        "The classes in \0 were saved by a different version of PROSIM, so this"
        " version can't open them. The file wasn't changed. Move it somewhere else to"
        " start with no classes, or go back to the version that made it.",
    },
    "game_calendar.py": {"now", "past", "later"},
    "games/models.py": {
        *("Plan | None", "Plan.week", "Plant.number", "WorkerFile.worker"),
        "all, delete-orphan",
    },
    "games/names.py": {"Cc", "Cf"},
    "games/plans.py": {"not opened"},
    "games/problems.py": {"\0: \0."},
    "games/rules.py": {"Rule"},
    "games/running.py": {"Week %s failed and was rolled back"},
    "games/teacher_forecasts.py": {"No forecast for plant %s"},
    "games/weeks_played.py": {
        *("broke down", "changed over", "ran out", "missed the truck"),
    },
    "links.py": {
        "List each class with the date it was made and its teacher link.",
        "part of a class name",
        "python -m web.links",
    },
    "podium_view.py": {"student-\0"},
    "private_pages.py": {"Cache-Control", "Referrer-Policy"},
    "results_file.py": {
        *("Cc", "Cf", "Mc", "Me", "Mn", "Zl", "Zp", "Zs"),
        "\0 results.csv",
        "attachment; filename=\"results.csv\"; filename*=UTF-8''\0",
    },
    "routes/finished_class.py": {"Content-Disposition", "text/csv; charset=utf-8"},
    "routes/floor.py": {"Asked"},
    "routes/languages.py": {
        *("Cache-Control", "public, max-age=31536000, immutable", "\0?"),
    },
    "routes/plan.py": {"take back"},
    "routes/rules.py": {"Rule"},
    "routes/week_one.py": {"file", "report"},
    "saying.py": {"printed report"},
    "student_floor.py": {"on the payroll", "to hire", "left for good"},
    "student_week.py": {"being run"},
    "templates/classic/layout.html": {"btn tiny tongue"},
    "templates/classic/plan.html": {"being run"},
    "templates/classic/status.html": {"being run"},
    "templates/look/plant/floor.html": {"being run"},
    "templates/look/plant/game.html": {'<span class="vh">'},
    "translations.py": {
        '^"Plural-Forms:',
        "uv run scripts/languages.py update",
        "It doesn't say how its language counts. Run \0",
        "Rename the file to \0",
        "the language's code, such as fr.po or pt_BR.po",
        "Plural-Forms",
        "nplurals=\0; plural=\0;",
        "The language file \0 can't be read. \0",
        "has no {\0}",
        "has other markup than the English",
        "has {\0}, which isn't in the English",
    },
    "visitors.py": {"Cookie, Accept-Language, \0"},
    "week_view.py": {"ready", "early", "off"},
    "wording.py": {", "},
}


def unknown_in(file: Path) -> list[str]:
    source = file.read_text(encoding="utf-8")
    read = unsaid_in_python if file.suffix == ".py" else unsaid_in_template
    known = KEYS | NAMES | CODES.get(file.relative_to(FOLDER).as_posix(), set())
    return [
        text
        for text in read(source)
        if text not in known and not text.startswith("globalThis.")
    ]


def test_every_text_on_the_server_is_said() -> None:
    files = [*FOLDER.rglob("*.py"), *(FOLDER / "templates").rglob("*.html")]
    unsaid = {str(each): texts for each in files if (texts := unknown_in(each))}
    assert unsaid == {}


def test_a_text_in_python_that_is_not_said_is_found() -> None:
    source = """
FULL = to_say("It is full.")
EMPTY = {"empty": "It is empty."}
def tell(name, week, found):
    logger.info("Nobody sees this.")
    if found == "drag":
        raise RuntimeError(f"Nor {week} this.")
    title = "late"
    Sign("ready", say("{name} is on {place}.", name=name, place="Parts machine 1"))
    line = say("on") if found else "off"
    row = Row(key="kept", note="noted")
    words = ". ".join(found["name"]) + f"{name}: {title}." + f"{name}, {title}"
    more = say_count("{count} {what}", "{count} {what}", 2, what="left")
    return found or f"{name} moved" or f"week {week}" or "Yesterday" or "none"
"""
    assert unsaid_in_python(source) == [
        "It is empty.",
        "late",
        "ready",
        "Parts machine 1",
        "off",
        "noted",
        ". ",
        "\0: \0.",
        "\0, \0",
        "left",
        "\0 moved",
        "week \0",
        "Yesterday",
        "none",
    ]


def test_a_text_in_a_template_that_is_not_said_is_found() -> None:
    source = """
<p title="{{ say("A hint") }}" class="{{ "wide" if x }}">{{ say("Fine") }}</p>
<p>{{ "Not fine" if x == "open" else say("Fine") }}</p><p>{{ words }}: {{ x }}</p>
<p>{{ x | join(". ") }}</p><p>{{ say("On {place}", place="Parts machine 1") }}</p>
"""
    found = ["Not fine", ". ", "Parts machine 1", "\0: \0"]
    assert unsaid_in_template(source) == found
