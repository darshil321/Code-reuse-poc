"""One client's name must not end up in another client's code."""

import re

COMMON_WORDS = set(
    "api app backend beauty bff client cms commerce core dev frontend lib mobile monorepo pdp plugin poc server shop shopify site starter store storefront strapi "
    "test theme web website www".split()
)
SHORTEST_NAME = 3
LONG_NAME = 4  # shorter ones only count as a word of their own


def mentions(code, project):
    """The lines that name the project the code comes from. One client's name must not end up in another client's code."""
    pattern = name_of(project)
    return [number for number, line in enumerate(code.split("\n"), 1) if pattern and pattern.search(line)]


def name_of(project):
    """A pattern for the name of a project or of its client, or None when it has only common words in it."""
    words = {
        word
        for word in (project, *re.split(r"[-_./]", project))
        if len(word) >= SHORTEST_NAME and word.lower() not in COMMON_WORDS
    }
    names = [
        f"(?i:{re.escape(word)})" if len(word) >= LONG_NAME else _as_a_word(re.escape(word)) for word in sorted(words)
    ]
    return re.compile("|".join(names)) if names else None


def _as_a_word(short):
    """`zmz` in `zmz-card`, `zmzTheme` and `useZmz`, not in `sezmzent`."""
    return rf"(?<![A-Za-z])(?i:{short})(?![a-z])|(?<=[a-z])(?:{short.capitalize()}|{short.upper()})(?![a-z])"
