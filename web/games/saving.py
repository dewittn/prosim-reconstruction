from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import ColumnElement, update
from sqlalchemy.orm import Session

from web.games.models import Game


@contextmanager
def all_or_nothing(db: Session) -> Iterator[None]:
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def claim(
    db: Session, game: Game, *only_if: ColumnElement[bool], weeks_to_add: int = 0
) -> bool:
    claimed = db.scalar(
        update(Game)
        .where(Game.id == game.id, *only_if)
        .values(week=Game.week + weeks_to_add)
        .returning(Game.id)
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    return claimed is not None


def wait_for_turn(db: Session, game: Game) -> None:
    claim(db, game)
