"""graph.py list and stats as commands."""


def test_graph_list_and_stats(run):
    assert "commits behind: 0" in run("graph.py", "list")[1]
    assert "symbols by language" in run("graph.py", "stats", "shop")[1]
    assert run("graph.py", "stats")[0] == 2
    assert "not indexed" in run("graph.py", "stats", "nope")[1]
