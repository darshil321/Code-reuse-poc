"""Requests over HTTP: which are answered, and how the others are refused."""

import json
import threading
import urllib.request

import pytest

from tools.client import ServerError, call
from tools.server import functions
from tools.texts.search import find_everywhere


def post(port, body, kind="application/json"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/", body, {"content-type": kind})
    with pytest.raises(urllib.error.HTTPError) as problem:
        urllib.request.urlopen(request)
    return problem.value.code


def test_find_through_http_says_how_sure_it_is(port):
    text = find_everywhere("shop", todo="format an amount", names=["formatPrice"], phrases=["price to text"])
    assert text.startswith("MATCH: ") and "src/money/formatPrice.ts#formatPrice" in text and "behind" not in text


def test_errors_reach_the_caller_as_errors(port):
    with pytest.raises(ServerError, match="not indexed"):
        call("find", repo="nope", todo="x")
    with pytest.raises(ServerError, match="unexpected keyword"):
        call("find", repo="shop", todo="x", colour="red")


def test_bad_requests_are_refused(port):
    assert post(port, b"{}", kind="text/plain") == 415
    assert post(port, b"not json") == 400
    assert post(port, b"[]") == 400
    assert post(port, json.dumps({"fn": "eval"}).encode()) == 400


def test_a_page_that_borrowed_our_address_is_refused(port):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/", b"{}", {"content-type": "application/json", "host": f"evil.example:{port}"}
    )
    with pytest.raises(urllib.error.HTTPError) as problem:
        urllib.request.urlopen(request)
    assert problem.value.code == 403


def test_a_crash_is_reported_and_the_server_goes_on(port, monkeypatch, capsys):
    monkeypatch.setitem(functions.FUNCTIONS, "find", lambda **question: 1 / 0)
    with pytest.raises(ServerError, match="ZeroDivisionError"):
        call("find")
    assert call("show", repo="shop", symbol="src/money/formatPrice.ts#formatPrice")
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_parallel_questions_get_their_own_answers(port):
    wanted = {
        "formatPrice": "src/money/formatPrice.ts#formatPrice",
        "withTimeout": "src/async/withTimeout.ts#withTimeout",
    }
    wrong = []

    def ask(name):
        for _ in range(10):
            if call("find", repo="shop", todo=name, names=[name])[0]["symbol"] != wanted[name]:
                wrong.append(name)

    threads = [threading.Thread(target=ask, args=(name,)) for name in list(wanted) * 4]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert not wrong
