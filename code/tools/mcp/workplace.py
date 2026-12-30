"""The project the agent works in, going by the folder it runs in."""

import contextlib
import os
import subprocess

from bring.pieces.kinds import is_script
from bring.whole_feature import digest
from projects.discover import project_at
from projects.origin import origin
from tools import client

MOST_BYTES = 1_000_000


def here():
    name = project_at(os.getcwd()) or _known_to_the_server()
    if not name:
        raise ValueError("this folder is not an indexed project: pass repo, or index it with graph.py add")
    return name


def _known_to_the_server():
    """The project may be in the shared index, which only the server can see."""
    with contextlib.suppress(ValueError, client.ServerError):
        return client.call("named", origin=origin(top_folder()))
    return None


def top_folder():
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode:
        raise ValueError("this folder is not inside a git project")
    return done.stdout.strip()


def files_near(root, to):
    """{path: digest} of the files in the folder that `to` goes to, whether they are committed or not."""
    folder = os.path.dirname(to)
    with contextlib.suppress(FileNotFoundError, NotADirectoryError), os.scandir(os.path.join(root, folder)) as found:
        return {os.path.join(folder, file.name): _digest(file) for file in found if file.is_file()}
    return {}


def _digest(file):
    if not is_script(file.name) or file.stat().st_size > MOST_BYTES:
        return ""
    with open(file.path, encoding="utf8", errors="replace") as handle:
        return digest(handle.read())


def committed(root, path):
    """The text of a file at the last commit, empty for a new one."""
    done = subprocess.run(["git", "-C", root, "show", f"HEAD:{path}"], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else ""
