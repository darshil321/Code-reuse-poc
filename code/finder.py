"""find_existing: from a request to a short list of functions that may already do the job."""
import os
import re
import threading
import time

import conf
import extract
import models
import ranking
import taking
from project import IndexChanging, Project
from search import Index
from text import words

MAX_RESULTS = 200
NEAR_COPY_CANDIDATES = 40
NEAR_COPY_LINES = 200
GRAM = 4
IMPORT_LINES = 5  # results of the own project that say how to import them
MIN_GRAMS = 5
PASSAGE_FIELD_CHARS = 300
PASSAGE_CODE_CHARS = 900
READ_ATTEMPTS, READ_PAUSE = 3, 0.3
TYPE_KINDS = ("class", "struct", "type", "interface")


def language_of(file):
    """None for a file in no known language, which searches them all."""
    return extract.FAMILY.get(extract.lang_of(file))


def others(index, repo):
    """The projects whose code may be shown to somebody working on `repo`."""
    hidden = conf.private() | conf.copies(repo)
    return [name for name in index.projects if name not in hidden]


def import_line(project, name, call):
    """How the file of an example call imports `name`, when that line works in any file of the project."""
    if not call:
        return None
    path = call.rpartition(":")[0]
    found = extract.extract(path, "\n".join(project.source.lines(path)).encode()) if extract.lang_of(path) else None
    for module, one, local in (found or {}).get("imports", ()):
        if one == name and local == name and not module.startswith("."):
            return f"import {{ {name} }} from '{module}'" if extract.FAMILY[extract.lang_of(path)] == "typescript" else f"from {module} import {name}"
    return None


def example_call(project, symbol, near):
    """A place that really calls the function, as close as possible to the file being edited."""
    sure = """select src_file,line,confidence from edge where dst_symbol=? and kind='calls'
              and confidence!='guess' and src_file not like '%test%' limit 60"""
    anything = "select src_file,line,confidence from edge where dst_symbol=? limit 20"
    calls = project.query(sure, symbol) or project.query(anything, symbol)
    if not calls:
        return None
    file, line, certainty = max(calls, key=lambda call: len(os.path.commonprefix([call[0], near])))
    return f"{file}:{line or 1} ({certainty})"


def grams(source, language):
    comments = r"//.*|/\*.*?\*/|#.*|\"\"\".*?\"\"\""
    bare = re.sub(comments, "", source, flags=re.S if language == "python" else 0)
    parts = re.findall(r"[A-Za-z_]\w*|\d+|[^\s\w]", bare)
    return {tuple(parts[i : i + GRAM]) for i in range(len(parts) - GRAM + 1)}


