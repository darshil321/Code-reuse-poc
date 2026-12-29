"""Who may change config.json, and when."""

import fcntl
import json
import os
import tempfile
from contextlib import contextmanager

from settings import conf


def config_lock():
    """For the moment it takes to change config.json: each has to see what the others wrote."""
    return locked(conf.P + ".lock")


def run_lock():
    """For a whole add, sync or remove: a name that is free now must not be taken by another run in between."""
    return locked(conf.P + ".run.lock", "waiting for another graph.py to finish")


@contextmanager
def locked(path, waiting=None):
    """One process at a time. The system releases the lock when the process ends, also after a crash."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if waiting:
                print(waiting, flush=True)
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def write_config(config):
    """Readers see the old file or the new one, never half of it."""
    os.makedirs(conf.DATA, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=conf.DATA, suffix=".part", delete=False) as handle:
        json.dump(config, handle, indent=1)
    os.replace(handle.name, conf.P)
