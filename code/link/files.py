"""The files of a repo, asked for the way an import names them."""

import os
import re

from link.json_text import read_json

ENDINGS = (
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mts",
    ".mjs",
    ".cts",
    ".cjs",
    "/index.ts",
    "/index.tsx",
    "/index.js",
    "/index.jsx",
    ".d.ts",
)
SOURCES = (".ts", ".tsx", ".mts", ".cts")
BUILT = re.compile(r"\.([cm]?)jsx?$")


class RepoFiles:
    def __init__(self, files, paths, read):
        """files: the ones with code. paths: all files of the repo. read: from a path to its text."""
        self.paths = paths
        self._files, self._read, self._parsed = files, read, {}

    def find(self, path):
        """The file that a path without its ending means, or None."""
        path = os.path.normpath(path)
        source = BUILT.sub("", path)  # `./price.js` is price.ts before the build
        written = [source + ending for ending in SOURCES] if source != path else []
        tried = (path, *written, *(path + ending for ending in ENDINGS))
        return next((name for name in tried if name in self._files), None)

    def first(self, paths):
        return next((file for file in map(self.find, paths) if file), None)

    def json(self, path):
        """What a config file says; {} when there is none."""
        if path not in self._parsed:
            self._parsed[path] = read_json(self._read(path)) if path in self.paths else {}
        return self._parsed[path]
