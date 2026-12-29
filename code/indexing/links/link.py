"""Follow every manifest, import and call to what it means."""

from indexing.graph import Edge
from indexing.links.calls import link_calls
from indexing.links.imports import link_imports
from indexing.links.targets import Targets


def link_all(graph, read):
    """read: from a path to the text of the file."""
    packages = graph.inventory.packages()
    _link_dependencies(graph, packages)
    targets = Targets(graph, packages, read)
    for file in graph.scan["files"]:
        link_calls(graph, targets, file, link_imports(graph, targets, file))


def _link_dependencies(graph, packages):
    for root, component in graph.inventory.components.items():
        for name in sorted(component.needs):
            if packages.get(name, root) != root:
                graph.edges.append(
                    Edge("depends_on", root, component.manifest, None, None, packages[name], "manifest", "exact", None)
                )