class Finder:
    """Keeps the loaded projects and models. Safe to use from several threads."""

    def __init__(self, embedder=None, reranker=None):
        self.embedder = embedder or models.Embedder()
        self.reranker = reranker
        self._index = Index([], self.embedder)
        self._loading = threading.Lock()
        self._problems = {}

    def load(self, names):
        """Search over exactly these projects from now on. Returns {name: exception} for those that could not be loaded.

        Projects that did not change are kept. Questions asked meanwhile are answered from the old index.
        """
        with self._loading:
            return self._load(names)

    def _load(self, names):
        loaded, problems = [], {}
        for name in dict.fromkeys(names):
            try:
                loaded.append(self._read(name))
            except Exception as problem:  # one damaged project must not cost the others; the caller reports it
                problems[name] = problem
        self._index, self._problems = Index(loaded, self.embedder), problems
        return problems

    def _read(self, name):
        """(project, arrays). Reads again when the files were replaced in between."""
        for attempt in range(READ_ATTEMPTS):
            try:
                known = self._index.projects.get(name)
                if known is None or not known.is_current():
                    known = Project(name, self.embedder.name)
                return known, known.arrays()
            except IndexChanging:
                if attempt == READ_ATTEMPTS - 1:
                    raise
                time.sleep(READ_PAUSE)

    def index(self, repo):
        """The search index, with `repo` in it."""
        if repo not in self._index.projects:
            with self._loading:
                if repo not in self._index.projects:
                    self._add(repo)
        return self._index

    def _add(self, repo):
        problem = self._problems.get(repo)
        if problem is None:  # else it failed before; load() looks at it again when something was indexed
            problem = self._load([*self._index.projects, repo]).get(repo)
        if problem:
            raise problem

    def _passage(self, index, row):
        code = index.projects[row["project"]].source.code(row, limit=PASSAGE_CODE_CHARS)[:PASSAGE_CODE_CHARS]
        return f"{row['path']}\n{row['signature'][:PASSAGE_FIELD_CHARS]}\n{row['doc'][:PASSAGE_FIELD_CHARS]}\n{code}"

    def _relevance(self, index, question, ranked, patience):
        if self.reranker is None:
            return {}
        scores = self.reranker.score(question, [self._passage(index, index.rows[i]) for i in ranked], patience)
        return {} if scores is None else dict(zip(ranked, map(float, scores)))

    def rank(self, index, request, file, names, phrases, draft, allowed):
        """Returns (rows best first, confidence in the first one)."""
        with_terms = bool(names or phrases or draft)
        weights = ranking.WITH_TERMS if with_terms else ranking.REQUEST_ONLY
        setting = ranking.RERANK_WITH_TERMS if with_terms else ranking.RERANK_REQUEST_ONLY
        lists = index.lists(request, names, phrases, draft, allowed)
        merged = ranking.merge(lists, weights)
        head = ranking.order(merged)[: ranking.FUSED_DEPTH]
        scores = {i: merged[i] * ranking.prior(index.rows[i], file) for i in head}
        if not scores:
            return [], None
        ranked = ranking.order(scores)
        described = ". ".join([" ".join(words(name) for name in names), *phrases]) if names or phrases else request
        relevance = self._relevance(index, described, ranked[: setting["window"]], setting["patience"])
        if relevance:
            ranked = ranking.rerank(ranked, relevance, setting["weight"])
        return ranked, ranking.confidence(ranked[0], scores, lists, relevance, index.twins(ranked[0]))

    def find(self, repo, todo, file="", names=(), phrases=(), draft="", hide=(), k=8, lang=None, scope="project"):
        """scope: "project" searches `repo` itself, "others" every other project that is not private.

        hide: (path, name) in `repo`, or (project, path, name).
        """
        index = self.index(repo)
        names, phrases = [name for name in names if name.strip()], [phrase for phrase in phrases if phrase.strip()]
        projects = [repo] if scope == "project" else others(index, repo)
        hidden = [tuple(symbol) if len(symbol) == 3 else (repo, *symbol) for symbol in hide]
        allowed = index.allowed(projects, hidden, lang or language_of(file))
        near = file if scope == "project" else ""  # the same folder name in another project means nothing
        ranked, confidence = self.rank(index, todo, near, names, phrases, draft, allowed)
        results = [self._describe(index, index.rows[i], near, scope == "project" and place < IMPORT_LINES) for place, i in enumerate(ranked[: min(k, MAX_RESULTS)])]
        return [{**result, "match": confidence if place == 0 else None} for place, result in enumerate(results)]

    def _describe(self, index, row, file, with_import=False):
        owner_class = f"{row['parent']}." if row["parent"] else ""
        project = index.projects[row["project"]]
        call = example_call(project, row["id"], file)
        return {
            "project": row["project"],
            "symbol": f"{row['path']}#{owner_class}{row['name']}",
            "line": row["line"],
            "signature": row["signature"][:260],
            "doc": row["doc"][:220],
            "exported": bool(row["exported"]),
            "used_by_files": row["users"],
            "has_test": bool(row["has_test"]),
            "changes_30d": row["changes_30d"],
            "owner": row["owner"],
            "package": project.components.get(row["component_id"], ""),
            "lines": row["end_line"] - row["line"] + 1,
            "example_call": call,
            "import": import_line(project, row["name"], call and call.rpartition(" ")[0]) if row["exported"] and with_import else None,
        }

    def near_copy(self, repo, src, lang, hide=(), top=NEAR_COPY_CANDIDATES):
        """The three existing functions whose text is closest to `src`, as (share of shared 4-grams, path#name)."""
        index = self.index(repo)
        mine = grams(src, lang)
        if len(mine) <= MIN_GRAMS:
            return []
        found = []
        source = index.projects[repo].source
        for i in index.by_code(src, index.allowed([repo], [(repo, *pair) for pair in hide], lang))[:top]:
            row = index.rows[i]
            if row["kind"] in TYPE_KINDS:
                continue
            theirs = grams(source.code(row, NEAR_COPY_LINES), lang)
            if len(theirs) > MIN_GRAMS:
                share = len(mine & theirs) / len(mine | theirs)
                found.append((round(share, 2), f"{row['path']}#{row['name']}"))
        return sorted(found, reverse=True)[:3]

    def show(self, repo, symbol):
        path, _, name = symbol.partition("#")
        index = self.index(repo)
        source = index.projects[repo].source
        return [{**row, "code": source.code(row)} for row in index.lookup(repo, path, name.split(".")[-1])]

    def take(self, repo, project, symbol, **options):
        """Code of any project that may be used in `repo`; see taking.take."""
        index = self.index(repo)
        if project != repo and project not in others(index, repo):
            raise LookupError(f"{project!r} is not a project whose code can be used here")
        return taking.take(index, repo, project, symbol, **options)

    def status(self, repo):
        index = self.index(repo)
        project = index.projects[repo]
        return {
            "repo": repo,
            "indexed_commit": project.sha,
            "commits_behind": project.source.commits_behind(),
            "reranker": self.reranker is not None,
            "functions": len(project.rows),
            "projects": len(index.projects),
        }
