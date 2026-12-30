"""Run the entry programs against a server in this process."""

import json
import os
import subprocess
import sys
import threading
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

from testing.place import CODE
from tools.server.handler import Handler


@contextmanager
def running_server():
    """The port of a server that answers from the finder of tools/server/functions.py."""
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http.server_port
    http.shutdown()
    http.server_close()


def run_program(script, *arguments, stdin="", folder=None, **extra):
    """(exit code, everything it printed). extra: environment variables."""
    command = [sys.executable, str(CODE / script), *arguments]
    environment = {**os.environ, **extra}
    done = subprocess.run(command, input=stdin, capture_output=True, text=True, env=environment, timeout=60, cwd=folder)
    return done.returncode, done.stdout + done.stderr


def ask_mcp(run, *messages, folder=None):
    lines = "".join(json.dumps({"jsonrpc": "2.0", "id": i, **message}) + "\n" for i, message in enumerate(messages))
    status, output = run("mcp_server.py", stdin="not json\n" + lines, folder=folder)
    assert status == 0, output
    return [json.loads(line) for line in output.splitlines()]


def tool(name, **arguments):
    return {"method": "tools/call", "params": {"name": name, "arguments": arguments}}
