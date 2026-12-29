"""All indexed projects as one searchable whole."""

from collections import defaultdict

import numpy as np

from indexed.counts import join
from indexed.text import name_key
from parse.scripts.names import file_name
from search.bm25 import BM25

TWIN_SIMILARITY = 0.7


class Index:
    def __init__(self, loaded, embedder):
        """loaded: (project, its arrays) pairs."""
        projects, arrays = [project for project, _ in loaded], [stored for _, stored in loaded]
        self.projects, self.embedder = {project.name: project for project in projects}, embedder
        self.rows = [row for project in projects for row in project.rows]
        self.about, self.code = (self._stack(arrays, side) for side in ("about", "code"))
        self.by_field = BM25(join([part["fields"] for part in arrays]))
        self.by_identifier = BM25(join([part["identifiers"] for part in arrays]), b=0.4)
        chars = np.concatenate([np.zeros(0), *(part["identifier_chars"] for part in arrays)])
        self.size_penalty = np.sqrt(8 + np.sqrt(chars))
        self._language = np.array([row["lang"] for row in self.rows], dtype=object)
        self._place = {project.name: i for i, project in enumerate(projects)}
        self._project = np.repeat(np.arange(len(projects)), [len(project.rows) for project in projects])
        self.by_name, self._by_symbol = defaultdict(list), defaultdict(list)
        for i, row in enumerate(self.rows):
            self.by_name[name_key(row["name"])].append(i)
            self._by_symbol[(row["project"], row["path"], row["name"])].append(i)

    def _stack(self, arrays, side):
        empty = np.zeros((0, self.embedder.size), np.float32)
        return np.concatenate([empty, *(part[side].astype(np.float32) for part in arrays)])

    def allowed(self, projects, hide=(), language=None):
        """Which rows may be returned. hide: (project, path, name) of functions to leave out."""
        mask = np.isin(self._project, [self._place[name] for name in projects])
        if language is not None:
            mask &= self._language == language
        mask[[i for symbol in hide for i in self._by_symbol.get(symbol, ())]] = False
        return mask

    def lookup(self, project, path, name):
        return [self.rows[i] for i in self._by_symbol.get((project, path, name), ())]

    def exported(self, project, name, module=""):
        """path#name of what `project` exports as `name`; the one in the file that `module` ends with comes first."""
        end = module.rstrip("/").split("/")[-1]

        def is_meant(row):
            is_default = name == "default" and end and file_name(row["path"]) == end
            return row["exported"] and not row["in_test_dir"] and (row["name"] == name or is_default)

        found = [row for row in self.projects[project].rows if is_meant(row)]
        found.sort(key=lambda row: (file_name(row["path"]) != end, -row["users"]))
        return [f"{row['path']}#{row['name']}" for row in found]

    def twins(self, i):
        """The same function in other projects: same name and much the same code. Two `handler`s are not twins."""
        row = self.rows[i]
        named = [j for j in self.by_name[name_key(row["name"])] if self.rows[j]["project"] != row["project"]]
        return frozenset(j for j in named if self.code[j] @ self.code[i] >= TWIN_SIMILARITY)
