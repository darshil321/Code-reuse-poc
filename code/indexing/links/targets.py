"""Everything that is needed to say what an import or a call leads to."""

from indexing.links.exports import Exports
from indexing.links.go import GoPackages
from indexing.links.python import PythonModules
from link.modules import Modules


class Targets:
    def __init__(self, graph, packages, read):
        components, paths = graph.inventory.components, {path for path, _ in graph.scan["allpaths"]}
        npm = {name: root for name, root in packages.items() if components[root].kind == "npm"}
        self.symbols = graph.symbols
        self.modules = Modules(graph.files, paths, read, npm)
        self.exports = Exports(graph.scan["files"], graph.symbols, self.modules)
        self.go, self.python = GoPackages(graph), PythonModules(graph)
