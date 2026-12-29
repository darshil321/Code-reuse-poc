"""build_db REPO DATABASE    make the database of one repo from its scan: inventory, functions and links."""

import pickle
import time

from indexing.git_objects import Objects
from indexing.graph import Graph
from indexing.inventory.owners import Owners
from indexing.inventory.take import take_inventory
from indexing.links.link import link_all
from indexing.symbols import Symbols
from indexing.usage import count_usage
from indexing.write import write_database
from settings import conf


def main(arguments):
    started = time.time()
    repo, target = arguments
    graph = build(repo, target)
    counts = "components", len(graph.inventory.components), "symbols", len(graph.symbols.all), "edges", len(graph.edges)
    print(repo, *counts, dict(graph.outcomes), round(time.time() - started), "s")


def build(repo, target):
    with open(conf.scan(repo), "rb") as handle:
        scan = pickle.load(handle)
    with Objects(conf.root(repo), dict(scan["allpaths"])) as objects:
        inventory = take_inventory(repo, scan, objects.text)
        owners = Owners(repo, [path for path, _ in scan["allpaths"]], objects.text, inventory)
        graph = Graph(scan, inventory, Symbols(scan["files"]))
        link_all(graph, objects.text)
    write_database(target, graph, owners, count_usage(graph, conf.root(repo)))
    return graph
