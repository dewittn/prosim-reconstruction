import pytest

from scripts.page_comments import style_comments, template_comments


@pytest.mark.parametrize(
    ("source", "lines"),
    [
        ("a {\n  /* note */\n  color: red;\n}\n", [2]),
        ("a {}\n/* one\n   two */\nb {} /* three */\n", [2, 4]),
        ("a {}\n/* never closed", [2]),
        ('a::before { content: "/* not one */"; }', []),
        ("a { background: url(data:image/svg+xml,/*x*/); }", []),
    ],
)
def test_comments_in_styles_are_found(source, lines) -> None:
    assert style_comments(source) == lines


@pytest.mark.parametrize(
    ("source", "lines"),
    [
        ("<p>\n<!-- note -->\n</p>", [2]),
        ("<p>\n{# note #}\n{#- other -#}</p>", [2, 3]),
        ("<script>\nlet a = 1; // note\n</script>", [2]),
        ('<script type="module">\n/* note */\n</script>', [2]),
        ("<style>\na {} /* note */\n</style>", [2]),
        ('<a href="https://example.org/*">x</a>', []),
        ("<script>\nlet a = 'http://x'; let b = `//${a}`;\n</script>", []),
        ("<script>\na.replace(/'\\/\\*/, '');\nb(); // note\n</script>", [3]),
        ("<script>let half = 4 / 2; // note\n</script>", [1]),
        ("<p>{{ name }} {% if a %}b{% endif %} #1</p>", []),
    ],
)
def test_comments_in_templates_are_found(source, lines) -> None:
    assert template_comments(source) == lines
