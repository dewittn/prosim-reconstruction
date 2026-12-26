import ast
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter_javascript
from jinja2 import Environment, TemplateSyntaxError, nodes
from tree_sitter import Language, Node, Parser

from prosim.io.printed_report import ReportLabel
from web.saying import ON_THE_REPORT
from web.translations import COUNT, NAMED_VALUE

TEXTS_IN_A_CALL = {
    "say": 1,
    "to_say": 1,
    "say_in": 2,
    "to_say_in": 2,
    "say_count": 2,
}
NAMES_IN_SCRIPTS = {
    "say": "say",
    "toSay": "to_say",
    "sayIn": "say_in",
    "toSayIn": "to_say_in",
    "sayCount": "say_count",
}
REPORT_LABEL = "ReportLabel"
MARKED_TEXT = "ToSay"
TYPES_OF_TEXTS = {REPORT_LABEL, MARKED_TEXT}
REPORT_CALL = "say_on_the_report"
VALUES_ARE_GIVEN_LATER = {"to_say", "to_say_in"}
GIVES_THE_VALUES = "said"
DEFINES_THE_CALLS = {"web/saying.py", "web/static/js/language.js"}
SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v"}
JAVASCRIPT = Language(tree_sitter_javascript.language())
Argument = str | int | None


@dataclass(frozen=True)
class Call:
    name: str
    line: int
    arguments: tuple[Argument, ...] = ()
    values: frozenset[str] | None = None
    is_made: bool = True


@dataclass(frozen=True)
class Text:
    english: tuple[str, ...]
    file: str
    context: str = ""
    width: int = 0


@dataclass
class Collected:
    texts: list[Text] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def widths(self) -> dict[str, int]:
        found: dict[str, int] = {}
        for text in self.texts:
            if text.width:
                [label] = text.english
                found[label] = min(text.width, found.get(label, text.width))
        return found


def collect_texts(project: Path) -> Collected:
    collected = Collected()
    readers: list[tuple[str, str, Callable[[str], Iterator[Call]]]] = [
        ("prosim", "*.py", calls_in_python),
        ("web", "*.py", calls_in_python),
        ("web/templates", "*.html", calls_in_template),
        ("web/static/js", "*.js", calls_in_script),
    ]
    for folder, pattern, read in readers:
        for path in sorted((project / folder).rglob(pattern)):
            file = path.relative_to(project).as_posix()
            if file not in DEFINES_THE_CALLS:
                try:
                    _collect(collected, file, read(path.read_text(encoding="utf-8")))
                except (SyntaxError, TemplateSyntaxError, ValueError) as problem:
                    collected.problems.append(f"{file} can't be read: {problem}")
    _refuse_two_meanings(collected)
    return collected


def _collect(collected: Collected, file: str, calls: Iterator[Call]) -> None:
    for call in calls:
        try:
            collected.texts.append(_read_call(call, file))
        except ValueError as problem:
            collected.problems.append(f"{file}:{call.line}: {problem}")


def _read_call(call: Call, file: str) -> Text:
    if not call.is_made:
        raise ValueError(
            f"{call.name} is only ever called by its own name, or its texts can't be"
            " collected."
        )
    if call.name == REPORT_LABEL:
        return _read_label(call, file)
    if call.name == MARKED_TEXT:
        raise ValueError(f"{MARKED_TEXT} is only made by to_say and to_say_in.")
    if call.name == REPORT_CALL:
        raise ValueError(f"{REPORT_CALL} is only handed to printed_report.")
    needed = TEXTS_IN_A_CALL[call.name]
    given = [each for each in call.arguments[:needed] if isinstance(each, str)]
    if len(given) < needed or not all(given):
        raise ValueError(
            f"{call.name} needs its text written out in the call. Mark a text that"
            " is kept in a table with to_say or toSay."
        )
    is_in_context = call.name in ("say_in", "to_say_in")
    _check_values(call, given[1:] if is_in_context else given)
    if is_in_context:
        return Text((given[1],), file, context=given[0])
    return Text(tuple(given), file)


