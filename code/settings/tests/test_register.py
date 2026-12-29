"""Several programs write config.json at the same moment."""

from settings import conf
from testing.place import CODE


def test_projects_added_at_the_same_moment_are_all_kept(own_home):
    import subprocess
    import sys

    script = "import sys; sys.path.insert(0, sys.argv[1]); from settings.register import register\nfor i in range(20): register(f'{sys.argv[2]}{i}', '/x', True)"
    writers = [subprocess.Popen([sys.executable, "-c", script, str(CODE), name]) for name in "abcd"]
    assert [writer.wait() for writer in writers] == [0] * 4

    assert len(conf.load()["roots"]) == len(conf.load()["preload"]) == 80
