"""Give every repo a name that stays the same from run to run."""

import itertools
import os
import re

from projects.mirror import is_mirror
from projects.origin import LOCAL, origin


def choose(roots, config, owner=None):
    """{name: root} for the repos to index, of `owner` only if given.

    A known project keeps its name. It is recognised by where it was cloned from, then by its folder, so a second clone
    never becomes a second project.
    """
    by_origin = {source: name for name, source in config.get("origins", {}).items()}
    by_root = {os.path.realpath(root): name for name, root in config["roots"].items()}
    taken, chosen = {name.casefold() for name in config["roots"]}, {}
    for source, root in sorted(_wanted(roots, owner).items(), key=lambda item: item[0] not in by_origin):
        name = by_origin.get(source) or by_root.get(os.path.realpath(root))
        if name is None or name in chosen:  # the folder now holds another repo than the one that had the name
            name = free_name(source, taken)
        taken = taken | {name.casefold()}
        chosen[name] = _better_place(config["roots"].get(name), root, source)
    return chosen


def _wanted(roots, owner):
    """{address: root}: one folder per repository."""
    sources = {}
    for root in roots:
        sources.setdefault(origin(root), root)
    return {source: root for source, root in sources.items() if owner is None or belongs_to(owner, source)}


def _better_place(known, root, source):
    """Of a clone and a mirror the mirror is used, because sync keeps it up to date."""
    keep = known and origin(known) == source and (is_mirror(known) or not is_mirror(root))
    return known if keep else root


def belongs_to(owner, source):
    return not source.startswith(LOCAL) and f"/{owner.lower()}/" in source


def free_name(source, taken):
    """A name nobody has yet: the repo's own, else with its owner in front, else with a number. Case does not tell two apart."""
    parts = source.split("/")
    plain, with_owner = (
        re.sub(r"[^\w.-]", "-", name).lstrip(".-") or "repo" for name in (parts[-1], "-".join(parts[-2:]))
    )
    numbered = (f"{with_owner}-{number}" for number in itertools.count(2))
    return next(name for name in itertools.chain((plain, with_owner), numbered) if name.casefold() not in taken)
