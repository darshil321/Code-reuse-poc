"""The functions of a project as they are stored."""

SCHEMA_VERSION = 5
COLUMNS = (
    "id",
    "lang",
    "component_id",
    "path",
    "line",
    "end_line",
    "kind",
    "name",
    "parent",
    "exported",
    "in_test_dir",
    "is_test_case",
    "signature",
    "doc",
    "body_hash",
    "users",
    "user_components",
    "has_test",
    "changes_30d",
    "owner",
)


def load_rows(connection, columns=COLUMNS):
    """Every reusable symbol. The overload lines of one function become one row."""
    query = f"""select {",".join(columns)} from symbol
                where kind in ('function','class','value_fn','method') and is_test_case=0 order by id"""
    first = {}
    for values in connection.execute(query):
        row = dict(zip(columns, values))
        key = (row["path"], row["name"], row["parent"])
        first[key] = _joined(first[key], row) if key in first else row
    return list(first.values())


def _joined(seen, row):
    return {
        **seen,
        "users": max(seen["users"], row["users"]),
        "doc": seen["doc"] or row["doc"],
        "end_line": max(seen["end_line"], row["end_line"]),
        "has_test": seen["has_test"] | row["has_test"],
    }
