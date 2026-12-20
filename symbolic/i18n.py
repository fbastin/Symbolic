"""Language of the engine's output: pod titles, captions, messages, steps.

French is the source language. Every user-visible text is written in French in
the code and wrapped in :func:`T`; its English translation lives in a
catalogue of ``symbolic/locales/`` (``en_*.py``, each defining a dict ``EN``),
keyed by the French text. A missing translation falls back to French;
``tests/test_i18n.py`` checks statically that every ``T("...")`` literal of
the package has an English entry with the same placeholders.

Placeholders use %-style names, ``T("Valeur en %(x)s", x=...)``, so that LaTeX
braces stay literal; a template with values writes a literal ``%`` as ``%%``.

A worker process answers a single query, so the language is a plain module
setting: :func:`engine.answer` sets it for the duration of the query.
"""

from __future__ import annotations

import importlib
import pkgutil
from contextlib import contextmanager

LANGS = ("fr", "en")
_lang = "fr"
_catalogues: dict[str, dict[str, str]] = {}


def normalize(lang) -> str:
    lang = str(lang or "").lower()[:2]
    return lang if lang in LANGS else "fr"


def get_lang() -> str:
    return _lang


def set_lang(lang) -> str:
    global _lang
    _lang = normalize(lang)
    return _lang


@contextmanager
def using(lang):
    previous = _lang
    set_lang(lang)
    try:
        yield _lang
    finally:
        set_lang(previous)


def catalogue(lang: str) -> dict[str, str]:
    """Merged translations for ``lang`` (all ``locales/<lang>_*.py`` modules)."""
    if lang not in _catalogues:
        from . import locales

        merged: dict[str, str] = {}
        for info in pkgutil.iter_modules(locales.__path__):
            if info.name.startswith(lang + "_"):
                merged.update(importlib.import_module(f"{locales.__name__}.{info.name}").EN)
        _catalogues[lang] = merged
    return _catalogues[lang]


def T(text: str, /, **values) -> str:
    """``text`` (French) in the current language, with its placeholders filled."""
    if _lang != "fr":
        text = catalogue(_lang).get(text, text)
    return text % values if values else text


def pick(fr: str, en: str) -> str:
    """For the rare text that is built differently in each language."""
    return en if _lang == "en" else fr
