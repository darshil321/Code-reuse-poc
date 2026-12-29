"""Read files exactly as they were when the repo was indexed.

Line numbers in the index belong to the indexed commit. Reading the working tree instead shows
the wrong lines as soon as somebody edits a file, so everything here goes through git objects.
"""

import subprocess
import threading
from collections import OrderedDict

from indexed.readers import READERS
from parse.readable import readable

CACHED_FILES = 200


class Source:
    def __init__(self, root, sha, readers=READERS, branch="HEAD"):
        self.root, self.sha, self.branch, self._readers = root, sha, branch, readers
        self._lock = threading.Lock()
        self._files = OrderedDict()

    def raw(self, path):
        """The whole text of a file, also what is no code. Lines end with \\n."""
        return (
            (self._readers.read(self.root, f"{self.sha}:{path}") or b"").decode("utf8", "replace").replace("\r\n", "\n")
        )

    def code(self, row, limit=60):
        """The source of one symbol, at most `limit` lines."""
        last = min(row["end_line"], row["line"] - 1 + limit)
        return "\n".join(self.lines(row["path"])[row["line"] - 1 : last])

    def lines(self, path):
        with self._lock:
            if path in self._files:
                self._files.move_to_end(path)
                return self._files[path]
            content = self._files[path] = self._read(path)
            if len(self._files) > CACHED_FILES:
                self._files.popitem(last=False)
            return content

    def _read(self, path):
        content = self._readers.read(self.root, f"{self.sha}:{path}")
        if content is None:
            return ()
        # not splitlines(): it also breaks on form feeds and U+2028, which the parser does not count as lines
        return tuple(line.removesuffix("\r") for line in readable(path, content).decode("utf8", "replace").split("\n"))

    def paths(self):
        """All files of the indexed commit."""
        listed = subprocess.run(
            ["git", "-C", self.root, "ls-tree", "-r", "-z", "--name-only", self.sha], capture_output=True, check=True
        )
        return [path for path in listed.stdout.decode("utf8", "replace").split("\0") if path]

    def commits_behind(self):
        """How many commits the followed branch has that the index has not; None when git cannot tell."""
        done = subprocess.run(
            ["git", "-C", self.root, "rev-list", "--count", f"{self.sha}..{self.branch}"],
            capture_output=True,
            text=True,
        )
        return int(done.stdout) if done.returncode == 0 else None
