"""The MCP protocol: one JSON request per line, one answer per line."""

import json
import sys

from tools.mcp.session import Session
from tools.mcp.tool_list import TOOLS

VERSION = "0.5"
INSTRUCTIONS = """code-graph knows every function, hook, component and service of this project and of the organisation's other projects.
- Before you write something new of about 25 lines or more (a hook, component, service, mapper, module), call find_existing once.
- Not for small edits, for helpers of a few lines, or when the file you edit already shows what to use: a quick Grep is faster there.
- A result of this project: import it. A result of another project: bring_here writes it into this project with all files it needs, so you do not type it.
- The answers come from an up-to-date index: do not Grep for the same thing again, and do not read a file again that bring_here wrote."""


UNKNOWN_METHOD = {"code": -32601, "message": "unknown method"}


def serve():
    session = Session()
    for line in sys.stdin:
        question = _question(line)
        if question:
            result = answer(session, question)
            body = {"error": UNKNOWN_METHOD} if result is None else {"result": result}
            print(json.dumps({"jsonrpc": "2.0", "id": question["id"], **body}), flush=True)


def _question(line):
    """None for what is no JSON, and for a notification, which wants no answer."""
    try:
        question = json.loads(line)
    except ValueError:
        return None
    return question if "id" in question else None


def answer(session, question):
    """The result for one request, or None for a method this server does not have."""
    method, parameters = question["method"], question.get("params", {})
    if method == "initialize":
        return {
            "protocolVersion": parameters.get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "code-graph", "version": VERSION},
            "instructions": INSTRUCTIONS,
        }
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        return _run(session, parameters["name"], parameters.get("arguments", {}))
    return {} if method == "ping" else None


def _run(session, name, arguments):
    try:
        return _content(session.run(name, arguments))
    except Exception as problem:  # the agent has to read what went wrong, and the session goes on
        return _content(f"{type(problem).__name__}: {problem}", isError=True)


def _content(text, **more):
    return {"content": [{"type": "text", "text": text}], **more}
