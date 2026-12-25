import csv
import io
import re
import unicodedata
from urllib.parse import quote

from web.games.snapshot import Seat, Snapshot
from web.games.standings import class_standings

STARTS_A_FORMULA = ("=", "+", "-", "@", "\t", "\r")
NOT_IN_A_FILE_NAME = r'[\\/:*?"<>|\s]+'


def results_file(snapshot: Snapshot) -> bytes:
    standings = class_standings(snapshot)
    weeks = [f"Efficiency after week {week} (%)" for week in standings.chart.weeks]
    written = io.StringIO(newline="")
    sheet = csv.writer(written)
    sheet.writerow(
        ["Name", "Company", "Place", "Final efficiency (%)", "Total spent ($)", *weeks]
    )
    for row in standings.rows:
        seat = snapshot.seat(row.number)
        sheet.writerow(
            [
                as_text(seat.student_name or ""),
                as_text(seat.company_name or ""),
                row.place,
                f"{row.efficiency:.1f}",
                *_figures(seat),
            ]
        )
    return written.getvalue().encode("utf-8-sig")


def as_text(name: str) -> str:
    first = unicodedata.normalize("NFKC", name[:1])
    return f"'{name}" if first in STARTS_A_FORMULA else name


def offered_as(class_name: str) -> str:
    name = re.sub(NOT_IN_A_FILE_NAME, " ", class_name).strip(" .")
    whole = quote(f"{name} results.csv".strip(), safe="")
    return f"attachment; filename=\"results.csv\"; filename*=UTF-8''{whole}"


def _figures(seat: Seat) -> list[str]:
    reports = seat.company.reports
    return [
        f"{reports[-1].cumulative_costs.total_costs:.0f}",
        *(
            f"{report.cumulative_performance.percent_efficiency:.1f}"
            for report in reports
        ),
    ]
