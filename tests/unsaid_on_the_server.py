import ast
import re
from collections.abc import Iterator

from jinja2 import Environment, nodes

from scripts.collect_texts import TEXTS_IN_A_CALL
from tests.leftovers import shown_in

A_VALUE = "\0"
LOOKS_WRITTEN = re.compile(
    r"^\W*[A-Z][a-z]|[A-Za-z\0][,.;:]? [A-Za-z\0]*[A-Za-z]|[A-Za-z][,.;:]? \0|\0[a-z]"
)
ONLY_JOINS = re.compile(r"(?=.*(?:[.,:;!?] |\0[.:;!?](?: |$)))[\0 .,:;!?]+")
AN_ADDRESS = re.compile(r"\S*/\S*")
A_MARK = re.compile(r"[.,:;!?]")
ONE_WORD = re.compile(r"\W*[a-z]+\W*")
NEVER_SHOWN = re.compile(r"^(?:logger|print)\b|Error$")
SHOWS_ITS_WORDS = {"News", "Note", "Sign", "TruckLine", "WallClock", "append"}
HOLDS_WORDS = set(
    """advice alarm company due fine habits heads_up label line message name news note
    problem reminder said say text title what who words""".split()
)


def is_written(text: str) -> bool:
    if AN_ADDRESS.fullmatch(text):
        return False
    return bool(LOOKS_WRITTEN.search(text) or ONLY_JOINS.fullmatch(text))


def is_one_word(text: str) -> bool:
    return bool(ONE_WORD.fullmatch(text) and not AN_ADDRESS.fullmatch(text))


# ---------- Python ----------


def called_by(call: ast.Call) -> str:
    return ast.unparse(call.func)


def told_apart(text: ast.JoinedStr) -> str:
    return "".join(
        str(part.value) if isinstance(part, ast.Constant) else A_VALUE
        for part in text.values
    )


def parts_of(node: ast.AST) -> Iterator[tuple[ast.AST, bool]]:
    if isinstance(node, ast.Call):
        name = called_by(node).rpartition(".")[2]
        yield node.func, False
        for argument in node.args[TEXTS_IN_A_CALL.get(name, 0) :]:
            yield argument, name in SHOWS_ITS_WORDS
        for keyword in node.keywords:
            is_value = name in TEXTS_IN_A_CALL or name == "said"
            yield keyword.value, is_value or keyword.arg in HOLDS_WORDS
    elif isinstance(node, ast.IfExp):
        yield node.test, False
        yield from ((each, True) for each in (node.body, node.orelse))
    elif isinstance(node, ast.BoolOp):
        yield from ((each, True) for each in node.values)
    elif isinstance(node, ast.Dict):
        for key, value in zip(node.keys, node.values, strict=True):
            name = key.value if isinstance(key, ast.Constant) else ""
            yield from [(key, False)] if key else []
            yield value, name in HOLDS_WORDS
    elif isinstance(node, ast.Return):
        yield from [(node.value, True)] if node.value else []
    elif isinstance(node, ast.Assign):
        names = {each.id for each in node.targets if isinstance(each, ast.Name)}
        yield node.value, bool(names & HOLDS_WORDS)
    elif isinstance(node, ast.AnnAssign | ast.arg):
        yield from [(node.value, False)] if getattr(node, "value", None) else []
    elif isinstance(node, ast.JoinedStr):
        for value in node.values:
            if isinstance(value, ast.FormattedValue):
                yield value.value, True
    else:
        yield from ((each, False) for each in ast.iter_child_nodes(node))


def unsaid_under(node: ast.AST, may_be_shown: bool = False) -> Iterator[str]:
    if isinstance(node, ast.Import | ast.ImportFrom):
        return
    if isinstance(node, ast.Call) and NEVER_SHOWN.search(called_by(node)):
        return
    if isinstance(node, ast.Constant | ast.JoinedStr):
        value = told_apart(node) if isinstance(node, ast.JoinedStr) else node.value
        text = value if isinstance(value, str) else ""
        if is_written(text) or (may_be_shown and is_one_word(text)):
            yield text
    hands_back = isinstance(node, ast.IfExp | ast.BoolOp)
    for each, is_shown in parts_of(node):
        yield from unsaid_under(
            each, may_be_shown if hands_back and is_shown else is_shown
        )


def unsaid_in_python(source: str) -> list[str]:
    return list(unsaid_under(ast.parse(source)))


# ---------- Templates ----------


def unsaid_in_template(source: str) -> list[str]:
    return [*_unsaid_in_nodes(Environment().parse(source)), *_loose_marks(source)]


def _loose_marks(source: str) -> Iterator[str]:
    pieces = []
    for _, kind, words in Environment().lex(source):
        if kind == "data":
            pieces.append(words)
        elif kind == "variable_begin":
            pieces.append(A_VALUE)
    for text in shown_in("".join(pieces)):
        if '="' not in text and A_MARK.search(text):
            yield text


def _unsaid_in_nodes(node: nodes.Node) -> Iterator[str]:
    skipped: list[nodes.Node] = []
    if isinstance(node, nodes.Call) and isinstance(node.node, nodes.Name):
        skipped = [*node.args[: TEXTS_IN_A_CALL.get(node.node.name, 0)]]
    if isinstance(node, nodes.Const) and isinstance(node.value, str):
        if is_written(node.value):
            yield node.value
    for each in node.iter_child_nodes():
        if not any(each is text for text in skipped):
            yield from _unsaid_in_nodes(each)
