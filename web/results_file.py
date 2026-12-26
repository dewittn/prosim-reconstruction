import csv
import io
import re
import unicodedata
from urllib.parse import quote

from web.games.snapshot import Seat, Snapshot
from web.games.standings import class_standings
from web.saying import say

STARTS_A_FORMULA = ("=", "+", "-", "@", "\t", "\r")
UNSEEN_KINDS = {"Cc", "Cf", "Mc", "Me", "Mn", "Zl", "Zp", "Zs"}
BLANK_LETTERS = "\u115f\u1160\u2800\u3164\uffa0"
SPLITS_A_LINE = ";"
NOT_IN_A_FILE_NAME = r'[\\/:*?"<>|\s]+'


def results_file(snapshot: Snapshot) -> bytes:
    standings = class_standings(snapshot)
    weeks = [
        say("Efficiency after week {week} (%)", week=week)
        for week in standings.chart.weeks
    ]
    written = io.StringIO(newline="")
    sheet = csv.writer(written, quoting=csv.QUOTE_NONNUMERIC)
    sheet.writerow(
        [
            say("Name"),
            say("Company"),
            say("Place"),
            say("Final efficiency (%)"),
            say("Total spent ($)"),
            *weeks,
        ]
    )
    for row in standings.rows:
        seat = snapshot.seat(row.number)
        sheet.writerow(
            [
                as_text(seat.student_name or ""),
                as_text(seat.company_name or ""),
                row.place,
                float(f"{row.efficiency:.1f}"),
                *_figures(seat),
            ]
        )
    return written.getvalue().encode("utf-8-sig")


def as_text(name: str) -> str:
    parts = name.split(SPLITS_A_LINE)
    return SPLITS_A_LINE.join(
        f"'{part}" if _may_be_a_formula(part) else part for part in parts
    )


def _may_be_a_formula(part: str) -> bool:
    first = next((letter for letter in part if not _is_passed_over(letter)), "")
    return unicodedata.normalize("NFKC", first).startswith(STARTS_A_FORMULA)


def _is_passed_over(letter: str) -> bool:
    if letter in STARTS_A_FORMULA:
        return False
    is_unseen = unicodedata.category(letter) in UNSEEN_KINDS
    return is_unseen or letter == '"' or letter in BLANK_LETTERS


def offered_as(class_name: str) -> str:
    name = re.sub(NOT_IN_A_FILE_NAME, " ", class_name).strip(" .")
    whole = quote(f"{name} results.csv".strip(), safe="")
    return f"attachment; filename=\"results.csv\"; filename*=UTF-8''{whole}"


def _figures(seat: Seat) -> list[float]:
    reports = seat.company.reports
    return [
        round(reports[-1].cumulative_costs.total_costs),
        *(
            float(f"{report.cumulative_performance.percent_efficiency:.1f}")
            for report in reports
        ),
    ]
