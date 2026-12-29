"""The parser of a language, loaded when a file needs it."""

import importlib
from functools import lru_cache

import tree_sitter as T

from parse.table.languages import LANGUAGES


@lru_cache(maxsize=None)
def parser(name):
    return T.Parser(grammar(name))


@lru_cache(maxsize=None)
def grammar(name):
    language = LANGUAGES[name]
    return T.Language(getattr(importlib.import_module(language.package), language.grammar)())
