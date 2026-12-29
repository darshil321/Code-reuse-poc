"""When graph.py watch works, when it only looks, and what it does after a failure."""

import pytest

from testing.stand_ins.world import World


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


def test_everything_is_checked_once_an_hour(world):
    """An index that was damaged or deleted meanwhile comes back without a new commit."""
    world.rounds(60 * 3)
    assert len(world.synced) == 3


def test_the_loop_goes_on_until_ctrl_c(world):
    naps = []

    def nap(seconds):
        naps.append(seconds)
        if len(naps) == 3:
            raise KeyboardInterrupt

    world.watcher.run(nap)
    assert naps == [60] * 3 and world.synced == [1] and world.said[-1] == "stopped"
