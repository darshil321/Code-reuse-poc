"""Who owns a file: CODEOWNERS, where the last rule that fits wins, or else the nearest OWNERS file."""

import os
import re

from link.paths import ancestors

MOST_APPROVERS = 4
NAMES_ITS_OWNERS = "kibana"  # there every plugin says in its kibana.jsonc whose it is


class Owners:
    def __init__(self, repo, paths, read, inventory):
        self._inventory, self._by_component = inventory, repo == NAMES_ITS_OWNERS
        self._rules, self._approvers, self._known = _rules(paths, read), _approvers(paths, read), {}

    def of_component(self, root):
        own = self._inventory.components[root].owner
        return own or (None if self._by_component else self.of_file(f"{root}/x".lstrip("/")))

    def of_file(self, path):
        if self._by_component:
            return self._inventory.components[self._inventory.component_of(path)].owner
        if path not in self._known:
            self._known[path] = self._by_rules(path)
        return self._known[path]

    def _by_rules(self, path):
        for pattern, owner in self._rules:
            if pattern.match(path):
                return owner
        folders = ancestors(os.path.dirname(path))
        return next((self._approvers[folder] for folder in folders if folder in self._approvers), None)


def _rules(paths, read):
    """(pattern, owners) of the CODEOWNERS file, the last one first."""
    found = [path for path in paths if os.path.basename(path) == "CODEOWNERS"]
    found = [path for path in found if "vendor/" not in path and "node_modules" not in path]
    if not found:
        return []
    lines = (line.split("#")[0].split() for line in read(min(found, key=len)).splitlines())
    return [(_pattern(path), " ".join(owners)) for path, *owners in filter(None, lines) if owners][::-1]


def _pattern(path):
    """A CODEOWNERS path as a regular expression."""
    from_top = path.startswith("/") or "/" in path.rstrip("/")
    escaped = re.escape(path.strip("/")).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*")
    escaped = escaped.replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    only_this_level = path.endswith("/*")
    return re.compile(("^" if from_top else "(?:^|.*/)") + escaped + ("$" if only_this_level else "(?:/.*)?$"))


def _approvers(paths, read):
    """{folder: approvers} of the OWNERS files."""
    found = {}
    for path in paths:
        if os.path.basename(path) == "OWNERS" and not path.startswith("vendor/"):
            listed = re.search(r"approvers:\s*\n((?:\s*-\s*\S+.*\n)+)", read(path) + "\n")
            if listed:
                names = re.findall(r"-\s*([\w-]+)", listed.group(1))
                found[os.path.dirname(path)] = ",".join(names[:MOST_APPROVERS])
    return found
