from pathlib import Path

import pytest

from tests.unsaid import SCRIPTS, glued_in, unsaid_in

PICTURES = "figures.js"
CODES = """
(prefers-reduced-motion: reduce)
.roof span
.tools a, #skip
Escape
Finished Part \0
Raw Materials (Exp)
Raw Materials (Reg)
being run
broke down
button, fieldset
button, input, a[href]
changed over
g text
gate shows
hired \0 \0
keep mine
leave empty
left for good
move on
no such worker
on the payroll
on two machines
put it back
ran out
raw materials
reminded \0 \0
show me
to hire
translate(\0px, \0px)
try again
typed before the page reopened
undo hire
url(\0)
week 1 practice reading
\0-problem
\0/forecast
\0:not(:focus-visible) { animation: var(--beckon); outline: var(--ring); outline-offset: var(--ring-gap); }
\0\\t\0
\0px
""".strip().splitlines()
ONE_WORD_CODES = {
    "bring-back.js": "file report",
    "chart.js": "chosen leader other tip true",
    "floor-parts.js": "disabled",
    "floor-page.js": "auto smooth",
    "floor-rooms.js": "false true",
    "hands.js": "mouse",
    "harbour.js": "morning",
    "held-worker.js": "held",
    "lou-window.js": "auto center disabled smooth start",
    "plan-view.js": "gate left nobody",
    "playback.js": "day dusk morning night",
    "reminders.js": "vh",
    "report.js": "week",
    "teacher.js": "weekly",
    "trades.js": "gate",
    "week-1-reading.js": "file solved sum wrong",
    "week-1-steps.js": "differs forecast hours material office place product send"
    " training truck worker",
    "wording.js": "e en es",
    "worker-windows.js": "checked disabled last",
}


def test_a_text_that_is_not_said_is_found() -> None:
    source = """
      const FULL = toSay("It is full.");
      const EMPTY = "It is empty.";
      say("{name} is on {place}.", { name, place: "Parts machine 1" });
      html`<b title="A hint" class="wide row">${name} is off</b>`;
      html`<b class="wide row">${say("Fine")}</b> ${"Not fine"} ${isOff && "off"}`;
      box.textContent = `week ${week}`;
      const state = (isOn) => (isOn ? say("on") : `${name} moved`);
      speak(isFull ? "full" : say("not full"));
      sayCount("{count} {what}", "{count} {what}", 2, { what: "left" });
      const show = ({ says = "saved" }) => [says, "gone"];
      const kind = mode === "drag" && row["name"];
      box.textContent = `${count(hours)} hours left`;
      console.debug("Nobody sees this.");
      throw new Error("Nor this.");
    """
    assert unsaid_in(source) == [
        "It is empty.",
        "Parts machine 1",
        "\0 is off",
        "A hint",
        "Not fine",
        "off",
        "week \0",
        "\0 moved",
        "full",
        "left",
        "saved",
        "gone",
        "\0 hours left",
    ]


@pytest.mark.parametrize("name", ["asSentence", "asSentences", "inARow", "listed"])
def test_a_word_given_to_the_wording_has_to_be_said(name) -> None:
    assert unsaid_in(f'{name}("reminded");') == ["reminded"]


@pytest.mark.parametrize(
    ("source", "glued"),
    [
        ("`${overtime}, ${lost}`", "\0, \0"),
        ("`${name}: ${amount}`", "\0: \0"),
        ("`${name}.`", "\0."),
        ("html`${name}, <b>${lost}</b>`", "\0, \0"),
        ("html`<p><b>${name}</b>. ${lost}</p>`", "\0. \0"),
        ('html`. <b class="bad">${lost}</b>`', ". \0"),
        ("""names.join(", ")""", ", "),
        ("""words + '.'""", "."),
    ],
)
def test_a_mark_glued_to_a_text_is_found(source, glued) -> None:
    assert glued_in(f"const all = {source};") == [glued]


@pytest.mark.parametrize(
    "source",
    [
        "say('{items}, {next}', { items, next })",
        'html`<i style="--row: ${row}; --column: ${column}">${name}</i>`',
        "row.split(',')",
        "`${name} ${lost}`",
        "new Error(`Nothing for ${name}: ${text}`)",
    ],
)
def test_a_mark_that_is_no_glue_passes(source) -> None:
    assert glued_in(f"const all = {source};") == []


def test_no_script_glues_a_mark_to_a_text() -> None:
    glued = {
        each.name: marks
        for each in SCRIPTS.rglob("*.js")
        if (marks := glued_in(each.read_text(encoding="utf-8")))
    }
    assert glued == {}


def unknown_in(script: Path) -> list[str]:
    known = [*CODES, *ONE_WORD_CODES.get(script.name, "").split()]
    texts = unsaid_in(script.read_text(encoding="utf-8"))
    return [text for text in texts if text not in known]


def test_every_text_in_the_scripts_is_said() -> None:
    scripts = [each for each in SCRIPTS.rglob("*.js") if each.name != PICTURES]
    unsaid = {each.name: texts for each in scripts if (texts := unknown_in(each))}
    assert unsaid == {}
