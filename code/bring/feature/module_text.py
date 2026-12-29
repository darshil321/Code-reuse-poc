"""How one file of this project writes the import of another."""

import os
import re

SAMPLE = 12  # files that show how this project writes its imports
RELATIVE = re.compile(r"\bfrom\s*['\"]\.{1,2}/[^'\"]*?(\.js)?['\"]")
STAND_IN = r"(?:mock|doMock|unmock|importActual|requireActual|importOriginal)(?:<[^()]*>)?\(\s*"
ELSEWHERE = re.compile(rf"(\bfrom\s*|\bimport\s*\(\s*|\brequire\(\s*|\b{STAND_IN})(['\"])([^'\"\n]+)\2")
WITHOUT_ENDING = (".d.ts", ".tsx", ".ts", ".jsx", ".js")


def module_text(here, place, target, ending):
    """What the new file `place` writes to import the file `target`. ending: see usual_ending()."""
    is_below = target.startswith(os.path.dirname(place) + "/")
    if target in here.paths and not is_below and (shortcut := here.shortcut(place, target)):
        return shortcut
    path = os.path.relpath(target, os.path.dirname(place) or ".")
    if bare(path) != path:
        path = bare(path) + ending if ending else bare(path).removesuffix("/index")
    return path if path.startswith(".") else f"./{path}"


def usual_ending(here, to):
    """'.js' when the files around `to` write it in their relative imports."""
    scripts = (path for path in here.code if path.endswith((".ts", ".tsx")))
    nearest = sorted(scripts, key=lambda path: (-len(os.path.commonprefix([path, to])), path))
    found = [match for path in nearest[:SAMPLE] for match in RELATIVE.findall(here.text(path))]
    return ".js" if found and sum(map(bool, found)) * 2 > len(found) else ""


def bare(path):
    """A path without the ending that an import leaves out."""
    ending = next((ending for ending in WITHOUT_ENDING if path.endswith(ending)), "")
    return path.removesuffix(ending) if ending else path
