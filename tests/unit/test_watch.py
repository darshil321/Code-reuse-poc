"""graph.py watch: when it works, when it only looks, and what it does after a failure."""
import os
import subprocess
import sys

import graph
import pytest
import watch
from conftest import CODE, FILES, git, make_repo, write


class World:
    """Commits that come and go, and a clock that is set by hand."""

    def __init__(self):
        self.commits, self.synced, self.problems, self.now, self.said, self.offline = 1, [], [], 0, [], False
        self.watcher = watch.Watcher(self.look, self.sync, every=60, clock=lambda: self.now, say=self.said.append)

    def look(self):
        if self.offline:
            raise OSError("no network")
        return self.commits

    def sync(self, seen):
        self.synced.append(seen)
        return self.problems

    def rounds(self, count):
        for _ in range(count):
            self.watcher.step()
            self.now += 60


@pytest.fixture
def world():
    return World()


def test_nothing_is_done_until_a_commit_comes(world):
    world.rounds(5)
    assert world.synced == [1]
    world.commits = 2
    world.rounds(5)
    assert world.synced == [1, 2] and world.said == []


def test_what_failed_is_tried_again_later_and_later(world):
    world.problems = ["shop: broken"]
    world.rounds(16)
    assert len(world.synced) == 4  # at 0, 2, 6 and 14 minutes
    world.commits, world.problems = 2, []
    world.rounds(20)
    assert len(world.synced) == 5 and "FAILED shop: broken" in world.said


def test_it_waits_an_hour_at_most(world):
    world.problems = ["shop: broken"]
    world.rounds(60 * 24)
    assert len(world.synced) > 20


def test_no_network_does_not_end_it(world):
    world.offline = True
    world.rounds(3)
    assert world.synced == [] and "FAILED OSError: no network" in world.said
    world.offline = False
    world.rounds(1)
    assert world.synced == [1]


def test_look_sees_commits_and_branches(tmp_path):
    root = make_repo(tmp_path / "all/shop", FILES)
    before = graph.look(str(tmp_path / "all"))
    assert graph.look(str(tmp_path / "all")) == before
    write(root, {"new.ts": "export const a = () => 1;\n"})
    assert graph.look(str(tmp_path / "all")) == before  # not committed
    git(root, "add", "-A")
    git(root, "commit", "-qm", "new")
    assert graph.look(str(tmp_path / "all")) != before


def test_it_does_not_start_without_the_models(tmp_path):
    """The real command, without models: it says so and does not start."""
    environment = {**os.environ, "CODE_GRAPH_HOME": str(tmp_path / "home"), "CODE_GRAPH_MODELS": str(tmp_path / "none")}
    command = [sys.executable, str(CODE / "graph.py"), "watch", str(tmp_path)]
    done = subprocess.run(command, capture_output=True, text=True, env=environment)
    assert done.returncode and "graph.py models" in done.stderr
    assert subprocess.run([*command, "--every", "1"], capture_output=True, text=True, env=environment).returncode == 2


def test_the_loop_goes_on_until_ctrl_c(world):
    naps = []

    def nap(seconds):
        naps.append(seconds)
        if len(naps) == 3:
            raise KeyboardInterrupt

    world.watcher.run(nap)
    assert naps == [60] * 3 and world.synced == [1] and world.said[-1] == "stopped"


def test_everything_is_checked_once_an_hour(world):
    """An index that was damaged or deleted meanwhile comes back without a new commit."""
    world.rounds(60 * 3)
    assert len(world.synced) == 3
