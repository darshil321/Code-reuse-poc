"""The tools of one session."""

import os

from tools import client
from tools.check.check import check
from tools.mcp.bringing import bring_here
from tools.mcp.finding import find_existing
from tools.mcp.tool_list import TOOLS
from tools.mcp.workplace import committed, here, top_folder
from tools.texts.pieces import along_code, offer, taken
from tools.texts.uses import used_in

MOST_STEPS = 4


class Session:
    def __init__(self):
        self.seen = set()  # (project, symbol) of code that the agent has read already, so that it is not sent twice

    def run(self, name, arguments):
        if name not in {tool["name"] for tool in TOOLS}:
            raise ValueError(f"no tool called {name!r}")
        return getattr(self, name)(**{**arguments, "repo": arguments.get("repo") or here()})

    def find_existing(self, repo, need, names, phrases, file="", draft_code=""):
        question = {"repo": repo, "todo": need, "names": names, "phrases": phrases, "file": file, "draft": draft_code}
        return find_existing(self, question)

    def bring_here(self, repo, project, symbol, to, changes=(), tests_to=""):
        return bring_here(self, repo, project, symbol, to, changes, tests_to)

    def show_existing(self, repo, symbol, project=None):
        return self.show(repo, project or repo, symbol)

    def show(self, repo, project, symbol, most_lines=None):
        """The code, with the advice to bring it when it is another project's. Longer than `most_lines`: only a hint."""
        piece = client.call("take", repo=repo, project=project, symbol=symbol)
        if most_lines and piece["lines"] > most_lines:
            return (
                f"[{project}] {symbol} is {piece['lines']} lines long: read it with show_existing if it sounds right."
            )
        self.seen.add((project, symbol))
        return taken(piece) if project == repo else f"{taken(piece)}{along_code(piece)}\n{offer(piece)}"

    def who_uses(self, repo, symbol, project=None, steps=1):
        depth = min(max(int(steps), 1), MOST_STEPS)
        found = client.call("who_uses", repo=repo, project=project, symbol=symbol, depth=depth)
        return used_in(symbol, found)

    def check_file(self, repo, path, must_call=None):
        root = top_folder()
        with open(os.path.join(root, path), encoding="utf8") as handle:
            new = handle.read()
        passed, messages = check(repo, path, committed(root, path), new, must_call)
        return "\n- ".join(["OK" if passed else "NOT OK", *messages])
