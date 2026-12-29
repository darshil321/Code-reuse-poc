"""find_existing: from a request to a short list of functions that may already do the job."""

from bring.taking import take
from meaning import embedding
from parse.file_kinds import family_of
from search.describe import describe
from search.loading import LoadedProjects
from search.near_copy import near_copies
from search.rank import rank
from search.signals import Question
from settings import conf

MAX_RESULTS = 200
IMPORT_LINES = 5  # results of the own project that say how to import them


class Finder(LoadedProjects):
    """The loaded projects, and every question that can be asked about them."""

    def __init__(self, embedder=None, reranker=None):
        super().__init__(embedder or embedding.Embedder())
        self.reranker = reranker

    def find(self, repo, todo, file="", names=(), phrases=(), draft="", hide=(), k=8, lang=None, scope="project"):
        """scope: "project" searches `repo` itself, "others" every other project that is not private.

        hide: (path, name) in `repo`, or (project, path, name).
        """
        index, in_own_project = self.index(repo), scope == "project"
        question = Question(todo, _not_blank(names), _not_blank(phrases), draft)
        hidden = [tuple(symbol) if len(symbol) == 3 else (repo, *symbol) for symbol in hide]
        allowed = index.allowed([repo] if in_own_project else _others(index, repo), hidden, lang or family_of(file))
        near = file if in_own_project else ""  # the same folder name in another project means nothing
        ranked, confidence = rank(index, self.reranker, question, near, allowed)
        results = [
            describe(index, index.rows[i], near, in_own_project and place < IMPORT_LINES)
            for place, i in enumerate(ranked[: min(k, MAX_RESULTS)])
        ]
        return [{**result, "match": confidence if place == 0 else None} for place, result in enumerate(results)]

    def near_copy(self, repo, src, lang, **options):
        return near_copies(self.index(repo), repo, src, lang, **options)

    def show(self, repo, symbol):
        path, _, name = symbol.partition("#")
        index = self.index(repo)
        source = index.projects[repo].source
        return [{**row, "code": source.code(row)} for row in index.lookup(repo, path, name.split(".")[-1])]

    def take(self, repo, project, symbol, **options):
        """Code of any project that may be used in `repo`; see bring/taking.py."""
        index = self.index(repo)
        if project != repo and project not in _others(index, repo):
            raise LookupError(f"{project!r} is not a project whose code can be used here")
        return take(index, repo, project, symbol, **options)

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


def _not_blank(texts):
    return [text for text in texts if text.strip()]


def _others(index, repo):
    """The projects whose code may be shown to somebody working on `repo`."""
    hidden = conf.private() | conf.copies(repo)
    return [name for name in index.projects if name not in hidden]
