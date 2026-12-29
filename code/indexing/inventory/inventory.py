"""The components of a repo: its packages, and the folders that people import."""

import os
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from link.package_names import main_package
from link.paths import ancestors


@dataclass
class Component:
    kind: str
    name: str
    manifest: str | None = None
    needs: set = field(default_factory=set)
    owner: str | None = None
    description: str = ""
    readme: str = ""


class Inventory:
    def __init__(self):
        self.components = {}  # {folder: Component}
        self.from_npm = set()  # names that a real package of this repo gets from npm
        self.languages = defaultdict(Counter)  # {folder: {language: files}}
        self._nearest, self._numbers = {}, {}

    def add(self, root, kind, name, manifest=None, needs=(), owner=None, description=""):
        """A folder with several manifests is named after the first one."""
        component = self.components.setdefault(root, Component(kind, name, manifest))
        component.needs |= set(needs)
        component.owner = component.owner or owner
        component.description = component.description or description

    def component_of(self, path):
        """The nearest folder above a file that is a component. To be asked once all are known."""
        folder = os.path.dirname(path)
        if folder not in self._nearest:
            self._nearest[folder] = next(place for place in ancestors(folder) if place in self.components)
        return self._nearest[folder]

    def number_of(self, root):
        """The id of a component in the database, or None."""
        if not self._numbers:
            self._numbers = {folder: number for number, folder in enumerate(self.components, 1)}
        return self._numbers.get(root)

    def language_of(self, root):
        """What most files right in this folder are written in."""
        return self.languages[root].most_common(1)[0][0] if root in self.languages else None

    def packages(self):
        """{name: folder} of every package that has a name of its own."""
        folders = defaultdict(list)
        for root, component in self.components.items():
            if component.kind != "dir":
                folders[component.name].append(root)
        found = ((name, main_package(roots, name in self.from_npm)) for name, roots in folders.items())
        return {name: root for name, root in found if root is not None}
