"""Where things live. config.json lists the indexed repos; scans/ and dbs/ hold what was read from them.

All three sit next to the code unless CODE_GRAPH_HOME names another folder.
"""

import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


DATA = os.environ.get("CODE_GRAPH_HOME", HERE)
P = DATA + "/config.json"
DEFAULT_PORT = 8765


class UnknownRepo(KeyError):
    def __str__(self):
        return f"{self.args[0]!r} is not indexed: run python3 graph.py add /path/to/repo --name {self.args[0]}"


def load():
    if not os.path.exists(P):
        return {"port": DEFAULT_PORT, "roots": {}, "preload": []}
    with open(P) as handle:
        return json.load(handle)


def port():
    """The one port for the server and everything that calls it: CODE_INDEX_PORT, else config.json, else 8765."""
    return int(os.environ.get("CODE_INDEX_PORT") or load().get("port", DEFAULT_PORT))


def root(repo):
    """The repo's folder. Also the gate that keeps a made-up repo name out of the file paths below."""
    roots = load()["roots"]
    if repo not in roots:
        raise UnknownRepo(repo)
    return roots[repo]


def branch(repo):
    """What is indexed of a repo: "HEAD" after graph.py add, the shared main branch after graph.py sync."""
    return load().get("branches", {}).get(repo, "HEAD")


def followed():
    """Projects indexed at what is checked out in the user's own clone, unmerged commits included: see graph.py follow."""
    return frozenset(load().get("followed", ()))


def private():
    """Projects whose code is never shown to people working on another project."""
    return frozenset(name for group in load().get("private", ()) for name in group["names"])


def copies(repo):
    """Every name under which the repository of `repo` is indexed: two clones can be two projects."""
    origins = load().get("origins", {})
    return {repo} | {name for name, source in origins.items() if source == origins.get(repo)}


def scan(repo):
    return _file("scans", repo, ".pkl")


def db(repo):
    return _file("dbs", repo, ".db")


def vectors(repo):
    return _file("dbs", repo, ".vectors.npz")


def _file(folder, repo, ending):
    root(repo)
    os.makedirs(f"{DATA}/{folder}", exist_ok=True)
    return f"{DATA}/{folder}/{repo}{ending}"
