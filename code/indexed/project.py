"""One indexed project: its functions, its links and its files."""

from functools import cached_property

from bring.feature.files import Files
from indexed.arrays import IndexOutdated, load_arrays, open_read_only
from indexed.rows import SCHEMA_VERSION, load_rows
from indexed.source import Source
from indexed.uses import ANY_LINK, SURE_CALLS, links_in_database, uses
from settings import conf


class Project:
    """No file or process stays open per project, so hundreds of them can be loaded together."""

    def __init__(self, name, model_name):
        self.name, self._database = name, conf.db(name)
        connection = open_read_only(self._database)
        try:
            if connection.execute("pragma user_version").fetchone()[0] != SCHEMA_VERSION:
                raise IndexOutdated(f"{name} was indexed by another version: index it again with graph.py add")
            written_for, self.sha = connection.execute("select name,sha from repo").fetchone()
            if written_for != name:  # Core.db and core.db are one file on many disks
                raise IndexOutdated(
                    f"the index of {name} belongs to {written_for}: index one of them under another name"
                )
            self.build = connection.execute("select id from build").fetchone()[0]
            self.rows = [{**row, "project": name} for row in load_rows(connection)]
            self.components = dict(connection.execute("select id,name from component"))
        finally:
            connection.close()
        self._model_name = model_name
        self.source = Source(conf.root(name), self.sha, branch=conf.branch(name))

    @property
    def functions(self):
        return len(self.rows)

    @property
    def at_hand(self):
        """The source when reading it takes no time. Here it always is; in the shared index only of repos on this machine."""
        return self.source

    def package_of(self, row):
        return self.components.get(row["component_id"], "")

    def exports_of(self, path):
        return [row["name"] for row in self.rows if row["path"] == path and row["exported"] and not row["parent"]]

    def calls_of(self, symbol):
        """(file, line, certainty) of places that call a function; without a sure one, of anything that points at it."""
        return self.query(SURE_CALLS, symbol) or self.query(ANY_LINK, symbol)

    def uses_of(self, symbol, depth):
        return uses(lambda targets: links_in_database(self.query, targets), symbol, depth)

    @cached_property
    def files(self):
        """Only made for projects that code is taken from or brought to."""
        return Files(self.source.paths(), self.source.raw)

    def arrays(self):
        """Read from disk each time: the search index keeps them joined, a second copy would only cost memory."""
        return load_arrays(conf.vectors(self.name), self.rows, self._model_name, self.build)

    def is_current(self):
        """False once the project has been indexed again or its repo has moved."""
        followed = self.source.root, self.source.branch
        return followed == (conf.root(self.name), conf.branch(self.name)) and bool(self.query("select 1"))

    def query(self, sql, *values):
        """Nothing when the project was indexed again since it was loaded: the ids of `rows` mean something else there."""
        connection = open_read_only(self._database)
        try:
            connection.execute("begin")  # both reads see the same file
            if connection.execute("select id from build").fetchone() != (self.build,):
                return []
            return connection.execute(sql, values).fetchall()
        finally:
            connection.close()
