import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import client
import conf
import pytest
import server


@pytest.fixture
def port(finder, monkeypatch):
    monkeypatch.setattr(server, "_finder", finder)
    http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(client, "PORT", http.server_port)
    yield http.server_port
    http.shutdown()
    http.server_close()


def post(port, body, kind="application/json"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/", body, {"content-type": kind})
    with pytest.raises(urllib.error.HTTPError) as problem:
        urllib.request.urlopen(request)
    return problem.value.code


def test_find_through_http_says_how_sure_it_is(port):
    text = client.find("shop", todo="format an amount", names=["formatPrice"], phrases=["price to text"])
    assert text.startswith("MATCH: ") and "src/money/formatPrice.ts#formatPrice" in text and "behind" not in text


def test_an_index_that_is_behind_is_mentioned():
    result = {"symbol": "a#b", "line": 1, "signature": "b()", "doc": "", "exported": True, "used_by_files": 0,
              "has_test": False, "package": "p", "example_call": None, "match": "weak"}
    assert "3 commits behind" in client.show([result], {"commits_behind": 3})
    assert client.show([]) == "nothing found"


def test_errors_reach_the_caller_as_errors(port):
    with pytest.raises(client.ServerError, match="not indexed"):
        client.call("find", repo="nope", todo="x")
    with pytest.raises(client.ServerError, match="unexpected keyword"):
        client.call("find", repo="shop", todo="x", colour="red")


def test_bad_requests_are_refused(port):
    assert post(port, b"{}", kind="text/plain") == 415
    assert post(port, b"not json") == 400
    assert post(port, b"[]") == 400
    assert post(port, json.dumps({"fn": "eval"}).encode()) == 400


def test_a_page_that_borrowed_our_address_is_refused(port):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/", b"{}", {"content-type": "application/json", "host": f"evil.example:{port}"})
    with pytest.raises(urllib.error.HTTPError) as problem:
        urllib.request.urlopen(request)
    assert problem.value.code == 403


def test_one_broken_repo_does_not_stop_the_others(finder, shop, monkeypatch, capsys):
    import conf

    monkeypatch.setattr(server, "_finder", finder)
    monkeypatch.setattr(conf, "load", lambda: {"roots": {"shop": str(shop[0]), "broken": "/none"}, "preload": ["broken", "shop"]})
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda *arguments: type("Http", (), {"serve_forever": lambda self: None})())
    monkeypatch.setattr(server.sys, "argv", ["server.py"])
    server.main()
    printed = capsys.readouterr().out
    assert "NOT loaded broken" in printed and "projects loaded: 1" in printed and printed.endswith("ready\n")
    assert not (shop[1] / "dbs/broken.db").exists()


def test_a_crash_is_reported_and_the_server_goes_on(port, monkeypatch, capsys):
    monkeypatch.setitem(server.FUNCTIONS, "find", lambda **question: 1 / 0)
    with pytest.raises(client.ServerError, match="ZeroDivisionError"):
        client.call("find")
    assert client.call("show", repo="shop", symbol="src/money/formatPrice.ts#formatPrice")
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_no_server_is_explained(monkeypatch):
    monkeypatch.setattr(client, "PORT", 1)
    with pytest.raises(client.ServerError, match="is server.py running"):
        client.call("status", repo="shop")


def test_parallel_questions_get_their_own_answers(port):
    wanted = {"formatPrice": "src/money/formatPrice.ts#formatPrice", "withTimeout": "src/async/withTimeout.ts#withTimeout"}
    wrong = []

    def ask(name):
        for _ in range(10):
            if client.call("find", repo="shop", todo=name, names=[name])[0]["symbol"] != wanted[name]:
                wrong.append(name)

    threads = [threading.Thread(target=ask, args=(name,)) for name in list(wanted) * 4]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert not wrong


@pytest.mark.parametrize("variable, saved, expected", [
    (None, None, 8765),
    (None, 9001, 9001),
    ("9002", 9001, 9002),  # the environment wins, for the server and for its callers alike
])
def test_server_and_client_agree_on_the_port(variable, saved, expected, monkeypatch):
    monkeypatch.delenv("CODE_INDEX_PORT", raising=False)
    if variable:
        monkeypatch.setenv("CODE_INDEX_PORT", variable)
    monkeypatch.setattr(conf, "load", lambda: {"port": saved} if saved else {})
    listening = []
    monkeypatch.setattr(server.sys, "argv", ["server.py"])
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda address, handler: listening.append(address) or _Idle())
    monkeypatch.setattr(server, "finder", lambda: _Idle())
    server.main()
    assert listening == [("127.0.0.1", expected)]
    assert conf.port() == expected


class _Idle:
    """Stands in for the listening server and for the finder, so main() returns at once."""
    reranker = "installed"

    def load(self, names):
        return {}

    def serve_forever(self):
        pass
