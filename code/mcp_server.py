#!/usr/bin/env python3
"""MCP server (stdio) in front of server.py: find_existing, bring_here, show_existing, check_file. Add to Claude Code with:
claude mcp add code-graph -- python3 /path/to/code/mcp_server.py"""
import contextlib
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import brief
import bring
import check
import client
import fleet

VERSION = "0.5"
INSTRUCTIONS = """code-graph knows every function, hook, component and service of this project and of the organisation's other projects.
- Before you write something new of about 25 lines or more (a hook, component, service, mapper, module), call find_existing once.
- Not for small edits, for helpers of a few lines, or when the file you edit already shows what to use: a quick Grep is faster there.
- A result of this project: import it. A result of another project: bring_here writes it into this project with all files it needs, so you do not type it.
- The answers come from an up-to-date index: do not Grep for the same thing again, and do not read a file again that bring_here wrote."""
MOST_BYTES = 1_000_000
TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
REPO = {**TEXT, "description": "indexed name of the project you work in; only needed outside its folder"}


def _tool(name, description, required, **properties):
    return {"name": name, "description": description, "inputSchema": {"type": "object", "required": required, "properties": properties}}


TOOLS = [
    _tool("find_existing",
          "Search all functions, classes, hooks and components of this project and of every other project of the organisation. "
          "Use it before writing something new of about 25 lines or more. Describe the job in general words, not in this feature's own.",
          ["need", "names", "phrases"],
          need={**TEXT, "description": "what is needed, one sentence"},
          names={**TEXTS, "description": "3 to 5 names such a function might have"},
          phrases={**TEXTS, "description": "2 general descriptions of the job"},
          file={**TEXT, "description": "path of the file you are editing"},
          draft_code={**TEXT, "description": "only for a second try after a weak match: a few lines of how the code might look"},
          repo=REPO),
    _tool("bring_here",
          "Write code of another project into this one: a function, component or whole feature, together with the other files of its project that it needs. "
          "Imports are made to fit. Far cheaper than typing it. Says what still needs care.",
          ["project", "symbol", "to"],
          project={**TEXT, "description": "the project in [brackets]"},
          symbol={**TEXT, "description": "path#name of a result, or only the path for the whole file"},
          to={**TEXT, "description": "path of the new file, from the top of this project. Files that come along are put next to it"},
          tests_to={**TEXT, "description": "path for its tests, when they should come too"},
          changes={"type": "array", "description": "all texts to replace, in every file, before they are written: names, or what this project needs differently. "
                   "An import you replace here does not come along",
                   "items": {"type": "object", "required": ["old", "new"], "properties": {"old": TEXT, "new": TEXT}}},
          repo=REPO),
    _tool("show_existing", "Read a result with the helpers it needs from its file.", ["symbol"],
          symbol={**TEXT, "description": "path#name of a result, or only the path for the whole file"},
          project={**TEXT, "description": "the project in [brackets]; leave it out for this project"}, repo=REPO),
    _tool("check_file",
          "Only when the user asks for it or a to-do is locked: does the file as it is on disk call the function you committed to, and is a new function in it a near copy of an existing one.",
          ["path"], path=TEXT, must_call={**TEXT, "description": "path#name"}, repo=REPO),
]


def top_folder():
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode:
        raise ValueError("this folder is not inside a git project")
    return done.stdout.strip()


def here():
    name = fleet.project_at(os.getcwd())
    if not name:
        raise ValueError("this folder is not an indexed project: pass repo, or index it with graph.py add")
    return name


def files_near(root, to):
    """{path: digest} of the files in the folder that `to` goes to, whether they are committed or not."""
    folder = os.path.dirname(to)
    with contextlib.suppress(FileNotFoundError, NotADirectoryError), os.scandir(os.path.join(root, folder)) as found:
        return {os.path.join(folder, file.name): _digest(file) for file in found if file.is_file()}
    return {}


def _digest(file):
    if not bring.is_script(file.name) or file.stat().st_size > MOST_BYTES:
        return ""
    with open(file.path, encoding="utf8", errors="replace") as handle:
        return hashlib.sha1(handle.read().encode()).hexdigest()


