"""What is told about one function that was found."""

from search.examples import example_call, import_line

MAX_SIGNATURE, MAX_DOC = 260, 220


def describe(index, row, file, with_import=False):
    """file: the one being edited; the example call is taken from as near to it as possible."""
    owner_class = f"{row['parent']}." if row["parent"] else ""
    project = index.projects[row["project"]]
    call = example_call(project, row["id"], file)
    return {
        "project": row["project"],
        "symbol": f"{row['path']}#{owner_class}{row['name']}",
        "line": row["line"],
        "signature": row["signature"][:MAX_SIGNATURE],
        "doc": row["doc"][:MAX_DOC],
        "exported": bool(row["exported"]),
        "used_by_files": row["users"],
        "has_test": bool(row["has_test"]),
        "changes_30d": row["changes_30d"],
        "owner": row["owner"],
        "package": project.components.get(row["component_id"], ""),
        "lines": row["end_line"] - row["line"] + 1,
        "example_call": call,
        "import": _import(project, row, call) if with_import else None,
    }


def _import(project, row, call):
    place = call and call.rpartition(" ")[0]
    return import_line(project, row["name"], place) if row["exported"] else None
