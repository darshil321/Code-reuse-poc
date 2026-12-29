"""A stand-in for Spanner: the same questions, answered from memory. Words are counted, as Google's emulator does it."""

import numpy as np

from testing.stand_ins.spanner_links import FakeLinks
from testing.stand_ins.spanner_lists import best, is_in


class FakeSpanner(FakeLinks):
    """Reader and Writer in one."""

    def __init__(self):
        self.tables, self.entries, self.written = {"functions": {}, "links": {}}, {}, []

    def write_repo(self, entry):
        self.entries[entry["name"]] = {"commit": None, "build": None, **self.entries.get(entry["name"], {}), **entry}

    def write(self, table, rows):
        self.written += [(table, row["id"]) for row in rows]
        self.tables[table].update({_key(table, row): row for row in rows})

    def delete(self, table, keys):
        for key in keys:
            self.tables[table].pop(key)

    def forget_repo(self, name):
        self.entries.pop(name)

    def digests(self, repo):
        return {row["id"]: row["digest"] for row in self._functions_of(repo)}

    def link_keys(self, repo):
        return {key for key in self.tables["links"] if key[0].startswith(f"{repo}:")}

    def repos(self):
        return list(self.entries.values())

    def words_of(self, repos):
        return {name: self.entries[name]["words"] for name in repos}

    def has_meaning_indexes(self):
        return False

    def search(self, lookups, scope, approximate):
        rows = [row for row in self.tables["functions"].values() if is_in(scope, row)]
        return {lookup.signal: best(rows, lookup) for lookup in lookups}

    def functions(self, ids):
        return [row for id_ in ids if (row := self.tables["functions"].get((id_,)))]

    def functions_at(self, repo, path, name):
        return [row for row in self._functions_of(repo) if (row["path"], row["name"]) == (path, name)]

    def functions_named(self, repo, name, file_name):
        return [row for row in self._functions_of(repo) if row["name"] == name or row["file_name"] == file_name]

    def twins(self, id_, candidates, similarity):
        one, others = self.functions([id_])[0], self.functions(candidates)
        same = [row for row in others if row["name_key"] == one["name_key"] and row["repo"] != one["repo"]]
        return [row["id"] for row in same if np.dot(row["code"], one["code"]) >= similarity]

    def exports_of(self, repo, path):
        rows = [
            row for row in self._functions_of(repo) if row["path"] == path and row["exported"] and not row["parent"]
        ]
        return [row["name"] for row in sorted(rows, key=lambda row: (row["line"], row["id"]))]

    def _functions_of(self, repo):
        return [row for row in self.tables["functions"].values() if row["repo"] == repo]


def _key(table, row):
    return (row["id"],) if table == "functions" else (row["target"], row["id"])
