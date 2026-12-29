"""Find functions that are nearly the same text."""

import re

from search.signals import by_code

NEAR_COPY_CANDIDATES = 40
NEAR_COPY_LINES = 200
GRAM = 4
MIN_GRAMS = 5
TYPE_KINDS = ("class", "struct", "type", "interface")


MOST_COPIES = 3


def near_copies(index, repo, src, lang, hide=(), top=NEAR_COPY_CANDIDATES):
    """The three existing functions whose text is closest to `src`, as (share of shared 4-grams, path#name)."""
    mine = grams(src, lang)
    if len(mine) <= MIN_GRAMS:
        return []
    allowed = index.allowed([repo], [(repo, *pair) for pair in hide], lang)
    rows = [index.rows[i] for i in by_code(index, src, allowed)[:top]]
    source = index.projects[repo].source
    found = [(row, grams(source.code(row, NEAR_COPY_LINES), lang)) for row in rows if row["kind"] not in TYPE_KINDS]
    shares = [
        (_share(mine, theirs), f"{row['path']}#{row['name']}") for row, theirs in found if len(theirs) > MIN_GRAMS
    ]
    return sorted(shares, reverse=True)[:MOST_COPIES]


def _share(mine, theirs):
    return round(len(mine & theirs) / len(mine | theirs), 2)


def grams(source, language):
    comments = r"//.*|/\*.*?\*/|#.*|\"\"\".*?\"\"\""
    bare = re.sub(comments, "", source, flags=re.S if language == "python" else 0)
    parts = re.findall(r"[A-Za-z_]\w*|\d+|[^\s\w]", bare)
    return {tuple(parts[i : i + GRAM]) for i in range(len(parts) - GRAM + 1)}
