from web.saying import say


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


class UndoToAddStudents(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"Week {week} has been run, so no more students can be added now. Undo"
            " the run to add them."
        )


class CompanyAlreadyNamed(Problem):
    def __init__(self, name: str) -> None:
        super().__init__(f"Your company is already called {name}.")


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


class GameNotOver(Problem):
    def __init__(self) -> None:
        super().__init__("Only a finished game you played alone can be played again.")


class PlanProblem(Problem):
    def __init__(self, mistakes: dict[str, str]) -> None:
        super().__init__(" ".join(f"{field}: {mistakes[field]}." for field in mistakes))
        self.mistakes = mistakes


class WeekBeingRun(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"Week {week} is being run, so its plans can't be changed now."
            " Nothing was changed."
        )


class WalkthroughOver(Problem):
    def __init__(self, key: str) -> None:
        super().__init__("You've left week 1 in another window.")
        self.key = key


class NotWeekOneYet(Problem):
    def __init__(self) -> None:
        super().__init__(
            "Week 1 wasn't run, because this isn't its plan yet. Lou says what's"
            " still missing."
        )


class PlanAlreadySent(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"Your plan for week {week} has already been sent. Take it back to change"
            " it."
        )


class PlanChangedElsewhere(Problem):
    def __init__(self) -> None:
        super().__init__(
            say(
                "Nothing was saved, because this plan was changed in another window"
                " after you opened this page. Press the same button again to keep this"
                " one instead."
            )
        )


class FileChangedElsewhere(Problem):
    def __init__(self) -> None:
        super().__init__(
            "Nothing was saved, because this worker's file was changed in another"
            " window after you opened this page."
        )


class ForecastsHidden(Problem):
    def __init__(self) -> None:
        super().__init__("This class plays without forecasts.")


class ViewIsFixed(Problem):
    def __init__(self) -> None:
        super().__init__("Your teacher chose how the plant looks for this class.")


class NoResults(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(f"There are no results for week {week}.")


class PlanNotSent(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"There is no sent plan for week {week} to take back. Nothing was changed."
        )


class PlansMissing(Problem):
    def __init__(self, week: int, numbers: list[int], suggested: str) -> None:
        one = len(numbers) == 1
        who = "1 student hasn't" if one else f"{len(numbers)} students haven't"
        super().__init__(
            f"{who} sent a plan for week {week}. Choose what to do about missing"
            " plans before you run it."
        )
        self.numbers = numbers
        self.suggested = suggested


class RunFailed(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"Something went wrong while running week {week}. No company has moved on,"
            " and every plan is still here."
        )


class WeekNotRun(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(f"Week {week} hasn't been run. Nothing was changed.")


class ResultsAlreadySent(Problem):
    def __init__(self, week: int) -> None:
        super().__init__(
            f"The results for week {week} have already been sent. Nothing was changed."
        )
