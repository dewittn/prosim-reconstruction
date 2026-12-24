import re

QUOTED = r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"""
STYLE = re.compile(
    rf"{QUOTED}|url\([^\"')]*\)|(?P<comment>/\*.*?(?:\*/|\Z))", re.DOTALL
)
SCRIPT = re.compile(
    rf"{QUOTED}|`(?:\\.|[^`\\])*`"
    r"|(?:(?<=[=(,:\[!&|?{};])|(?<=return))\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/"
    r"|(?P<comment>/\*.*?(?:\*/|\Z)|//[^\n]*)",
    re.DOTALL,
)
MARKUP = re.compile(r"(?P<comment><!--.*?(?:-->|\Z)|\{#.*?(?:#\}|\Z))", re.DOTALL)
SCRIPT_BODY = re.compile(r"<script\b[^>]*>(?P<body>.*?)</script", re.DOTALL | re.I)
STYLE_BODY = re.compile(r"<style\b[^>]*>(?P<body>.*?)</style", re.DOTALL | re.I)


def style_comments(source: str) -> list[int]:
    return _comments(STYLE, source, 0, source)


def template_comments(source: str) -> list[int]:
    found = set(_comments(MARKUP, source, 0, source))
    for body_pattern, pattern in ((SCRIPT_BODY, SCRIPT), (STYLE_BODY, STYLE)):
        for match in body_pattern.finditer(source):
            found |= set(_comments(pattern, match["body"], match.start("body"), source))
    return sorted(found)


def _comments(
    pattern: re.Pattern[str], text: str, offset: int, source: str
) -> list[int]:
    return [
        source.count("\n", 0, offset + match.start("comment")) + 1
        for match in pattern.finditer(text)
        if match["comment"]
    ]
