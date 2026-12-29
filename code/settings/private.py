"""Private repositories. The mark belongs to the repository, not to its name: it holds for every clone, under every name,
also when the repository moves to another address or its project is removed and comes back.

config.json keeps one group per private repository: the names it has or had here, each with its address, all addresses it
was seen at, and the commit it was at. A repository is recognised by any of these addresses or commits, unless its address
is listed as shared: two projects that began as one starter can have a commit in common.
"""

from functools import reduce

from projects import git
from projects.origin import origin

SETS = ("sources", "commits", "shared")


def mark(config, name):
    """The groups with the repository of `name` made private, and with it every project that is a copy of it."""

    def add(groups, other):
        root = config["roots"][other]
        source = config.get("origins", {}).get(other) or origin(root)
        return follow(groups, other, root, source, mark=other == name)

    groups, before = config.get("private", []), None
    while groups != before:  # one copy can be what connects the next one
        before = groups
        groups = reduce(add, sorted(config["roots"]), groups)
    return groups


def follow(groups, name, root, source, mark=False):
    """The groups after `name` was pointed at the repository in `root`. mark=True makes that repository private.

    A name that was private stays private, whatever it points at now.
    """
    marked = mark or any(name in group["names"] for group in groups)
    left = without_name(groups, name)
    same = [group for group in left if _is_copy(group, root, source)]
    if not same and not marked:
        return left
    return [*(group for group in left if group not in same), _joined(same, name, root, source)]


def without_name(groups, name):
    return [
        {**group, "names": {other: source for other, source in group["names"].items() if other != name}}
        for group in groups
    ]


def _is_copy(group, root, source):
    if source in group["shared"]:
        return False
    return source in group["sources"] or any(git.holds(root, commit) for commit in group["commits"])


def _joined(groups, name, root, source):
    names = {other: known for group in groups for other, known in group["names"].items()}
    sources, commits, shared = ({item for group in groups for item in group[part]} for part in SETS)
    if not any(git.holds(root, commit) for commit in commits):
        commits = commits | {commit for commit in (git.newest(root, git.main_branch(root)),) if commit}
    sources = sources | {source}
    return {"names": {**names, name: source}, **dict(zip(SETS, map(sorted, (sources, commits, shared - sources))))}


def share(groups, name):
    """The groups after the address of `name` was shared. Projects of its group at another address stay private."""

    def shared(group):
        address = group["names"].get(name)
        if address is None:
            return group
        names = {other: source for other, source in group["names"].items() if source != address}
        sources = [source for source in group["sources"] if source != address]
        return {**group, "names": names, "sources": sources, "shared": sorted({*group["shared"], address})}

    changed = [shared(group) for group in groups]
    return [new for old, new in zip(groups, changed) if new is old or new["names"]]
