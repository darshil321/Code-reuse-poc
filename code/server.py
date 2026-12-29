"""Keeps the indexes in memory and answers find_existing. Usage: python3 server.py [port]   (repos and code roots in config.json)"""
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import conf
import models
from finder import Finder

MAX_REQUEST_BYTES = 5_000_000
SECONDS_BETWEEN_LOOKS = 5
IDLE_PER_LOAD = 4
_finder = None
_finder_lock = threading.Lock()


def finder():
    global _finder
    with _finder_lock:
        if _finder is None:
            _finder = Finder(reranker=models.load_reranker())
        return _finder


def index(repo):
    return finder().index(repo)


def find(repo, todo, **options):
    return finder().find(repo, todo, **options)


FUNCTIONS = {
    "find": find,
    "near_copy": lambda repo, src, lang, **options: finder().near_copy(repo, src, lang, **options),
    "show": lambda repo, symbol: finder().show(repo, symbol),
    "take": lambda repo, project, symbol, **options: finder().take(repo, project, symbol, **options),
    "status": lambda repo: finder().status(repo),
}


class Handler(BaseHTTPRequestHandler):
    def _reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _is_local(self):
        """A web page can give its own host name the address 127.0.0.1; the Host header still shows that name."""
        port = self.server.server_port
        return self.headers.get("host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_POST(self):
        if not self._is_local():
            return self._reply(403, {"error": "only for programs on this machine"})
        # A web page can post to localhost, but not with this content type unless the server agrees first.
        if self.headers.get("content-type") != "application/json":
            return self._reply(415, {"error": "send application/json"})
        try:
            size = int(self.headers.get("content-length", 0))
            if not 0 < size <= MAX_REQUEST_BYTES:
                return self._reply(413, {"error": f"the request must be 1 to {MAX_REQUEST_BYTES} bytes"})
            question = json.loads(self.rfile.read(size))
            function = FUNCTIONS[question.pop("fn")]
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            return self._reply(400, {"error": f"not a valid request: {problem}"})
        try:
            self._reply(200, function(**question))
        except (TypeError, ValueError, LookupError) as problem:
            self._reply(400, {"error": str(problem)})
        except Exception as problem:  # the server has to survive one bad question
            traceback.print_exc()
            self._reply(500, {"error": f"{type(problem).__name__}: {problem}"})

    def log_message(self, *arguments):
        pass


def load_projects():
    """Load everything graph.py has indexed. A project that cannot be loaded does not stop the others."""
    names = conf.load().get("preload", [])
    problems = finder().load(names)
    for name, problem in problems.items():
        print("NOT loaded", name, "-", problem, flush=True)
    print("projects loaded:", len(names) - len(problems), flush=True)


def last_change():
    """graph.py rewrites config.json as its last step, after the new index is in place."""
    return os.stat(conf.P).st_mtime_ns if os.path.exists(conf.P) else None


def follow_changes(seen):
    """Pick up projects that are indexed while the server runs."""
    pause = SECONDS_BETWEEN_LOOKS
    while True:
        time.sleep(pause)
        try:
            now = last_change()
            if now != seen:
                started = time.monotonic()
                try:
                    load_projects()
                finally:
                    # while graph.py sync adds one project after the other, spend most of the time answering, not loading
                    pause = max(SECONDS_BETWEEN_LOOKS, IDLE_PER_LOAD * (time.monotonic() - started))
                seen = now
        except Exception:  # keep answering from the old index, and try again
            traceback.print_exc()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else conf.port()
    if finder().reranker is None:
        print("the reranker is not installed, so results are less well ordered: python3 graph.py models", flush=True)
    seen = last_change()
    load_projects()
    print("ready", flush=True)
    threading.Thread(target=follow_changes, args=(seen,), daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
