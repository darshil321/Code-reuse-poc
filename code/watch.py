"""Keep the index up to date without anybody asking: look for new commits every minute, index only when there are some."""
import time

EVERY, SHORTEST = 60, 10
LONGEST_WAIT = 3600


def say(text):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), text, flush=True)


class Watcher:
    def __init__(self, look, sync, every=EVERY, clock=time.monotonic, say=say):
        """look(): what the repos are at now. sync(seen): index what changed, and return the problems."""
        self._look, self._sync, self._every, self._clock, self._say = look, sync, every, clock, say
        self._seen, self._failures, self._again_at = None, 0, 0

    def step(self):
        """One round. Without a new commit it only looks. What failed is tried again after 2, 4, 8 ... rounds, at most an hour.

        Once an hour everything is checked in any case, which repairs an index that was damaged meanwhile.
        """
        try:
            seen = self._look()
            if seen == self._seen and self._clock() < self._again_at:
                return
            problems = self._sync(seen)
        except Exception as problem:  # no network, no login, no disk: whatever it is, the next round may work
            self._failed([f"{type(problem).__name__}: {problem}"])
            return
        self._seen = seen
        if problems:
            self._failed(problems)
        else:
            self._failures, self._again_at = 0, self._clock() + LONGEST_WAIT

    def _failed(self, problems):
        self._failures += 1
        wait = min(self._every * 2**self._failures, LONGEST_WAIT)
        self._again_at = self._clock() + wait
        for problem in problems:
            self._say(f"FAILED {problem}")

    def run(self, sleep=time.sleep):
        """Until the process is told to stop."""
        self._say(f"watching, a look every {self._every} seconds")
        try:
            while True:
                self.step()
                sleep(self._every)
        except KeyboardInterrupt:
            self._say("stopped")
