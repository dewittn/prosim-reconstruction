from dataclasses import dataclass

from prosim.engine.scoring import efficiency_since_week_1
from web.games.models import Game


@dataclass(frozen=True)
class Standing:
    place: int
    number: int
    name: str
    efficiency: float


def standings(game: Game) -> list[Standing]:
    scores = {
        plant.number: efficiency_since_week_1(plant.company) for plant in game.plants
    }
    names = {plant.number: plant.shown_name for plant in game.plants}
    return [
        Standing(
            place=1 + sum(other > score for other in scores.values()),
            number=number,
            name=names[number],
            efficiency=score,
        )
        for number, score in sorted(
            scores.items(), key=lambda each: (-each[1], each[0])
        )
    ]