class Tools:
    """The tools of one session. Remembers which code the agent has already seen, so that it is not sent twice."""

    def __init__(self):
        self._seen = set()

    def _show(self, repo, project, symbol, most_lines=None):
        """The code, with the advice to bring it when it is another project's. Longer than `most_lines`: only a hint."""
        piece = client.call("take", repo=repo, project=project, symbol=symbol)
        if most_lines and piece["lines"] > most_lines:
            return f"[{project}] {symbol} is {piece['lines']} lines long: read it with show_existing if it sounds right."
        self._seen.add((project, symbol))
        return brief.taken(piece) if project == repo else f"{brief.taken(piece)}{brief.along_code(piece)}\n{brief.offer(piece)}"

    def _first(self, repo, found):
        """The code of the best result of another project. Without a clear winner its whole file: the job may need more of it."""
        first = found[0]
        symbol = first["symbol"].split("#")[0] if first["match"] == "weak" else first["symbol"]
        return self._show(repo, first["project"], symbol, brief.MOST_LINES[first["match"]])

    def find_existing(self, repo, need, names, phrases, file="", draft_code=""):
        question = {"repo": repo, "todo": need, "names": names, "phrases": phrases, "file": file, "draft": draft_code}
        with ThreadPoolExecutor() as at_once:
            asked = [at_once.submit(client.call, "status", repo=repo), at_once.submit(client.call, "find", **question, k=brief.OWN),
                     at_once.submit(client.call, "find", **question, k=brief.OTHERS, scope="others")]
            status, own, others = [each.result() for each in asked]
        parts = [f"IN THIS PROJECT\n{brief.results(own, brief.OWN_ADVICE)}"]
        if status["commits_behind"]:
            parts.append(f"NOTE: the index is {status['commits_behind']} commits behind; newer functions are missing from it.")
        if status["projects"] > 1:
            parts.append(f"IN OTHER PROJECTS (cannot be imported from here)\n{brief.results(others, brief.OTHERS_ADVICE, elsewhere=True)}")
            if others and not (own and own[0]["match"] == "strong"):
                parts.append(self._first(repo, others))
        return "\n\n".join(parts)

    def bring_here(self, repo, project, symbol, to, changes=(), tests_to=""):
        if here() != repo:
            raise ValueError(f"bring_here writes into the project of this folder, and this folder is {here()}, not {repo}")
        if project == repo:
            raise ValueError("this is code of this project: import it")
        root = top_folder()
        to, tests_to = bring.inside(root, to), tests_to and bring.inside(root, tests_to)
        piece = client.call("take", repo=repo, project=project, symbol=symbol, to=to, tests_to=tests_to,
                            leave=[change["old"] for change in changes], near=files_near(root, to))
        new = [part for part in piece["parts"] if not part["is_there"]]
        codes = bring.changed([part["code"] for part in new], changes)
        parts = [{**part, "code": code, "lines": code.count("\n")} for part, code in zip(new, codes, strict=True)]
        missing = bring.missing_packages(os.path.join(root, to), root, [module for module in piece["modules"] if any(module in code for code in codes)])
        bring.write(root, [(part["to"], part["code"]) for part in parts])
        named = {part["to"]: lines for part in parts if (lines := bring.mentions(part["code"], project))}
        shown = "" if (project, symbol) in self._seen else f"\n\nThe code before your changes:\n{brief.taken(piece)}{brief.along_code(piece)}"
        self._seen.add((project, symbol))
        files = brief.written({"parts": [*parts, *(part for part in piece["parts"] if part["is_there"])]})
        return f"Wrote from [{project}] {symbol}, with your changes:\n{files}\n{brief.to_sort_out(piece, missing, named)}{shown}"

    def show_existing(self, repo, symbol, project=None):
        return self._show(repo, project or repo, symbol)

    def check_file(self, repo, path, must_call=None):
        root = top_folder()
        old = subprocess.run(["git", "-C", root, "show", f"HEAD:{path}"], capture_output=True, text=True)
        with open(os.path.join(root, path), encoding="utf8") as handle:
            new = handle.read()
        fine, messages = check.check(repo, path, old.stdout if old.returncode == 0 else "", new, must_call)
        return "\n- ".join(["OK" if fine else "NOT OK", *messages])

    def run(self, name, arguments):
        if name not in {tool["name"] for tool in TOOLS}:
            raise ValueError(f"no tool called {name!r}")
        return getattr(self, name)(**{**arguments, "repo": arguments.get("repo") or here()})


def _content(text, **more):
    return {"content": [{"type": "text", "text": text}], **more}


def answer(tools, question):
    """The result for one request, or None for a method this server does not have."""
    method, parameters = question["method"], question.get("params", {})
    if method == "initialize":
        return {"protocolVersion": parameters.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "code-graph", "version": VERSION}, "instructions": INSTRUCTIONS}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        try:
            return _content(tools.run(parameters["name"], parameters.get("arguments", {})))
        except Exception as problem:  # the agent has to read what went wrong, and the session goes on
            return _content(f"{type(problem).__name__}: {problem}", isError=True)
    return {} if method == "ping" else None


def main():
    tools = Tools()
    for line in sys.stdin:
        try:
            question = json.loads(line)
        except ValueError:
            continue
        if "id" not in question:
            continue
        result = answer(tools, question)
        body = {"error": {"code": -32601, "message": "unknown method"}} if result is None else {"result": result}
        print(json.dumps({"jsonrpc": "2.0", "id": question["id"], **body}), flush=True)


if __name__ == "__main__":
    main()
