"""The shared index as one question sees it. It answers what search/index.py answers, but keeps only what was found."""

from collections import namedtuple

from indexed.words.word_arrays import field_counts
from search.examples import meant_by
from search.index import TWIN_SIMILARITY
from spanner.searching import lists
from spanner.store.lookups import Scope

Allowed = namedtuple("Allowed", "projects hide lang")


class SharedIndex:
    def __init__(self, reader, catalogue, embedder):
        self.projects, self.corpus, self.embedder = catalogue.projects, catalogue.corpus, embedder
        self.rows = {}  # {id: function} of all that this question has met
        self._counted = {}
        self._reader, self._catalogue = reader, catalogue

    def others(self, repo):
        """The projects whose code may be shown to somebody working on `repo`."""
        origin = self.projects[repo].origin
        return [name for name, one in self.projects.items() if not one.is_private and one.origin != origin]

    def allowed(self, projects, hide=(), language=None):
        return Allowed(frozenset(projects), frozenset(hide), language)

    def ranked_lists(self, question, allowed):
        return lists.ranked_lists(self, question, allowed)

    def by_code(self, code, allowed):
        return lists.similar_code(self, code, allowed)

    def look_up(self, lookups, allowed):
        """{signal: ids, best first}. Nothing is looked up for a list without words or names."""
        wanted = [lookup for lookup in lookups if len(lookup[-1]) and allowed.projects]
        approximate = self._catalogue.has_meaning_indexes
        found = self._reader.search(wanted, self._scope(allowed), approximate) if wanted else {}
        self._keep(self._reader.functions(sorted({id_ for ids in found.values() for id_ in ids} - self.rows.keys())))
        return {signal: [id_ for id_ in ids if self._may_show(id_, allowed)] for signal, ids in found.items()}

    def counted(self, id_):
        """The weighted words of a function. Kept, because one function is often in several lists."""
        if id_ not in self._counted:
            self._counted[id_] = field_counts(self.rows[id_])
        return self._counted[id_]

    def _scope(self, allowed):
        if len(allowed.projects) == 1:
            return Scope(next(iter(allowed.projects)), (), allowed.lang)
        return Scope(None, tuple(self._catalogue.names - allowed.projects), allowed.lang)

    def _may_show(self, id_, allowed):
        """Looks at the project again: one that was published a moment ago was not known yet when the question was asked."""
        row = self.rows.get(id_)
        return bool(row) and row["project"] in allowed.projects and _place(row) not in allowed.hide

    def _keep(self, rows):
        self.rows.update({row["id"]: {**row, "project": row["repo"]} for row in rows})
        return [self.rows[row["id"]] for row in rows]

    def lookup(self, project, symbol):
        """The functions that path#name or path#Class.name means."""
        path, _, name = symbol.partition("#")
        return self._keep(self._reader.functions_at(project, path, name.split(".")[-1]))

    def exported(self, project, name, module=""):
        """path#name of what `project` exports as `name`; the one in the file that `module` ends with comes first."""
        file_name = module.rstrip("/").split("/")[-1] if name == "default" else ""
        return meant_by(self._reader.functions_named(project, name, file_name), name, module)

    def twins(self, id_):
        """The same function in other projects, among those that were found."""
        return frozenset(self._reader.twins(id_, sorted(self.rows.keys() - {id_}), TWIN_SIMILARITY))


def _place(row):
    return row["project"], row["path"], row["name"]