def _check_values(call: Call, english: list[str]) -> None:
    if call.values is None:
        return
    named = {name for text in english for name in NAMED_VALUE.findall(text)}
    counted = {COUNT} if call.name == "say_count" else set()
    if missing := sorted(named - call.values - counted):
        raise ValueError(f'"{english[0]}" is not given {", ".join(missing)}.')
    if spare := sorted(call.values - named - counted):
        raise ValueError(f'"{english[0]}" has no place for {", ".join(spare)}.')


def _read_label(call: Call, file: str) -> Text:
    match call.arguments:
        case (str(label), int(width)) if label and ReportLabel(
            label, width
        ).has_room_for(label):
            return Text((label,), file, ON_THE_REPORT, width)
    raise ValueError(f"{REPORT_LABEL} needs a text and a width that it fits in.")


def _refuse_two_meanings(collected: Collected) -> None:
    seen: dict[tuple[str, str], Text] = {}
    for text in collected.texts:
        first = seen.setdefault((text.context, text.english[0]), text)
        if first.english != text.english:
            collected.problems.append(
                f'{text.file}: "{text.english[0]}" is counted differently in'
                f" {first.file}. Give both the same forms, or word one of them differently."
            )


# ---------- Python ----------


def calls_in_python(source: str) -> Iterator[Call]:
    tree = ast.parse(source)
    made: set[ast.expr] = set()
    found: list[tuple[int, int, Call]] = []
    given_later = _values_given_later(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _is_called(name := _name_of(node.func)):
            made.add(node.func)
            given = tuple(_constant(argument) for argument in node.args)
            values = _values_of(node.keywords)
            if name in VALUES_ARE_GIVEN_LATER:
                values = given_later.get(node)
            call = Call(name, node.lineno, given, values)
            found.append((node.lineno, node.col_offset, call))
        elif isinstance(node, ast.Import | ast.ImportFrom):
            found += [
                (node.lineno, 0, Call(each.name, node.lineno, is_made=False))
                for each in node.names
                if _is_ours(each.name) and each.asname
            ]
    types = _names_in_types(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name | ast.Attribute) and node not in made | types:
            name = _name_of(node)
            if _is_ours(name) and isinstance(node.ctx, ast.Load):
                call = Call(name, node.lineno, is_made=False)
                found.append((node.lineno, node.col_offset, call))
    return (call for *_, call in sorted(found, key=lambda each: each[:2]))


def _is_called(name: str) -> bool:
    return _is_ours(name) or name == REPORT_CALL


def _values_given_later(tree: ast.Module) -> dict[ast.expr, frozenset[str] | None]:
    return {
        node.func.value: _values_of(node.keywords)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == GIVES_THE_VALUES
    }


def _is_ours(name: str) -> bool:
    return name in TEXTS_IN_A_CALL or name in TYPES_OF_TEXTS


def _names_in_types(tree: ast.Module) -> set[ast.AST]:
    places: list[ast.expr | None] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg | ast.AnnAssign):
            places.append(node.annotation)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            places.append(node.returns)
        elif isinstance(node, ast.Subscript):
            places.append(node.slice)
    return {
        name
        for place in places
        if place
        for name in ast.walk(place)
        if isinstance(name, ast.Name | ast.Attribute)
        and _name_of(name) in TYPES_OF_TEXTS
    }


def _values_of(keywords: list[ast.keyword]) -> frozenset[str] | None:
    names = [keyword.arg for keyword in keywords]
    if None in names:
        return None
    return frozenset(name for name in names if name)


