"""Turn identifiers and prose into the same kind of word, so `formatPrice` and "formats a price" meet."""

import re

STOP = frozenset(
    "the a an of to for and or in on is are be with from by as it its this that if not no when then than into at any all "
    "one two each should must can need needs we our they them their so only return returns func function def const export "
    "async await public private static string number boolean void any null undefined true false none self".split()
)
WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
SUFFIXES = (
    ("ization", "ize"),
    ("ations", "ate"),
    ("ation", "ate"),
    ("ities", "ity"),
    ("ies", "y"),
    ("ings", ""),
    ("ing", ""),
    ("edly", ""),
    ("ed", ""),
    ("ers", "er"),
    ("es", ""),
    ("s", ""),
)
MIN_STEM = 3


def tokens(text):
    lowered = (part.lower() for part in WORD.findall(text or ""))
    return [stem(word) for word in lowered if len(word) > 1 and word not in STOP]


def stem(word):
    """Rough on purpose. "prices" and "price" still end up apart; repairing that, or using Snowball instead,
    changed nothing on the 76 practice questions."""
    for suffix, replacement in SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= MIN_STEM:
            return word[: -len(suffix)] + replacement
    return word


def name_key(name):
    """What two spellings of one name share. Nothing is dropped: isEmpty and isNotEmpty are opposites."""
    return " ".join(stem(part.lower()) for part in WORD.findall(name or ""))


def words(name):
    """`getHTTPStatus` as "get HTTP Status"."""
    return " ".join(WORD.findall(name or ""))
