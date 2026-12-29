"""graph.py list and stats."""

from indexed.arrays import open_read_only
from indexed.source import Source
from indexed.state import indexed_commit
from meaning.specs import EMBEDDER
from settings import conf


def show_list():
    for name, root in conf.load()["roots"].items():
        commit = indexed_commit(name, EMBEDDER.name)
        if commit is None:
            print(name, root, "not indexed, or by another version of this tool: run graph.py sync or add")
        else:
            print(name, root, "indexed at", commit[:12], "commits behind:", _behind(name, root, commit), *_notes(name))


def _behind(name, root, commit):
    behind = Source(root, commit, branch=conf.branch(name)).commits_behind()
    return "unknown" if behind is None else behind


def _notes(name):
    notes = ["private"] if name in conf.private() else []
    return notes + (["follows your clone"] if name in conf.followed() else [])


def show_stats(name):
    connection = open_read_only(conf.db(name))

    def query(sql):
        return connection.execute(sql).fetchall()

    print("components by kind", query("select kind,count(*) from component group by 1 order by 2 desc"))
    print("symbols by language", query("select lang,count(*) from symbol group by 1"))
    print("links by origin", query("select kind,how,confidence,count(*) from edge group by 1,2,3 order by 4 desc"))
    documented = "select round(100.0*avg(doc!=''),1)||'%' from symbol where exported=1 and in_test_dir=0"
    print("exported with a doc comment", query(documented))
