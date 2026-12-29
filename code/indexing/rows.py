"""One table row per component, function and link, in the order of the columns in schema_sqlite.sql."""

from collections import Counter

MAX_DESCRIPTION = 400


def component_rows(graph, owners):
    repo, commit, inventory = graph.scan["repo"], graph.scan["base"], graph.inventory
    links = {(edge.component, edge.to_component) for edge in graph.edges if edge.component != edge.to_component}
    used_by = Counter(target for _, target in links if target is not None)
    return [
        (
            number,
            repo,
            commit,
            component.kind,
            component.name,
            root,
            component.manifest,
            owners.of_component(root),
            component.description[:MAX_DESCRIPTION],
            component.readme,
            used_by[root],
            inventory.language_of(root),
        )
        for number, (root, component) in enumerate(inventory.components.items(), 1)
    ]


def symbol_rows(graph, owners, usage):
    repo, commit, inventory = graph.scan["repo"], graph.scan["base"], graph.inventory
    return [
        (
            number,
            repo,
            commit,
            file["lang"],
            inventory.number_of(inventory.component_of(file["path"])),
            file["path"],
            symbol["line"],
            symbol["end"],
            symbol["kind"],
            symbol["name"],
            symbol["parent"],
            int(symbol["exported"]),
            int(file["is_test"]),
            int(file["is_case"]),
            symbol["sig"],
            symbol["doc"],
            symbol["hash"],
            symbol["ids"],
            len(usage.users[number]),
            len(usage.components[number]),
            int(number in usage.tested),
            usage.changes[file["path"]],
            owners.of_file(file["path"]),
            file["oid"],
        )
        for number, (file, symbol) in enumerate(graph.symbols.all, 1)
    ]


def edge_rows(graph):
    repo, commit, inventory = graph.scan["repo"], graph.scan["base"], graph.inventory
    return [
        (
            edge.kind,
            repo,
            commit,
            graph.files[edge.file]["lang"] if edge.file in graph.files else None,
            inventory.number_of(edge.component),
            edge.file,
            edge.symbol,
            edge.to_symbol,
            inventory.number_of(edge.to_component),
            *edge[-3:],  # how, confidence, line
        )
        for edge in graph.edges
    ]
