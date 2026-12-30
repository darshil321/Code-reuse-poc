"""Fixtures for tests that run the entry programs."""

import pytest

from testing.programs import run_program, running_server
from tools.server import functions

WORK_FILE = "src/cart/load.ts"


@pytest.fixture
def run(shop, finder, monkeypatch, tmp_path):
    """Run one of the programs in code/ against the indexed shop."""
    monkeypatch.setattr(functions, "_finder", finder)
    with running_server() as port:
        settings = {
            "CODE_INDEX_PORT": str(port),
            "CODE_GRAPH_HOME": str(shop[1]),
            "TODO_DB": str(tmp_path / "todo.db"),
            "TODO_SESSION": "s1",
        }
        yield lambda script, *arguments, **options: run_program(script, *arguments, **{**settings, **options})


@pytest.fixture
def work_file(shop):
    path = shop[0] / WORK_FILE
    path.write_text("export function loadCart(load: () => Promise<number>) {\n  // TODO(t1)\n}\n")
    yield path
    path.unlink()
