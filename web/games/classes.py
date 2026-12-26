from sqlalchemy.orm import Session

from prosim.luck import new_seed
from prosim.models.company import Company
from web.games.due import USUAL_ZONE, time_zones
from web.games.links import new_key
from web.games.models import Game, Kind, Plant
from web.games.names import (
    already_used,
    read_name_list,
    read_name_of_class,
    read_name_of_company,
    repeated,
)
from web.games.problems import (
    ClassHasStarted,
    CompanyAlreadyNamed,
    FieldProblem,
    GameOver,
    Problem,
    UndoToAddStudents,
)
from web.games.saving import all_or_nothing, claim, wait_for_turn
from web.saying import say, say_count
from web.wording import either, listed

CLASS_LENGTHS = (12, 16, 20, 24)
USUAL_CLASS_LENGTH = 16
MOST_STUDENTS = 40
LONGEST_STUDENT_NAME = 60
FIRST_WEEK = 2


def start_class(
    db: Session,
    name: str,
    student_list: str,
    weeks: int = USUAL_CLASS_LENGTH,
    time_zone: str = USUAL_ZONE,
    language: str | None = None,
) -> Game:
    class_name = read_name_of_class(name)
    check_length(weeks, CLASS_LENGTHS)
    students = _read_students(student_list)
    game = Game(
        kind=Kind.CLASS,
        name=class_name,
        weeks=weeks,
        week=FIRST_WEEK,
        seed=new_seed(),
        teacher_key=new_key(),
        time_zone=time_zone if time_zone in time_zones() else USUAL_ZONE,
        language=language,
    )
    _add_plants(game, students)
    with all_or_nothing(db):
        db.add(game)
    return game


def why_closed_to_new_students(game: Game) -> Problem | None:
    if game.kind != Kind.CLASS or game.week != FIRST_WEEK:
        return ClassHasStarted()
    return UndoToAddStudents(game.week) if game.is_run else None


def add_students(db: Session, game: Game, student_list: str) -> list[Plant]:
    with all_or_nothing(db):
        can_join = (
            Game.kind == Kind.CLASS,
            Game.week == FIRST_WEEK,
            Game.run_at.is_(None),
        )
        if not claim(db, game, *can_join):
            raise why_closed_to_new_students(game) or ClassHasStarted()
        return _add_plants(game, _read_students(student_list, game.plants))


def name_company(db: Session, plant: Plant, name: str) -> None:
    with all_or_nothing(db):
        wait_for_turn(db, plant.game)
        if plant.game.is_over:
            raise GameOver(plant.game.weeks)
        if plant.company_name:
            raise CompanyAlreadyNamed(plant.company_name)
        others = [other for other in plant.game.plants if other.id != plant.id]
        plant.company_name = read_company_name(name, _names_used(others))
        named = {"name": plant.company_name}
        plant.company = plant.company.model_copy(update=named)
        if waiting_to_be_sent := plant.next_company:
            plant.next_company = waiting_to_be_sent.model_copy(update=named)


def read_company_name(text: str, used: list[str | None]) -> str:
    name = read_name_of_company(text)
    if already_used([name], used):
        raise FieldProblem(
            "company_name",
            say(
                "{company} is already used in this game. Pick another name.",
                company=name,
            ),
        )
    return name


def check_length(weeks: int, lengths: tuple[int, ...]) -> None:
    if weeks not in lengths:
        words = say_count(
            "Pick {lengths} week.",
            "Pick {lengths} weeks.",
            lengths[-1],
            lengths=either([str(length) for length in lengths]),
        )
        raise FieldProblem("weeks", words)


def _names_used(plants: list[Plant]) -> list[str | None]:
    return [
        name for plant in plants for name in (plant.student_name, plant.company_name)
    ]


def _add_plants(game: Game, students: list[str]) -> list[Plant]:
    first_number = max((plant.number for plant in game.plants), default=0) + 1
    plants = [
        Plant(
            number=number,
            student_name=student,
            key=new_key(),
            company=Company.at_opening_week(number, student),
        )
        for number, student in enumerate(students, start=first_number)
    ]
    game.plants.extend(plants)
    return plants


def _read_students(text: str, already_there: list[Plant] | None = None) -> list[str]:
    in_class = already_there or []
    students = read_name_list(text, "students")
    if not students:
        raise _students_problem(
            say("Enter at least one student, one name on each line.")
        )
    if len(in_class) + len(students) > MOST_STUDENTS:
        raise _students_problem(
            say_count(
                "A class can have at most {count} student. This would make {students}.",
                "A class can have at most {count} students. This would make {students}.",
                MOST_STUDENTS,
                students=len(in_class) + len(students),
            )
        )
    for name in students:
        if len(name) > LONGEST_STUDENT_NAME:
            raise _students_problem(
                say_count(
                    "A student's name can be at most {count} character long. This one"
                    " is too long: {start}...",
                    "A student's name can be at most {count} characters long. This one"
                    " is too long: {start}...",
                    LONGEST_STUDENT_NAME,
                    start=name[:LONGEST_STUDENT_NAME],
                )
            )
    if twice := repeated(students):
        raise _students_problem(
            say(
                "More than one student has this name: {names}. Add a last name or an"
                " initial to tell them apart.",
                names=listed(twice),
            )
        )
    if taken := already_used(students, _names_used(in_class)):
        raise _students_problem(
            say(
                "Already used in this class: {names}. Add a last name or an initial to"
                " tell them apart.",
                names=listed(taken),
            )
        )
    return students


def _students_problem(message: str) -> FieldProblem:
    return FieldProblem("students", message)
