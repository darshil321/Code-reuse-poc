"""Where a name that a script exports is really written."""

MOST_STEPS = 12


class Exports:
    def __init__(self, files, symbols, modules):
        self._symbols, self._modules, self._known = symbols, modules, {}
        self._default = {file["path"]: file["default"] for file in files if file["default"]}
        self._passed_on = {file["path"]: file["reexports"] for file in files if file["reexports"]}
        self._imports = {
            file["path"]: {local: (module, name) for module, name, local in file["imports"]} for file in files
        }

    def find(self, file, name, steps=0, seen=None):
        """The number of the symbol, or None. Follows `export { a as b } from`, `export * from`, and import then export."""
        key, seen = (file, name), seen if seen is not None else set()
        if key in self._known:
            return self._known[key]
        if steps > MOST_STEPS or key in seen:
            return None
        seen.add(key)
        name = self._default.get(file, name) if name == "default" else name
        self._known[key] = self._look(file, name, steps + 1, seen)
        return self._known[key]

    def _look(self, file, name, steps, seen):
        return (
            self._symbols.by_file[file].get(name)
            or self._first(self._by_name(file, name), file, steps, seen)
            or self._first(self._imported(file, name), file, steps, seen)
            or self._first(self._with_all(file, name), file, steps, seen)
        )

    def _first(self, places, file, steps, seen):
        for module, name in places:
            target = self._modules.resolve(file, module)
            found = target and self.find(target, name, steps, seen)
            if found:
                return found
        return None

    # (module, name there) of the places where a name may come from

    def _by_name(self, file, name):
        listed = ((module, names) for module, names in self._passed_on.get(file, ()) if names is not None)
        return [(module, there) for module, names in listed for there, outside in names if outside == name]

    def _imported(self, file, name):
        module, there = self._imports.get(file, {}).get(name, (None, None))
        return [(module, name if there == "default" else there)] if module else []

    def _with_all(self, file, name):
        return [(module, name) for module, names in self._passed_on.get(file, ()) if names is None]
