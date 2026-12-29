"""Reading files out of git."""

import threading

from indexed.readers import Readers
from indexed.source import Source
from testing.repos import make_repo, run_git


def test_only_a_few_git_processes_stay_open(tmp_path):
    readers, sources = Readers(limit=2), []
    for name in "abcd":
        root = make_repo(tmp_path / name, {"f.txt": f"text of {name}\n"})
        sources.append(Source(str(root), run_git(root, "rev-parse", "HEAD").strip(), readers))
    assert [source.lines("f.txt")[0] for source in sources] == [f"text of {name}" for name in "abcd"]
    assert len(readers._running) == 2
    assert sources[0].lines("missing.txt") == () and sources[0].lines("a\nb") == ()
    wrong = []

    def ask(source, expected):
        for _ in range(20):
            if source._read("f.txt")[0] != expected:
                wrong.append(expected)

    threads = [
        threading.Thread(target=ask, args=(source, f"text of {name}")) for name, source in zip("abcd" * 3, sources * 3)
    ]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert wrong == [] and len(readers._running) <= 2
    readers.close()
