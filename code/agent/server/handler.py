"""One HTTP request: is it allowed, what does it ask, and the answer."""

import json
import traceback
from http.server import BaseHTTPRequestHandler

from agent.server.functions import FUNCTIONS

MAX_REQUEST_BYTES = 5_000_000


class Refused(Exception):
    """(HTTP status, what is wrong with the request)"""


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            self._check_sender()
            function, question = self._read_question()
        except Refused as problem:
            status, text = problem.args
            return self._reply(status, {"error": text})
        return self._answer(function, question)

    def _check_sender(self):
        """A web page can give its own host name the address 127.0.0.1; the Host header still shows that name. It can also
        post to localhost, but not with this content type unless the server agrees first."""
        port = self.server.server_port
        if self.headers.get("host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            raise Refused(403, "only for programs on this machine")
        if self.headers.get("content-type") != "application/json":
            raise Refused(415, "send application/json")

    def _read_question(self):
        """(function, its arguments)"""
        try:
            size = int(self.headers.get("content-length", 0))
            if not 0 < size <= MAX_REQUEST_BYTES:
                raise Refused(413, f"the request must be 1 to {MAX_REQUEST_BYTES} bytes")
            question = json.loads(self.rfile.read(size))
            return FUNCTIONS[question.pop("fn")], question
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            raise Refused(400, f"not a valid request: {problem}") from problem

    def _answer(self, function, question):
        try:
            self._reply(200, function(**question))
        except (TypeError, ValueError, LookupError) as problem:
            self._reply(400, {"error": str(problem)})
        except Exception as problem:  # the server has to survive one bad question
            traceback.print_exc()
            self._reply(500, {"error": f"{type(problem).__name__}: {problem}"})

    def _reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *arguments):
        pass
