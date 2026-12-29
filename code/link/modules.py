"""From an import in a TypeScript or JavaScript file to the file of this repo that it means.

Besides relative paths there are four other ways to write one: shortcuts from tsconfig.json (`@/lib/price`), names of the
repo's own packages, private names of a package (`#db`), and the shortcuts a framework brings along without a tsconfig.
Every answer is a file that exists, so a wrong guess costs a lookup, not a wrong link.
"""

import os

from link.files import RepoFiles
from link.packages import Packages
from link.paths import inside
from link.shortcuts.habits import by_habit
from link.shortcuts.shortcuts import Shortcuts


class Modules:
    def __init__(self, files, paths, read, packages):
        """files: the ones with code. paths: all files of the repo. read: path to text. packages: {name: folder}."""
        self._files = RepoFiles(files, paths, read)
        self._packages = Packages(self._files, packages)
        self._shortcuts = Shortcuts(self._files, self._packages)
        self._found = {}

    def resolve(self, file, module):
        """The file that `module` means inside `file`, or None when it is not part of this repo."""
        key = os.path.dirname(file), module
        if key not in self._found:
            self._found[key] = self._resolve(*key)
        return self._found[key]

    def _resolve(self, folder, module):
        if module.startswith("."):
            return self._files.find(inside(folder, module))
        found, is_shortcut = self._shortcuts.find(folder, module)
        found = found or self._packages.by_private_name(folder, module) or self._packages.by_name(module)
        return found if found or is_shortcut else by_habit(self._files, folder, module)

    def shortcut(self, file, path):
        """How `file` can import the file `path` with a shortcut such as `@/lib/price`, or None."""
        written = self._shortcuts.for_file(os.path.dirname(file), path)
        return next((module for module in written if self.resolve(file, module) == path), None)

    def is_own(self, module):
        return self._packages.split(module) is not None
