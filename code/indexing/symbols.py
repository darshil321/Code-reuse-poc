"""All functions and types of a repo, numbered, and where to look one up."""

import os
from collections import defaultdict


class Symbols:
    def __init__(self, files):
        self.all = []  # (file, symbol); the number of a symbol is its place here, counted from 1
        self.by_file = defaultdict(dict)  # {path: {name: number}}, without methods
        self.methods = defaultdict(dict)  # {name: {(path, class): number}}
        self.go_packages = defaultdict(dict)  # {folder: {name: number}}
        self.java_classes = defaultdict(list)  # {name: numbers}
        for file in files:
            for symbol in file["syms"]:
                self._add(file, symbol)

    def _add(self, file, symbol):
        self.all.append((file, symbol))
        number, name, path = len(self.all), symbol["name"], file["path"]
        symbol["id"] = number
        if symbol["parent"]:
            self.methods[name].setdefault((path, symbol["parent"]), number)
        else:
            self.by_file[path].setdefault(name, number)
            if file["lang"] == "go" and not file["is_case"]:
                self.go_packages[os.path.dirname(path)].setdefault(name, number)
        if file["lang"] == "java" and symbol["kind"] == "class":
            self.java_classes[name].append(number)

    def file_of(self, number):
        return self.all[number - 1][0]

    def symbol(self, number):
        return self.all[number - 1][1]
