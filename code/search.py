"""All indexed projects as one searchable whole: word indexes, meaning vectors, and the ranked list each signal gives."""
from collections import Counter, defaultdict

import numpy as np

import sharing
from bm25 import BM25, join
from text import name_key, tokens

LIST_LENGTH = 200
EXACT_NAME_LENGTH = 50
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
        self._size_penalty = np.sqrt(8 + np.sqrt(chars))
        self._language = np.array([row["lang"] for row in self.rows], dtype=object)
        self._place = {project.name: i for i, project in enumerate(projects)}
        self._project = np.repeat(np.arange(len(projects)), [len(project.rows) for project in projects])
        self._by_name, self._by_symbol = defaultdict(list), defaultdict(list)
        for i, row in enumerate(self.rows):
            self._by_name[name_key(row["name"])].append(i)
            self._by_symbol[(row["project"], row["path"], row["name"])].append(i)

    def _stack(self, arrays, side):
        empty = np.zeros((0, self.embedder.size), np.float32)
        return np.concatenate([empty, *(part[side].astype(np.float32) for part in arrays)])

    def lookup(self, project, path, name):
        return [self.rows[i] for i in self._by_symbol.get((project, path, name), ())]

    def exported(self, project, name, module=""):
        """path#name of what `project` exports as `name`; the one in the file that `module` ends with comes first."""
        end = module.rstrip("/").split("/")[-1]
        found = [row for row in self.projects[project].rows if row["exported"] and not row["in_test_dir"]
                 and (row["name"] == name or name == "default" and end and sharing.file_name(row["path"]) == end)]
        found.sort(key=lambda row: (sharing.file_name(row["path"]) != end, -row["users"]))
        return [f"{row['path']}#{row['name']}" for row in found]

    def allowed(self, projects, hide=(), language=None):
        """Which rows may be returned. hide: (project, path, name) of functions to leave out."""
        mask = np.isin(self._project, [self._place[name] for name in projects])
        if language is not None:
            mask &= self._language == language
        mask[[i for symbol in hide for i in self._by_symbol.get(symbol, ())]] = False
        return mask

    def _top(self, scores, allowed, count=LIST_LENGTH):
        scores = np.where(allowed, scores, -np.inf)
        count = min(count, len(scores))
        if not count:
            return []
        head = np.argpartition(-scores, count - 1)[:count]
        head = head[np.lexsort((head, -scores[head]))]
        return [int(i) for i in head if scores[i] > 0]

    def by_words(self, text, allowed):
        return self._top(self.by_field.score(Counter(tokens(text))), allowed)

    def by_code(self, code, allowed):
        """Functions that use the same identifiers as a piece of code."""
        return self._top(self.by_identifier.score(Counter(set(tokens(code)))) / self._size_penalty, allowed)

    def by_exact_name(self, names, allowed):
        hits = {i for name in names for i in self._by_name.get(name_key(name), ()) if allowed[i]}
        return sorted(hits, key=lambda i: (-self.rows[i]["users"] * (1 + self.rows[i]["exported"]), i))[:EXACT_NAME_LENGTH]

    def twins(self, i):
        """The same function in other projects: same name and much the same code. Two `handler`s are not twins."""
        row = self.rows[i]
        named = [j for j in self._by_name[name_key(row["name"])] if self.rows[j]["project"] != row["project"]]
        return frozenset(j for j in named if self.code[j] @ self.code[i] >= TWIN_SIMILARITY)

    def lists(self, request, names, phrases, draft, allowed):
        """One ranked list per signal. ranking.py holds what each is worth."""
        request_vector, draft_vector = self.embedder.embed([request, draft])
        found = {
            "words": self.by_words(request, allowed),
            "request_code": self._top(self.code @ request_vector, allowed),
        }
        for i, phrase in enumerate(phrases):
            found[f"phrase_{i}"] = self.by_words(phrase, allowed)
        if names:
            wanted = Counter(word for name in names for word in set(tokens(name)))
            found["names"] = self._top(self.by_field.score(wanted), allowed)
            found["exact_name"] = self.by_exact_name(names, allowed)
        if draft:
            found["code"] = self.by_code(draft, allowed)
            found["draft_code"] = self._top(self.code @ draft_vector, allowed)
            found["draft_about"] = self._top(self.about @ draft_vector, allowed)
        return found
