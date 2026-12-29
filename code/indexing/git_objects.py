"""Read files of the indexed commit by their git id."""

import subprocess


class Objects:
    def __init__(self, root, ids):
        """ids: {path: git id}."""
        self._ids = ids
        command = ["git", "-C", root, "cat-file", "--batch"]
        self._git = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def __enter__(self):
        return self

    def __exit__(self, *problem):
        self._git.stdin.close()
        self._git.stdout.close()
        self._git.wait()

    def text(self, path):
        """The text of a file, empty when there is none."""
        if path not in self._ids:
            return ""
        self._git.stdin.write(self._ids[path].encode() + b"\n")
        self._git.stdin.flush()
        header = self._git.stdout.readline().split()
        if len(header) != 3:
            return ""  # git: missing
        content = self._git.stdout.read(int(header[2]))
        self._git.stdout.read(1)
        return content.decode("utf8", "replace")
