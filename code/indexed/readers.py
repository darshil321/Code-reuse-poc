"""One running git per repo that hands out files."""

import subprocess
import threading
from collections import OrderedDict

OPEN_READERS = 8


class Readers:
    """The running `git cat-file` processes, one per repo, at most `limit`. With hundreds of repos the least used stops."""

    def __init__(self, limit=OPEN_READERS):
        self.limit = limit
        self._lock = threading.Lock()
        self._running = OrderedDict()

    def read(self, root, name):
        """The bytes of one git object such as `<commit>:<path>`, or None when it does not exist."""
        if "\n" in name:
            return None
        with self._lock:
            git = self._reader(root)
            git.stdin.write(f"{name}\n".encode())
            git.stdin.flush()
            header = git.stdout.readline().split()
            if len(header) != 3 or not header[2].isdigit():
                return None  # "<name> missing"
            content = git.stdout.read(int(header[2]))
            git.stdout.read(1)
            return content if header[1] == b"blob" else None

    def _reader(self, root):
        git = self._running.pop(root, None)
        if git is None or git.poll() is not None:
            git = subprocess.Popen(
                ["git", "-C", root, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
            )
        self._running[root] = git
        while len(self._running) > self.limit:
            self._stop(self._running.popitem(last=False)[1])
        return git

    @staticmethod
    def _stop(git):
        git.stdin.close()
        git.stdout.close()
        git.wait()

    def close(self):
        with self._lock:
            while self._running:
                self._stop(self._running.popitem()[1])


READERS = Readers()
