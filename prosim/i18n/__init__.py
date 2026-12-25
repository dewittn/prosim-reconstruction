import json
from pathlib import Path
from typing import Any

_LOCALES_DIR = Path(__file__).parent / "locales"
_current_locale: dict[str, Any] = {}
_current_language: str = "en"


def load_locale(language: str = "en") -> dict[str, Any]:
    global _current_locale, _current_language

    locale_file = _LOCALES_DIR / f"{language}.json"
    if not locale_file.exists():
        locale_file = _LOCALES_DIR / "en.json"
        language = "en"

    if locale_file.exists():
        with open(locale_file, encoding="utf-8") as f:
            _current_locale = json.load(f)
    else:
        _current_locale = {}

    _current_language = language
    return _current_locale


def t(key: str, **kwargs: Any) -> str:
    if not _current_locale:
        load_locale()

    parts = key.split(".")
    value: Any = _current_locale
    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return key

    if isinstance(value, str):
        try:
            return value.format(**kwargs)
        except KeyError:
            return value

    return key


def get_available_languages() -> list[str]:
    return [f.stem for f in _LOCALES_DIR.glob("*.json")]


def get_current_language() -> str:
    return _current_language
