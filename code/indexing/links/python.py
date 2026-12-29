"""Python imports."""

import os
import re

SOURCE_FOLDER = re.compile(r"(^|/)(src|tests|python)/")


class PythonModules:
    def __init__(self, graph):
        self._files, self._modules = graph.files, {}
        self._imports = {}
        for path, file in graph.files.items():
            if path.endswith(".py"):
                self._imports[path] = {local: (module, name) for module, name, local in file["imports"]}
                for written in {path, _below_source_folder(path)}:
                    self._modules.setdefault(_module_name(written), path)

    def symbol(self, by_file, path, name):
        """The number of `name` in a file, or in the file that this one imports it from."""
        found = by_file[path].get(name)
        if found is None and name in self._imports.get(path, {}):
            module, there = self._imports[path][name]
            origin = self.file_of(path, module)
            found = by_file[origin].get(there) if origin else None
        return found

    def file_of(self, path, module):
        """The file that `module` means in the file `path`, or None."""
        if not module.startswith("."):
            return self._modules.get(module)
        folder, rest = os.path.dirname(path), module.lstrip(".")
        for _ in range(len(module) - len(rest) - 1):
            folder = os.path.dirname(folder)
        target = f"{folder}/{rest.replace('.', '/')}".rstrip("/")
        return next((file for file in (f"{target}.py", f"{target}/__init__.py") if file in self._files), None)


def _below_source_folder(path):
    end = max((match.end() for match in SOURCE_FOLDER.finditer(path)), default=0)
    return path[end:]


def _module_name(path):
    return re.sub(r"(/__init__)?\.py$", "", path).replace("/", ".")
