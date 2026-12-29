"""Read from the shared index."""

import base64

from spanner.schema.make import has_meaning_indexes
from spanner.store.links import Links
from spanner.store.question import Question

ABOUT_A_FUNCTION = (
    "id, repo, lang, path, line, end_line, kind, name, parent, exported, in_test_dir, signature, doc, users, has_test, "
    "changes_30d, owner, package, file_name, identifiers, identifier_chars"
)


class Reader(Links):
    def repos(self):
        """Also those that are being published for the first time; they have no build yet."""
        columns = "name, origin, commit, is_private, functions, model, build"
        return self._rows(f"select {columns} from repos", columns)

    def words_of(self, repos):
        """{repo: its packed word counts}"""
        found = self._rows("select name, words from repos where name in unnest(@names)", "name, words", names=repos)
        return {row["name"]: base64.b64decode(row["words"]) for row in found}

    def search(self, lookups, scope, approximate):
        """{signal: ids, best first}"""
        question = Question(lookups, scope, approximate)
        with self._database.snapshot() as snapshot:
            found = sorted(snapshot.execute_sql(question.sql, question.values, question.types))
        return {one.signal: [id_ for signal, _, id_ in found if signal == one.signal] for one in lookups}

    def has_meaning_indexes(self):
        return has_meaning_indexes(self._database)

    def functions(self, ids):
        return self._functions("id in unnest(@ids)", ids=ids)

    def functions_at(self, repo, path, name):
        return self._functions("repo = @repo and path = @path and name = @name", repo=repo, path=path, name=name)

    def functions_named(self, repo, name, file_name):
        """What `repo` declares as `name`, and what is in files that people call `file_name`."""
        meant = "repo = @repo and (name = @name or file_name = @file_name)"
        return self._functions(meant, "@{force_index=functions_by_place}", repo=repo, name=name, file_name=file_name)

    def exports_of(self, repo, path):
        """Names of what a file exports, in the order of the file."""
        sql = """select name from functions where repo = @repo and path = @path and exported and parent = ''
                 order by line, id"""
        return [row["name"] for row in self._rows(sql, "name", repo=repo, path=path)]

    def _functions(self, condition, hint="", **values):
        sql = f"select {ABOUT_A_FUNCTION} from functions{hint} where {condition} order by id"
        return self._rows(sql, ABOUT_A_FUNCTION, **values)

    def twins(self, id_, candidates, similarity):
        """Which candidates have the same name as a function and much the same code, in another repo."""
        sql = f"""select b.id from functions a join functions b on b.name_key = a.name_key and b.repo != a.repo
                  where a.id = @id and b.id in unnest(@candidates) and dot_product(a.code, b.code) >= {similarity}"""
        return [row["id"] for row in self._rows(sql, "id", id=id_, candidates=candidates)]
