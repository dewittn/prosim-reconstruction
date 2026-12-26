import re
from collections.abc import Iterator
from functools import cache
from pathlib import Path

from tree_sitter import Node, Parser

import web
from scripts.collect_texts import JAVASCRIPT, NAMES_IN_SCRIPTS, TEXTS_IN_A_CALL

SCRIPTS = Path(web.__file__).parent / "static" / "js"
MAKES_THE_WORDS = SCRIPTS / "wording.js"
A_VALUE = "\0"
A_TAG = re.compile(r"<[^>]*>|[\w-]+=\"[^\"]*\"")
READ_ALOUD = re.compile(r'(?:aria-label|placeholder|title|alt)="([^"]*)"')
A_LETTER = re.compile(r"[^\W\d_]")
LOOKS_WRITTEN = re.compile(
    r"^\W*[A-Z][a-z]|[A-Za-z\0][,.;:]? [A-Za-z\0]*[A-Za-z]|[A-Za-z][,.;:]? \0|\0[a-z]"
)
A_GLUED_MARK = re.compile(r"\0\s*[.,:;!?](?=\s|$|<|\0)|^\s*[.,:;] ")
A_LONE_MARK = re.compile(r"\s*[.,:;!?]\s*")
ONE_WORD = re.compile(r"\W*[a-z]+\W*")
NEVER_SHOWN = re.compile(r"^console\.|^(?:new )?\w*Error$")
PASSED_ON = {"ternary_expression", "parenthesized_expression", "binary_expression"}
PASSES_ON = {"&&", "||", "??", "+"}
HANDED_BACK = {
    "return_statement",
    "arrow_function",
    "assignment_expression",
    "assignment_pattern",
    "object_assignment_pattern",
    "variable_declarator",
}
SHOWS_ITS_WORDS = set(
    """alreadyTags announce append copy fact html keepSaying key push replaceChildren
    say sayBeside sayCount sayIn show slider speak tagHand tell together
    windowOf""".split()
)
HOLDS_WORDS = set(
    """hint label long message more name note problem says short spoken text title waits
    word words""".split()
)


def read_script(source: str) -> Node:
    return Parser(JAVASCRIPT).parse(source.encode()).root_node


def words(node: Node | None) -> str:
    return (node.text or b"").decode() if node else ""


@cache
def given_out_by(script: Path) -> set[str]:
    root = read_script(script.read_text(encoding="utf-8"))
    given_out = [
        each for each in root.named_children if each.type == "export_statement"
    ]
    declared = [each.child_by_field_name("declaration") for each in given_out]
    named = [
        part
        for each in declared
        if each
        for part in (each, *each.named_children)
        if part.type in ("function_declaration", "variable_declarator")
    ]
    return {words(each.child_by_field_name("name")) for each in named}


def told_apart(node: Node) -> str:
    return "".join(
        A_VALUE if part.type == "template_substitution" else words(part)
        for part in node.named_children
    )


def called_by(node: Node) -> str:
    called = node.child_by_field_name("function")
    return words(called or node.child_by_field_name("constructor"))


def is_html(text: Node) -> bool:
    return text.parent is not None and called_by(text.parent) == "html"


def is_in_a_tag(value: Node, text: Node) -> bool:
    before = "".join(
        words(part)
        for part in text.named_children
        if part.start_byte < value.start_byte and part.type != "template_substitution"
    )
    return before.rfind("<") > before.rfind(">")


def is_passed_on(node: Node, parent: Node) -> bool:
    if parent.type == "array":
        return any(each.type != "string" for each in parent.named_children)
    if parent.type not in PASSED_ON:
        return False
    operator = parent.child_by_field_name("operator")
    is_asked = parent.child_by_field_name("condition") == node
    return not is_asked and (operator is None or words(operator) in PASSES_ON)


def may_be_shown(node: Node) -> bool:
    parent = node.parent
    while parent and is_passed_on(node, parent):
        node, parent = parent, parent.parent
    if parent is None:
        return False
    if parent.type == "template_substitution" and (text := parent.parent):
        return not is_in_a_tag(parent, text) if is_html(text) else may_be_shown(text)
    if parent.type == "arguments" and parent.parent:
        name = called_by(parent.parent).rpartition(".")[2]
        has_its_words_second = name in ("key", "windowOf")
        is_second = parent.named_children.index(node) == 1
        return name in SHOWS_ITS_WORDS | given_out_by(MAKES_THE_WORDS) and (
            is_second or not has_its_words_second
        )
    if parent.type == "pair":
        return words(parent.child_by_field_name("key")) in HOLDS_WORDS or is_a_value(
            parent
        )
    return parent.type in HANDED_BACK


def is_a_value(pair: Node) -> bool:
    given = pair.parent and pair.parent.parent
    call = given.parent if given and given.type == "arguments" else None
    if call is None:
        return False
    called = called_by(call)
    return called in NAMES_IN_SCRIPTS or called.endswith(".said")


def unsaid_in_text(node: Node) -> Iterator[str]:
    text = told_apart(node)
    if is_html(node):
        shown = [A_TAG.sub(" ", text), *READ_ALOUD.findall(text)]
        yield from (each.strip() for each in shown if A_LETTER.search(each))
    elif LOOKS_WRITTEN.search(text):
        yield text
    elif ONE_WORD.fullmatch(text) and may_be_shown(node):
        yield text


def unsaid_under(node: Node) -> Iterator[str]:
    called = called_by(node)
    if node.type == "import_statement" or NEVER_SHOWN.search(called):
        return
    if node.type in ("string", "template_string"):
        yield from unsaid_in_text(node)
    name = NAMES_IN_SCRIPTS.get(called)
    skipped = TEXTS_IN_A_CALL[name] if name else 0
    arguments = node.child_by_field_name("arguments")
    for child in node.named_children:
        is_said = skipped and child == arguments
        for each in child.named_children[skipped:] if is_said else [child]:
            yield from unsaid_under(each)


def unsaid_in(source: str) -> list[str]:
    return list(unsaid_under(read_script(source)))


def is_joined(node: Node) -> bool:
    parent = node.parent
    if parent and parent.type == "binary_expression":
        return words(parent.child_by_field_name("operator")) == "+"
    call = parent.parent if parent and parent.type == "arguments" else None
    return call is not None and called_by(call).endswith(".join")


def glued_under(node: Node) -> Iterator[str]:
    if node.type == "import_statement" or NEVER_SHOWN.search(called_by(node)):
        return
    if node.type in ("string", "template_string"):
        text = A_TAG.sub("", told_apart(node)) if is_html(node) else told_apart(node)
        is_mark = A_LONE_MARK.fullmatch(text) and is_joined(node)
        if is_mark or A_GLUED_MARK.search(text):
            yield text
    for child in node.named_children:
        yield from glued_under(child)


def glued_in(source: str) -> list[str]:
    return list(glued_under(read_script(source)))
