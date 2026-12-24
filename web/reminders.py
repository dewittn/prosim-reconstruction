from datetime import datetime

from web.games.due import USUAL_ZONE
from web.games.models import Game
from web.when import full_time


def reminder_for_one(game: Game, name: str, now: datetime) -> str:
    greeting = f"Hi {name}, your week {game.week} plan for {game.name} isn't in yet."
    return f"{greeting} {_when_to_send(game, now)} Here is your link:"


def reminder_for_several(game: Game, now: datetime) -> str:
    greeting = f"Hi, your week {game.week} plan for {game.name} isn't in yet."
    return f"{greeting} {_when_to_send(game, now)}"


def _when_to_send(game: Game, now: datetime) -> str:
    if game.due_at is None:
        return "Please send it when it's ready."
    due = full_time(game.due_at, game.time_zone or USUAL_ZONE)
    if game.due_at <= now:
        return f"Plans were due {due}, so please send it soon."
    return f"Plans are due {due}."
