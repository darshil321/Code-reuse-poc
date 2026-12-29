"""Ask the running server."""

import json
import urllib.request

from settings import conf

PORT = conf.port()


TIMEOUT = 300


class ServerError(RuntimeError):
    """The server could not be reached or refused the question."""


def call(fn, **question):
    # localhost must not go through a company proxy
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps({**question, "fn": fn}).encode()
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/", body, {"content-type": "application/json"})
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            return json.load(response)
    except urllib.error.HTTPError as problem:
        raise ServerError(json.load(problem).get("error", str(problem))) from problem
    except urllib.error.URLError as problem:
        raise ServerError(f"no answer on port {PORT}, is server.py running? ({problem.reason})") from problem
