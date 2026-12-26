from datetime import datetime

from web.games.due import USUAL_ZONE
from web.games.models import Game
from web.saying import say
from web.when import full_time


def reminder_for_one(game: Game, name: str, now: datetime) -> str:
    greeting = say(
        "Hi {student}, your week {week} plan for {game} isn't in yet.",
        student=name,
        week=game.week,
        game=game.name,
    )
    return f"{greeting} {_when_to_send(game, now)} {say('Here is your link:')}"


def reminder_for_several(game: Game, now: datetime) -> str:
    greeting = say(
        "Hi, your week {week} plan for {game} isn't in yet.",
        week=game.week,
        game=game.name,
    )
    return f"{greeting} {_when_to_send(game, now)}"


def _when_to_send(game: Game, now: datetime) -> str:
    if game.due_at is None:
        return say("Please send it when it's ready.")
    due = full_time(game.due_at, game.time_zone or USUAL_ZONE)
    if game.due_at <= now:
        return say("Plans were due {time}, so please send it soon.", time=due)
    return say("Plans are due {time}.", time=due)
