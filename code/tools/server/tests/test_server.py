"""How the server starts."""

import pytest

import server
from settings import conf
from tools import client
from tools.server import functions


def test_one_broken_repo_does_not_stop_the_others(finder, shop, monkeypatch, capsys):
    monkeypatch.setattr(functions, "_finder", finder)
    monkeypatch.setattr(
        conf, "load", lambda: {"roots": {"shop": str(shop[0]), "broken": "/none"}, "preload": ["broken", "shop"]}
    )
    monkeypatch.setattr(
        server, "ThreadingHTTPServer", lambda *arguments: type("Http", (), {"serve_forever": lambda self: None})()
    )
    monkeypatch.setattr(server.sys, "argv", ["server.py"])
    server.main()
    printed = capsys.readouterr().out
    assert "NOT loaded broken" in printed and "projects loaded: 1" in printed and printed.endswith("ready\n")
    assert not (shop[1] / "dbs/broken.db").exists()


def test_no_server_is_explained(monkeypatch):
    monkeypatch.setattr(client, "PORT", 1)
    with pytest.raises(client.ServerError, match="is server.py running"):
        client.call("status", repo="shop")


@pytest.mark.parametrize(
    "variable, saved, expected",
    [
        (None, None, 8765),
        (None, 9001, 9001),
        ("9002", 9001, 9002),  # the environment wins, for the server and for its callers alike
    ],
)
def test_server_and_client_agree_on_the_port(variable, saved, expected, monkeypatch):
    monkeypatch.delenv("CODE_INDEX_PORT", raising=False)
    if variable:
        monkeypatch.setenv("CODE_INDEX_PORT", variable)
    monkeypatch.setattr(conf, "load", lambda: {"port": saved} if saved else {})
    listening = []
    monkeypatch.setattr(server.sys, "argv", ["server.py"])
    monkeypatch.setattr(server, "ThreadingHTTPServer", lambda address, handler: listening.append(address) or _Idle())
    monkeypatch.setattr(functions, "finder", lambda: _Idle())
    server.main()
    assert listening == [("127.0.0.1", expected)]
    assert conf.port() == expected


class _Idle:
    """Stands in for the listening server and for the finder, so main() returns at once."""

    reranker = "installed"

    def load(self, names):
        return {}

    def ready(self):
        return 0

    def serve_forever(self):
        pass
