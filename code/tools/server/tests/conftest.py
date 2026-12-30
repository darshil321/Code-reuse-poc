"""A server that answers about the shop."""

import pytest

from testing.programs import running_server
from tools import client
from tools.server import functions


@pytest.fixture
def port(finder, monkeypatch):
    monkeypatch.setattr(functions, "_finder", finder)
    with running_server() as number:
        monkeypatch.setattr(client, "PORT", number)
        yield number
