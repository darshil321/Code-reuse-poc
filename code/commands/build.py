"""Index one repo at one commit, in three steps that each run in a process of their own."""

import os
import subprocess
import sys

from projects import processes
from settings import conf, version

STEP_TIMEOUT = 900  # the largest repo tried, 94,000 files, needs less than a minute in all; the others wait that long


def build(name, sha):
    """Write database and vectors next to the old ones and swap both at the end."""
    made_by = version.maker()  # from before the first step: an update of this tool in between must show
    database, vectors = conf.db(name), conf.vectors(name)
    new_database, new_vectors = database + ".part", vectors + ".part.npz"
    try:
        _remove(new_database, new_vectors)
        read_files(name, sha)
        step("build_db", name, new_database)
        step("build_vectors", name, new_database, new_vectors, made_by)
        os.replace(new_vectors, vectors)
        os.replace(new_database, database)
    finally:
        _remove(new_database, new_vectors)


def _remove(*files):
    for file in files:
        if os.path.exists(file):
            os.remove(file)


def read_files(name, sha):
    arguments = "scan", name, sha, str(max(1, (os.cpu_count() or 2) - 1))
    try:
        step(*arguments)
    except subprocess.CalledProcessError as problem:
        if problem.returncode >= 0:
            raise
        step(*arguments, "careful")  # a file crashed the parser itself: find it and go on without it


def step(name, *arguments):
    command = [sys.executable, os.path.join(conf.HERE, "step.py"), name, *arguments]
    processes.run(command, STEP_TIMEOUT).check_returncode()
