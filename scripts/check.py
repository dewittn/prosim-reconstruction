import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tokenize
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from languages import check_languages
from page_comments import style_comments, template_comments

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "check_baseline.json"
CHECKED = ["prosim", "web", "tests", "scripts"]
TYPED = ["prosim", "web", "scripts"]
STATIC = ROOT / "web" / "static"
SCRIPT_ENDINGS = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".mts", ".cts", ".tsx"}
STYLE_ENDINGS = {".css", ".scss", ".less"}
TEMPLATE_ENDINGS = {".html", ".htm", ".jinja", ".jinja2", ".j2", ".svg"}
OLDEST_BUN = (1, 5)
PYTEST = ("pytest", "-q", "--no-header", "--no-cov")
BROWSER_TESTS = "tests/browser"
FOUR_AT_ONCE = ("-n", "4")
THREE_AT_ONCE = ("-n", "3")
TELLS_MORE = {"languages"}

BANNER = re.compile(r"^#\s*[-=]{3,}")
DIRECTIVE = re.compile(r"^#(!|\s*(noqa|type:|pragma:|fmt:|ruff:|mypy:))")
MYPY_ERROR = re.compile(r"^(?P<file>[^:]+):\d+: error: .*\[(?P<code>[\w-]+)\]$")

NO_COMMENTS = (
    "Comments and docstrings drift away from the code. Rename or extract until the"
    " code is clear, and put quirks and evidence in docs/."
)


def run(*command: str) -> tuple[bool, str]:
    done = subprocess.run(
        [sys.executable, "-m", *command], cwd=ROOT, capture_output=True, text=True
    )
    return done.returncode == 0, done.stdout + done.stderr


def run_bun(*command: str) -> tuple[bool, str]:
    missing = "Install Bun 1.5 or later: https://bun.com"
    try:
        version = subprocess.run(["bun", "--version"], capture_output=True, text=True)
        numbers = tuple(int(part) for part in version.stdout.split(".")[:2])
    except (FileNotFoundError, ValueError):
        return False, f"Bun isn't installed. {missing}"
    if numbers < OLDEST_BUN:
        return False, f"Bun {version.stdout.strip()} is too old. {missing}"
    done = subprocess.run(["bun", *command], cwd=ROOT, capture_output=True, text=True)
    return done.returncode == 0, done.stdout + done.stderr


# ---------- Files of the site ----------


def site_files(endings: set[str], *folders: Path) -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for folder in folders
        for path in folder.rglob("*")
        if path.suffix.lower() in endings
    )


def find_scripts() -> list[str]:
    return site_files(SCRIPT_ENDINGS, STATIC, ROOT / "tests" / "js", ROOT / "lint")


def find_styles() -> list[str]:
    return site_files(STYLE_ENDINGS, STATIC)


def find_templates() -> list[str]:
    return site_files(TEMPLATE_ENDINGS, ROOT / "web")


# ---------- Comments ----------


def comment_lines(source: str) -> list[int]:
    comments = {
        token.start[0]: token.string
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
    }
    banners = {line for line, text in comments.items() if BANNER.match(text)}
    return [
        line
        for line, text in comments.items()
        if line not in banners
        and not DIRECTIVE.match(text)
        and not {line - 1, line + 1} <= banners
    ]


def is_cli_command(node: ast.AST) -> bool:
    return any(
        "command" in ast.unparse(decorator) or "group" in ast.unparse(decorator)
        for decorator in getattr(node, "decorator_list", [])
    )


def docstring_lines(source: str) -> list[int]:
    documented = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    return [
        node.body[0].lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, documented)
        and ast.get_docstring(node, clean=False) is not None
        and not is_cli_command(node)
    ]


