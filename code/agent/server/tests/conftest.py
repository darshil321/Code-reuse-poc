"""A server that answers about the shop."""

import pytest

from agent import client
from agent.server import functions
from testing.programs import running_server


@pytest.fixture
def port(finder, monkeypatch):
    monkeypatch.setattr(functions, "_finder", finder)
    with running_server() as number:
        monkeypatch.setattr(client, "PORT", number)
        yield number
