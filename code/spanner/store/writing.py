"""Write to the shared index, many rows at a time."""

import base64
from concurrent.futures import ThreadPoolExecutor

from google.cloud.spanner_v1 import COMMIT_TIMESTAMP, KeySet
from google.cloud.spanner_v1 import param_types as types

# Spanner takes 80,000 changes and 100 MB at once. A row counts once per column, and again in every index.
ROWS_AT_ONCE = {"functions": 500, "links": 2000}
SIDE_BY_SIDE = 8


class Writer:
    def __init__(self, database):
        self._database = database

    def write_repo(self, entry):
        """entry: {column: value}. What it leaves out stays as it is."""
        entry = {**entry, "published_at": COMMIT_TIMESTAMP}
        if "words" in entry:  # the library takes bytes only like this
            entry["words"] = base64.b64encode(entry["words"])
        with self._database.batch() as batch:
            batch.insert_or_update("repos", tuple(entry), [tuple(entry.values())])

    def write(self, table, rows):
        """rows: dictionaries with the same columns."""

        def write_some(some):
            with self._database.batch() as batch:
                batch.insert_or_update(table, tuple(some[0]), [tuple(row.values()) for row in some])

        self._side_by_side(write_some, table, rows)

    def delete(self, table, keys):
        def delete_some(some):
            with self._database.batch() as batch:
                batch.delete(table, KeySet(keys=some))

        self._side_by_side(delete_some, table, keys)

    def _side_by_side(self, work, table, items):
        size = ROWS_AT_ONCE[table]
        with ThreadPoolExecutor(SIDE_BY_SIDE) as at_once:
            list(at_once.map(work, (items[start : start + size] for start in range(0, len(items), size))))

    def forget_repo(self, name):
        with self._database.batch() as batch:
            batch.delete("repos", KeySet(keys=[(name,)]))

    def digests(self, repo):
        """{id: digest} of the functions that are there."""
        return dict(self._starting_with("select id, digest from functions where starts_with(id, @beginning)", repo))

    def link_keys(self, repo):
        return {
            tuple(row)
            for row in self._starting_with("select target, id from links where starts_with(target, @beginning)", repo)
        }

    def _starting_with(self, sql, repo):
        with self._database.snapshot() as snapshot:
            return list(snapshot.execute_sql(sql, {"beginning": f"{repo}:"}, {"beginning": types.STRING}))