def find_comments() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in sorted(p for name in CHECKED for p in (ROOT / name).rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        name = path.relative_to(ROOT).as_posix()
        lines = {"comment": comment_lines(source), "docstring": docstring_lines(source)}
        for kind, numbers in lines.items():
            if numbers:
                found[f"{name} [{kind}]"] = [
                    f"{name}:{number}: {kind}" for number in sorted(numbers)
                ]
    return found | find_page_comments()


def find_page_comments() -> dict[str, list[str]]:
    finders = dict.fromkeys(find_styles(), style_comments)
    finders |= dict.fromkeys(find_templates(), template_comments)
    found: dict[str, list[str]] = {}
    for name, find in finders.items():
        lines = find((ROOT / name).read_text(encoding="utf-8"))
        if lines:
            found[f"{name} [comment]"] = [f"{name}:{line}: comment" for line in lines]
    return found


# ---------- Script and style format ----------


def find_unformatted() -> dict[str, list[str]]:
    files = [*find_scripts(), *find_styles()]
    passed, output = run_bun("fmt", "--no-script", "--check", *files)
    found = {
        f"{name} [format]": [f"{name}: run bun fmt --no-script {name}"]
        for name in files
        if name in output.splitlines()
    }
    if not passed and not found:
        raise RuntimeError(output)
    return found


def check_format(allowed: dict[str, int]) -> tuple[bool, str]:
    try:
        found = find_unformatted()
    except RuntimeError as problem:
        return False, str(problem)
    return check_against_baseline(found, allowed, "Format the files listed.")


# ---------- Types ----------


def find_type_errors() -> dict[str, list[str]]:
    passed, output = run("mypy", *TYPED)
    found: dict[str, list[str]] = {}
    for line in output.splitlines():
        if match := MYPY_ERROR.match(line):
            found.setdefault(f"{match['file']} [{match['code']}]", []).append(line)
    if not passed and not found:
        raise RuntimeError(output)
    return found


# ---------- Baseline ----------


def new_violations(found: dict[str, list[str]], allowed: dict[str, int]) -> list[str]:
    return [
        f"{key}: {len(lines)} found, {allowed.get(key, 0)} allowed\n  "
        + "\n  ".join(lines)
        for key, lines in found.items()
        if len(lines) > allowed.get(key, 0)
    ]


def has_improved(found: dict[str, list[str]], allowed: dict[str, int]) -> bool:
    return any(len(found.get(key, [])) < count for key, count in allowed.items())


def count(found: dict[str, list[str]]) -> dict[str, int]:
    return {key: len(lines) for key, lines in sorted(found.items())}


def check_against_baseline(
    found: dict[str, list[str]], allowed: dict[str, int], advice: str
) -> tuple[bool, str]:
    problems = new_violations(found, allowed)
    if problems:
        return False, "\n".join([*problems, advice])
    if has_improved(found, allowed):
        return False, "Fewer than the baseline allows. Run with --update to lock it in."
    return True, ""


# ---------- Command ----------


def update_baseline() -> None:
    found = {
        "types": find_type_errors(),
        "comments": find_comments(),
        "format": find_unformatted(),
    }
    BASELINE.write_text(
        json.dumps({name: count(value) for name, value in found.items()}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    for name, value in found.items():
        print(f"{name}: {sum(Counter(count(value)).values())} in the baseline")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run every check on the project.")
    parser.add_argument("--update", action="store_true", help="rewrite the baseline")
    if parser.parse_args().update:
        update_baseline()
        return 0

    allowed = json.loads(BASELINE.read_text(encoding="utf-8"))
    checks = {
        "lint": lambda: run("ruff", "check", *CHECKED),
        "format": lambda: run("ruff", "format", "--check", *CHECKED),
        "types": lambda: check_against_baseline(
            find_type_errors(), allowed["types"], "Fix the new type errors."
        ),
        "comments": lambda: check_against_baseline(
            find_comments(), allowed["comments"], NO_COMMENTS
        ),
        "tests": lambda: run(*PYTEST, *FOUR_AT_ONCE, f"--ignore={BROWSER_TESTS}"),
        "browser tests": lambda: run(*PYTEST, *THREE_AT_ONCE, BROWSER_TESTS),
        "script lint": lambda: run_bun(
            "lint", "--no-script", "--max-warnings", "0", *find_scripts()
        ),
        "script format": lambda: check_format(allowed["format"]),
        "script tests": lambda: run_bun("test", "tests/js"),
        "languages": check_languages,
    }
    with ThreadPoolExecutor() as pool:
        running = {name: pool.submit(check) for name, check in checks.items()}
        results = {name: future.result() for name, future in running.items()}

    for name, (passed, output) in results.items():
        print(f"{'pass' if passed else 'FAIL'}  {name}")
        if not passed:
            print(output.rstrip(), end="\n\n")
        elif output and name in TELLS_MORE:
            print(output)
    return 0 if all(passed for passed, _ in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