def _name_of(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _constant(node: ast.expr) -> Argument:
    value = node.value if isinstance(node, ast.Constant) else None
    return value if isinstance(value, str | int) else None


# ---------- Templates ----------


def calls_in_template(source: str) -> Iterator[Call]:
    tree = Environment(autoescape=True).parse(source)
    made: list[nodes.Expr] = []
    for call in tree.find_all(nodes.Call):
        if isinstance(call.node, nodes.Name) and call.node.name in TEXTS_IN_A_CALL:
            made.append(call.node)
            given = tuple(
                each.value if isinstance(each, nodes.Const) else None
                for each in call.args
            )
            is_spread = call.dyn_args is not None or call.dyn_kwargs is not None
            values = None if is_spread else frozenset(each.key for each in call.kwargs)
            yield Call(call.node.name, call.lineno, given, values)
    for name in tree.find_all(nodes.Name):
        if name.name in TEXTS_IN_A_CALL and not any(name is each for each in made):
            yield Call(name.name, name.lineno, is_made=False)


# ---------- Scripts ----------


def calls_in_script(source: str) -> Iterator[Call]:
    root = Parser(JAVASCRIPT).parse(source.encode()).root_node
    if root.has_error:
        raise ValueError("A script can't be read, so its texts can't be collected.")
    yield from _calls_under(root)


def _calls_under(node: Node) -> Iterator[Call]:
    line = node.start_point[0] + 1
    if node.type == "call_expression" and (name := _name_called(node)):
        arguments = node.child_by_field_name("arguments")
        given = arguments.named_children if arguments else []
        texts = tuple(_literal(each) for each in given)
        after_the_texts = TEXTS_IN_A_CALL[name] + (name == "say_count")
        values = _values_in(given[after_the_texts:])
        if name in VALUES_ARE_GIVEN_LATER:
            values = _values_given_after(node)
        yield Call(name, line, texts, values)
    elif _is_loose(node):
        yield Call(NAMES_IN_SCRIPTS[_words(node)], line, is_made=False)
    for child in node.named_children:
        yield from _calls_under(child)


def _name_called(call: Node) -> str:
    function = call.child_by_field_name("function")
    if function and function.type == "member_expression":
        function = function.child_by_field_name("property")
    return NAMES_IN_SCRIPTS.get(_words(function), "") if function else ""


def _values_given_after(marking: Node) -> frozenset[str] | None:
    member = marking.parent
    call = member.parent if member and member.type == "member_expression" else None
    if member is None or call is None or call.type != "call_expression":
        return None
    asked = member.child_by_field_name("property")
    arguments = call.child_by_field_name("arguments")
    if not asked or not arguments or _words(asked) != GIVES_THE_VALUES:
        return None
    return _values_in(arguments.named_children)


def _values_in(given: list[Node]) -> frozenset[str] | None:
    if not given:
        return frozenset()
    names = []
    for each in given[0].named_children if given[0].type == "object" else [None]:
        if each and each.type == "shorthand_property_identifier":
            names.append(_words(each))
        elif each and each.type == "pair" and (key := each.child_by_field_name("key")):
            if key.type == "computed_property_name":
                return None
            names.append(_words(key).strip("\"'"))
        else:
            return None
    return frozenset(names)


def _is_loose(node: Node) -> bool:
    if node.type not in ("identifier", "shorthand_property_identifier"):
        return False
    parent = node.parent
    if _words(node) not in NAMES_IN_SCRIPTS or parent is None:
        return False
    if parent.type == "import_specifier":
        alias = parent.child_by_field_name("alias")
        return alias is not None and alias != node
    return not (
        parent.type == "call_expression"
        and parent.child_by_field_name("function") == node
    )


def _literal(node: Node) -> str | None:
    if node.type not in ("string", "template_string"):
        return None
    if any(child.type == "template_substitution" for child in node.named_children):
        return None
    return "".join(
        _unescaped(_words(part)) if part.type == "escape_sequence" else _words(part)
        for part in node.named_children
    )


def _unescaped(escape: str) -> str:
    kind = escape[1]
    if kind in "ux":
        return chr(int(escape[2:].strip("{}"), 16))
    return SIMPLE_ESCAPES.get(kind, kind)


def _words(node: Node) -> str:
    return (node.text or b"").decode()
