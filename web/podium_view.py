from collections.abc import Sequence
from dataclasses import dataclass

from web.games.models import Game, NamesShown, Plant
from web.games.standings import TOP_PLACES, Standing
from web.wording import in_words, nth

MOST_IN_LARGE_LETTERS = 3


@dataclass(frozen=True)
class Winner:
    name: str
    student: str | None


@dataclass(frozen=True)
class Step:
    place: int
    people: list[str]
    winners: list[Winner]
    efficiency: float

    @property
    def title(self) -> str:
        return f"{nth(self.place)} place"

    @property
    def is_crowded(self) -> bool:
        return len(self.winners) > MOST_IN_LARGE_LETTERS

    @property
    def said(self) -> str:
        names = in_words([_said(winner) for winner in self.winners])
        return f"{self.title}: {names}, {self.efficiency:.1f}%."


def view_podium(game: Game, rows: Sequence[Standing]) -> list[Step]:
    plants = {plant.number: plant for plant in game.plants}
    has_students = game.names_shown == NamesShown.STUDENT
    steps = []
    for place in range(1, TOP_PLACES + 1):
        level = [row for row in rows if row.place == place]
        if not level:
            continue
        there = [plants[row.number] for row in level]
        steps.append(
            Step(
                place=place,
                people=[_looks_of(plant) for plant in there],
                winners=[_winner(plant, has_students) for plant in there],
                efficiency=level[0].efficiency,
            )
        )
    return steps


def drawn(steps: Sequence[Step]) -> list[dict[str, object]]:
    return [{"place": step.place, "people": step.people} for step in steps]


def _looks_of(plant: Plant) -> str:
    return plant.rival_style or f"student-{plant.number}"


def _winner(plant: Plant, has_students: bool) -> Winner:
    unnamed = f"Company {plant.number}"
    if not has_students:
        return Winner(plant.company_name or unnamed, None)
    if not plant.company_name:
        return Winner(plant.student_name or unnamed, None)
    return Winner(plant.company_name, plant.student_name)


def _said(winner: Winner) -> str:
    return f"{winner.name} ({winner.student})" if winner.student else winner.name
