class Problem(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class FieldProblem(Problem):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


class LinkProblem(Problem):
    def __init__(self) -> None:
        super().__init__("This link doesn't work. Ask your teacher for a new one.")


class StudentNotFound(Problem):
    def __init__(self) -> None:
        super().__init__("That student isn't in this class.")


class ClassHasStarted(Problem):
    def __init__(self) -> None:
        super().__init__(
            "This class has already played a week together, so no more students"
            " can be added."
        )


class CompanyAlreadyNamed(Problem):
    def __init__(self, name: str) -> None:
        super().__init__(f"Your company is already called {name}.")


class ClassPlansNotOpen(Problem):
    def __init__(self) -> None:
        super().__init__("Plans can't be sent for a class yet.")


class WeekAlreadyRun(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(f"Week {week} has already been run. Nothing was changed.")


class WeekNotOpen(Problem):
    def __init__(self, week: int, open_week: int) -> None:
        super().__init__(
            f"Week {week} isn't open yet. Send a plan for week {open_week}."
        )


class GameOver(Problem):
    def __init__(self, last_week: int) -> None:
        super().__init__(f"The game ended after week {last_week}.")


class PlanProblem(Problem):
    def __init__(self, details: list[str]) -> None:
        super().__init__(" ".join(f"{detail}." for detail in details))
        self.details = details
