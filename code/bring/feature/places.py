"""Where the files that come along are put: next to the asked one, under names nobody has."""

import os

from bring.feature.module_text import bare

MOST_NAMES = 100


def set_places(work, folder, near, different):
    """near: the files that lie where the new ones go. One of them is taken for a file that came along earlier, unless it is
    in `different`."""
    maybe_the_same = {path for path in near if path not in different and path not in work.places.values()}
    known = (*work.here.paths, *near, *work.places.values())
    taken = {bare(path).lower() for path in known if path not in maybe_the_same}
    for file in work.pieces:
        if file not in work.places:
            ending = os.path.splitext(file)[1]
            others = {bare(path).lower() for path in maybe_the_same if not path.endswith(ending)}
            place = next(place for place in _names(folder, file) if place.lower() not in taken | others)
            taken.add(place.lower())
            work.places[file] = place + ending


def _names(folder, file):
    """Names to try, without the ending: its own one, with its folder in front, and numbered."""
    stem, above = os.path.splitext(os.path.basename(file))[0], os.path.basename(os.path.dirname(file)) or "own"
    stems = [above] if stem == "index" else [stem, f"{above}-{stem}"]
    numbered = (f"{stems[0]}-{number}" for number in range(2, MOST_NAMES))
    return (os.path.join(folder, name) for name in (*stems, *numbered))
