"""Python imports, wherever in a file they stand."""

WITHOUT_IMPORTS = ("expression_statement", "string")


def read_imports(root, found):
    waiting = [root]
    while waiting:
        node = waiting.pop()
        if node.type == "import_from_statement":
            module = found.text(node.child_by_field_name("module_name"))
            names = (_names(part, found) for part in node.children_by_field_name("name"))
            found.imports.extend((module, name, local) for name, local in names)
        elif node.type == "import_statement":
            names = (_names(part, found) for part in node.named_children)
            found.imports.extend((module, "*", local) for module, local in names)
        elif node.type not in WITHOUT_IMPORTS:
            waiting.extend(node.named_children)


def _names(part, found):
    """(name there, name here) of `a` or `a as b`."""
    if part.type != "aliased_import":
        return found.text(part), found.text(part)
    return found.text(part.child_by_field_name("name")), found.text(part.child_by_field_name("alias"))
