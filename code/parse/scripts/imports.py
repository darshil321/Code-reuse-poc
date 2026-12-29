"""Every form of `import`."""


def read_import(node, found):
    """Adds (module, name there, name here) for each name; the name there is `default` or `*` where it has none."""
    source = node.child_by_field_name("source")
    if source is None:
        return
    module = found.text(source).strip("'\"`")
    for clause in node.named_children:
        if clause.type == "import_clause":
            for part in clause.named_children:
                found.imports.extend((module, *names) for names in _names(part, found))


def _names(part, found):
    if part.type == "identifier":
        return [("default", found.text(part))]
    if part.type == "namespace_import":
        return [("*", found.text(part.named_children[0]))]
    return [_listed(one, found) for one in part.named_children if one.child_by_field_name("name") is not None]


def _listed(part, found):
    name, alias = part.child_by_field_name("name"), part.child_by_field_name("alias")
    return found.text(name), found.text(alias or name)
