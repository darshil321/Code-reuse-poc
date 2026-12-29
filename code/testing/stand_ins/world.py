"""A stand-in for the repos that graph.py watch looks at."""

from commands.upkeep.watch import Watcher


class World:
    """Commits that come and go, and a clock that is set by hand."""

    def __init__(self):
        self.commits, self.synced, self.problems, self.now, self.said, self.offline = 1, [], [], 0, [], False
        self.watcher = Watcher(self.look, self.sync, every=60, clock=lambda: self.now, say=self.said.append)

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
