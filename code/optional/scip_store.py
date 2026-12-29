"""The call links in the index: the guessed ones to compare with, and the exact ones to add."""

from collections import defaultdict

COLUMNS = "kind,repo,sha,lang,src_component,src_file,src_symbol,dst_symbol,dst_component,how,confidence,line"


def guessed_links(connection, files):
    """{how: links} of the guesses in these files."""
    guessed = defaultdict(set)
    query = "select src_file,src_symbol,dst_symbol,how from edge where kind='calls' and how!='scip'"
    for file, user, target, how in connection.execute(query):
        if file in files:
            guessed[how].add((file, user, target))
    return guessed


def store_links(connection, repo, calls):
    commit = connection.execute("select sha from repo").fetchone()[0]
    of_function = dict(connection.execute("select id,component_id from symbol"))
    of_file = dict(connection.execute("select path,component_id from symbol"))
    rows = [
        (
            "calls",
            repo,
            commit,
            "typescript",
            of_file.get(file),
            file,
            user,
            target,
            of_function[target],
            "scip",
            "exact",
            line,
        )
        for (file, user, target), line in calls.items()
    ]
    with connection:
        connection.execute("delete from edge where how='scip'")
        connection.executemany(f"insert into edge({COLUMNS}) values({','.join('?' * 12)})", rows)
