"""Keeps the indexes in memory and answers find_existing. Usage: python3 server.py [port]   (repos and code roots in config.json)"""

import sys
import threading
from http.server import ThreadingHTTPServer

from agent.server import functions
from agent.server.follow import follow_changes, last_change, load_projects
from agent.server.handler import Handler
from settings import conf


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else conf.port()
    if functions.finder().reranker is None:
        advice = "python3 graph.py models"
        print(f"the reranker is not installed, so results are less well ordered: {advice}", flush=True)
    seen = last_change()
    load_projects()
    print("ready", flush=True)
    threading.Thread(target=follow_changes, args=(seen,), daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
