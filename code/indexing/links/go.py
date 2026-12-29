"""Go imports: every import means a folder."""


class GoPackages:
    def __init__(self, graph):
        components = graph.inventory.components.items()
        modules = [(component.name, root) for root, component in components if component.kind == "gomod"]
        self._modules = sorted(modules, key=lambda module: -len(module[0]))
        self._packages = graph.symbols.go_packages

    def folder_of(self, module):
        """The folder with the code of an imported package, or None when it is not part of this repo."""
        folder = self._folder(module)
        return folder if folder in self._packages else None

    def _folder(self, module):
        for name, root in self._modules:
            if module == name or module.startswith(name + "/"):
                return f"{root}/{module[len(name) :].strip('/')}".strip("/")
        return f"vendor/{module}"  # in-house code kept under vendor/, see own_vendor in parse/scan/file_list.py
