"""What a package says about itself in its README."""

import re

NAMES = ("README.md", "README.mdx", "readme.md", "README.rst")
MARKUP = re.compile(r"<!--.*?-->|<[^>]+>|\[!\[.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)", re.S)
NO_PROSE = re.compile(r"^(#|=|-{3}|:::|\||```|\.\.)")
MAX_README = 400


def first_lines(folder, paths, read):
    """The first real sentences, without headings, badges and tables."""
    path = next((path for name in NAMES if (path := f"{folder}/{name}".lstrip("/")) in paths), None)
    if path is None:
        return ""
    lines = (line.strip() for line in MARKUP.sub("", read(path)).splitlines())
    return " ".join(line for line in lines if line and not NO_PROSE.match(line))[:MAX_README]
