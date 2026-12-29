"""What is known about a repo while its database is being made."""

from collections import Counter, namedtuple

Edge = namedtuple("Edge", "kind component file symbol to_symbol to_component how confidence line")


class Graph:
    def __init__(self, scan, inventory, symbols):
        self.scan, self.inventory, self.symbols = scan, inventory, symbols
        self.files = {file["path"]: file for file in scan["files"]}
        self.edges, self.outcomes = [], Counter()  # outcomes: how many imports and calls could be followed

    def component_of_symbol(self, symbol):
        return self.inventory.component_of(self.symbols.file_of(symbol)["path"])
