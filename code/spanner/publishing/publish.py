"""Bring the shared index up to date with the one on this machine."""

from indexed.arrays import open_read_only
from indexed.state import indexed_commit
from meaning.specs import EMBEDDER
from projects.git import SyncError
from settings import conf
from spanner.publishing.functions import functions_of
from spanner.publishing.links import links_of
from spanner.publishing.words import packed_words


def publish_what_changed(reader, writer, only=None):
    """Every ready project that is not in the shared index as it is here. Returns the problems, one text per project."""
    shared, problems = {repo["name"]: repo for repo in reader.repos()}, []
    for repo in [only] if only else conf.load()["preload"]:
        try:
            if not _is_settled(repo, shared.get(repo)):
                publish(writer, repo, shared.get(repo))
        except Exception as problem:  # one project must not hold up the others; the next run tries it again
            problems.append(f"{repo}: {problem}")
    return problems


def _is_settled(repo, shared):
    return bool(shared) and shared["build"] == _build(repo) and (shared["is_private"] or repo not in conf.private())


def publish(writer, repo, shared):
    """shared: what the shared index says about this project, or None. Until the last step it goes on saying that."""
    entry, build, commit = _entry(repo, shared), _build(repo), indexed_commit(repo, EMBEDDER.name)
    if commit is None:
        raise SyncError("its index has to be made again first: run graph.py add or sync")
    before = {**entry, **(shared or {}), "is_private": entry["is_private"]}
    if before != shared:
        writer.write_repo(before)  # private from here on, before any new code can be found
    functions, ids = functions_of(repo)
    written, gone = _bring_functions(writer, repo, functions)
    links = _bring_links(writer, repo, links_of(repo, ids))
    words = packed_words(repo)
    writer.write_repo({**entry, "commit": commit, "functions": len(functions), "words": words, "build": build})
    print(f"{repo}: {written} functions sent, {gone} taken out, {links} links changed", flush=True)


def _entry(repo, shared):
    origin = conf.load().get("origins", {}).get(repo, "")
    if shared and shared["origin"] != origin:
        raise SyncError(
            f"the shared index has another project of this name, {shared['origin']}: index yours under another name"
        )
    is_private = repo in conf.private() or bool(shared and shared["is_private"])
    return {"name": repo, "origin": origin, "is_private": is_private, "functions": 0, "model": EMBEDDER.name}


def _bring_functions(writer, repo, functions):
    """(how many were sent, how many are gone)"""
    there = writer.digests(repo)
    new = [row for row in functions if there.get(row["id"]) != row["digest"]]
    return _bring(writer, "functions", new, {(id_,) for id_ in there} - {(row["id"],) for row in functions})


def _bring_links(writer, repo, links):
    there = writer.link_keys(repo)
    new = [row for row in links if (row["target"], row["id"]) not in there]
    return sum(_bring(writer, "links", new, there - {(row["target"], row["id"]) for row in links}))


def _bring(writer, table, new, gone):
    writer.write(table, new)
    writer.delete(table, sorted(gone))
    return len(new), len(gone)


def _build(repo):
    """The id of the run that made the index on this machine."""
    connection = open_read_only(conf.db(repo))
    try:
        return connection.execute("select id from build").fetchone()[0]
    finally:
        connection.close()
