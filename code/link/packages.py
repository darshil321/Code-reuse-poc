"""The repo's own packages, and what their package.json shares."""

import re

from link.json_text import as_dict
from link.paths import ancestors, inside, match
from link.targets import targets

BUILD_FOLDERS = re.compile(r"^(dist|build|lib|out)(/(esm|cjs|es|types))?/")


MAIN_FIELDS = ("source", "types", "main")


class Packages:
    def __init__(self, files, folders):
        """folders: {package name: folder}."""
        self._files, self._folders = files, folders

    def by_name(self, module):
        package = self.split(module)
        if package is None:
            return None
        folder, path = package
        manifest = self._files.json(inside(folder, "package.json"))
        shared = self._by_exports(folder, manifest.get("exports"), path)
        return shared or (self._by_path(folder, path) if path else self._entry(folder, manifest))

    def split(self, module):
        """(folder, path inside it) for a module of one of the repo's own packages."""
        parts = module.split("/")
        size = 2 if module.startswith("@") else 1
        folder = self._folders.get("/".join(parts[:size]))
        return None if folder is None else (folder, "/".join(parts[size:]))

    def by_private_name(self, folder, module):
        """`#db`, listed under `imports` in the nearest package.json."""
        if not module.startswith("#"):
            return None
        for place in ancestors(folder):
            manifest = self._files.json(inside(place, "package.json"))
            if manifest:
                return self._mapped(place, *match(as_dict(manifest.get("imports")), module))
        return None

    def _by_exports(self, folder, exports, path):
        has_paths = isinstance(exports, dict) and any(key.startswith(".") for key in exports)
        entries = exports if has_paths else {".": exports}
        return self._mapped(folder, *match(entries, f"./{path}" if path else "."))

    def _mapped(self, folder, value, middle):
        """The file that an entry of `exports` or `imports` leads to. middle: what its * stands for."""
        built = [target.replace("*", middle).removeprefix("./") for target in targets(value)]
        sources = [BUILD_FOLDERS.sub("src/", re.sub(r"\.d\.([cm]?)ts$", r".\1js", target)) for target in built]
        return self._files.first(inside(folder, target) for target in (*built, *sources))

    def _by_path(self, folder, path):
        return self._files.first(inside(folder, place + path) for place in ("", "src/", "src/entrypoints/"))

    def _entry(self, folder, manifest):
        named = [manifest[field] for field in MAIN_FIELDS if isinstance(manifest.get(field), str)]
        return self._files.first(inside(folder, path) for path in (*named, "src/index", "index", "src"))
