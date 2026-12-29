"""Shortcuts that a framework brings along without saying so in a tsconfig."""

import os

from link.paths import ancestors, inside

USUAL = {"@/": ("src", "app", ""), "~/": ("app", "src", ""), "~~/": ("",), "@@/": ("",), "$lib/": ("src/lib",)}


def by_habit(files, folder, module):
    start = next((start for start in USUAL if module.startswith(start)), None)
    if start is None:
        return None
    package = next(place for place in ancestors(folder) if not place or inside(place, "package.json") in files.paths)
    rest = module.removeprefix(start)
    return files.first(inside(package, os.path.join(source, rest)) for source in USUAL[start])
