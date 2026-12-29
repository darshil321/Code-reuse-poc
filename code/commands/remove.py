"""graph.py remove: forget a project."""

import os
import shutil

from projects.mirror import is_mirror
from settings import conf
from settings.locks import run_lock
from settings.register import register


def remove(name):
    """Delete what this tool wrote about a project. If its repository is private, it still is when it comes back."""
    with run_lock():
        root = conf.root(name)
        written = conf.db(name), conf.vectors(name), conf.scan(name)
        register(name, None, False)
        for file in written:
            if os.path.exists(file):
                os.remove(file)
        if is_mirror(root) and root not in conf.load()["roots"].values():
            shutil.rmtree(root)
    print("removed", name)
