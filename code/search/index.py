"""All indexed projects as one searchable whole."""

from collections import defaultdict

import numpy as np

from indexed.words.counts import join
from indexed.words.text import name_key
from search import signals
from search.bm25 import BM25
from search.examples import meant_by
from settings import conf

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

    def ranked_lists(self, question, allowed):
        return signals.ranked_lists(self, question, allowed)

    def by_code(self, code, allowed):
        """Functions that use the same identifiers as a piece of code."""
        return signals.by_code(self, code, allowed)

    def others(self, repo):
        """The projects whose code may be shown to somebody working on `repo`."""
        hidden = conf.private() | conf.copies(repo)
        return [name for name in self.projects if name not in hidden]

    def allowed(self, projects, hide=(), language=None):
        """Which rows may be returned. hide: (project, path, name) of functions to leave out."""
        mask = np.isin(self._project, [self._place[name] for name in projects])
        if language is not None:
            mask &= self._language == language
        mask[[i for symbol in hide for i in self._by_symbol.get(symbol, ())]] = False
        return mask

    def lookup(self, project, symbol):
        """The functions that path#name or path#Class.name means."""
        path, _, name = symbol.partition("#")
        return [self.rows[i] for i in self._by_symbol.get((project, path, name.split(".")[-1]), ())]

    def exported(self, project, name, module=""):
        """path#name of what `project` exports as `name`; the one in the file that `module` ends with comes first."""
        return meant_by(self.projects[project].rows, name, module)

    def twins(self, i):
        """The same function in other projects: same name and much the same code. Two `handler`s are not twins."""
        row = self.rows[i]
        named = [j for j in self.by_name[name_key(row["name"])] if self.rows[j]["project"] != row["project"]]
        return frozenset(j for j in named if self.code[j] @ self.code[i] >= TWIN_SIMILARITY)
