"""Load what graph.py has indexed, and take in changes while the server runs."""

import os
import time
import traceback

from settings import conf
from tools.server import functions

SECONDS_BETWEEN_LOOKS = 5
IDLE_PER_LOAD = 4


def follow_changes(seen):
    """Pick up projects that are indexed while the server runs. seen: the last_change() that is loaded already."""
    pause = SECONDS_BETWEEN_LOOKS
    while True:
        time.sleep(pause)
        try:
            now = last_change()
            if now != seen:
                started = time.monotonic()
                try:
                    load_projects()
                finally:
                    pause = _rest_after(started)
                seen = now
        except Exception:  # keep answering from the old index, and try again
            traceback.print_exc()


def _rest_after(started):
    """While graph.py sync adds one project after the other, most of the time is for answering, not for loading."""
    return max(SECONDS_BETWEEN_LOOKS, IDLE_PER_LOAD * (time.monotonic() - started))


def last_change():
    """graph.py rewrites config.json as its last step, after the new index is in place."""
    return os.stat(conf.P).st_mtime_ns if os.path.exists(conf.P) else None


def load_projects():
    """Load everything graph.py has indexed. A project that cannot be loaded does not stop the others."""
    names = conf.load().get("preload", [])
    finder = functions.finder()
    problems = finder.load(names)
    for name, problem in problems.items():
        print("NOT loaded", name, "-", problem, flush=True)
    print("projects loaded:", finder.ready(), flush=True)
