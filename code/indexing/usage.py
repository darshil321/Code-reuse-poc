"""How much every function is used, tested and changed: what the search later ranks by."""

import subprocess
from collections import Counter, defaultdict, namedtuple

RECENT_SECONDS = 30 * 86400
# {symbol: files}, {symbol: components}, symbols, {path: commits}
Usage = namedtuple("Usage", "users components tested changes")


def count_usage(graph, root):
    usage = Usage(defaultdict(set), defaultdict(set), set(), _recent_changes(root, graph.scan["base"]))
    for edge in graph.edges:
        if not edge.to_symbol or edge.confidence == "guess":
            continue
        if edge.file == graph.symbols.file_of(edge.to_symbol)["path"]:
            continue
        if graph.files[edge.file]["is_case"]:
            usage.tested.add(edge.to_symbol)
        else:
            usage.users[edge.to_symbol].add(edge.file)
            usage.components[edge.to_symbol].add(edge.component)
    return usage


def _recent_changes(root, commit):
    """{path: number of commits} of the 30 days before `commit`."""
    since = int(_log(root, "-1", "--format=%ct", commit)) - RECENT_SECONDS
    listed = _log(root, "--no-merges", "--format=", "--name-only", f"--since={since}", commit)
    return Counter(path for path in listed.splitlines() if path)


def _log(root, *arguments):
    return subprocess.run(["git", "-C", root, "log", *arguments], capture_output=True, text=True).stdout
