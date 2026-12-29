"""What changed between two versions of a file."""

from parse.extract import extract
from parse.file_kinds import COMPONENTS
from parse.readable import readable
from parse.trees import parse


class Change:
    def __init__(self, path, old, new):
        self.path, self.old, self.new = path, old, new
        self.before, self.after = _functions(path, old), _functions(path, new)  # {(class, name): (symbol, code)}
        self.changed = [
            key for key in self.after if key not in self.before or self.before[key][1] != self.after[key][1]
        ]
        self.gone = [key for key in self.before if key not in self.after]
        found = extract(path, new.encode())
        self.imports, self._calls = found["imports"], found["calls"]

    def breaks_the_file(self):
        return _has_error(self.path, self.new) and not _has_error(self.path, self.old)

    def calls(self):
        """What the changed functions call."""
        places = [(symbol["b0"], symbol["b1"]) for symbol, _ in map(self.after.get, self.changed)]
        return [called for called, _, byte in self._calls if any(start <= byte < end for start, end in places)]

    def code(self):
        """The changed functions."""
        return "\n".join(self.after[key][1] for key in self.changed)

    def is_new(self, name):
        return any(key[1] == name for key in self.changed if key not in self.before)


def _functions(path, source):
    code = readable(path, source.encode())
    found = {}
    for symbol in extract(path, source.encode())["syms"]:
        text = code[symbol["b0"] : symbol["b1"]].decode("utf8", "replace")
        is_whole_file = path.endswith(COMPONENTS) and symbol["sig"].endswith("> component")
        found[(symbol["parent"], symbol["name"])] = symbol, source if is_whole_file else text  # its template counts too
    return found


def _has_error(path, source):
    return parse(path, readable(path, source.encode())).root_node.has_error
