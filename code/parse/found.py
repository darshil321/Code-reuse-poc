"""What was found in one file so far."""

from parse.nodes import body_hash, signature, text_of


class Found:
    def __init__(self, path, source):
        self.path, self.source = path, source
        self.symbols, self.imports, self.reexports = [], [], []
        self.default, self.shared = None, set()  # what it exports by default, and what in a later line by name

    def text(self, node):
        return text_of(node, self.source)

    def add(self, name, kind, node, span, doc, exported, parent=None):
        """node: what the signature is read from. span: the whole function, with `export` or decorators in front."""
        self.symbols.append(
            {
                "name": name,
                "kind": kind,
                "parent": parent,
                "exported": exported,
                "line": span.start_point[0] + 1,
                "end": span.end_point[0] + 1,
                "sig": signature(node, self.source),
                "doc": doc,
                "hash": body_hash(self.text(span)),
                "b0": span.start_byte,
                "b1": span.end_byte,
            }
        )

    def add_component(self, name):
        """A .vue or .svelte file is itself one component, named after the file."""
        self.symbols.append(
            {
                "name": name,
                "kind": "class",
                "parent": None,
                "exported": True,
                "line": 1,
                "end": self.source.count(b"\n") + 1,
                "sig": f"<{name}> component",
                "doc": "",
                "hash": body_hash(self.source.decode("utf8", "replace")),
                "b0": 0,
                "b1": len(self.source),
            }
        )
