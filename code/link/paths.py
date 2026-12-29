"""Paths and patterns, as the config files of a repo use them."""

import os


def inside(folder, path):
    joined = os.path.normpath(os.path.join(folder, path))
    return "" if joined == "." else joined


def ancestors(folder):
    while folder and folder != os.path.dirname(folder):
        yield folder
        folder = os.path.dirname(folder)
    yield ""


def match(patterns, name):
    """The entry of {pattern: value} for a name, longest pattern first, as (value, what the * stands for)."""
    if name in patterns:
        return patterns[name], ""
    for pattern in sorted((key for key in patterns if key.count("*") == 1), key=len, reverse=True):
        before, after = pattern.split("*")
        if len(name) >= len(before) + len(after) and name.startswith(before) and name.endswith(after):
            return patterns[pattern], name[len(before) : len(name) - len(after)]
    return None, ""
