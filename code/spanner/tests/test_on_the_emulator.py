"""The same questions to a real Spanner database: Google's emulator. Without one these tests are skipped.

docker run -p 9010:9010 gcr.io/cloud-spanner-emulator/emulator
SPANNER_EMULATOR_HOST=localhost:9010 python3 -m pytest code/spanner/tests
"""

import os
import uuid

import pytest

if not os.environ.get("SPANNER_EMULATOR_HOST"):
    pytest.skip("no emulator is running", allow_module_level=True)

from spanner.address import connect, make_emulated_instance
from spanner.connection import open_shared
from spanner.publishing.entries import take_out
from spanner.publishing.publish import publish_what_changed
from spanner.schema.make import index_meaning, make_tables
from testing.shared_index import publish, shared_finder
from testing.stand_ins.spanner import FakeSpanner

PRICE = "src/money/formatPrice.ts#formatPrice"
QUESTION = {"todo": "format an amount", "names": ["formatPrice"], "phrases": ["price to text"], "draft": "price / 100"}
GRAPH = """graph code_graph match (caller:Function)-[use:Uses]->{1,3}(f:Function {name: 'formatPrice'})
           return distinct caller.name as name order by name"""


@pytest.fixture
def database(monkeypatch):
    monkeypatch.setenv("CODE_GRAPH_SPANNER", f"test-project/test-instance/code-{uuid.uuid4().hex[:12]}")
    make_emulated_instance()
    make_tables(connect)
    made = connect()
    yield made
    made.drop()


@pytest.fixture
def both(database, shop, monkeypatch):
    """(finder on the emulator, finder on the stand-in)"""
    reader, writer = open_shared()
    assert publish_what_changed(reader, writer) == [] == publish_what_changed(reader, writer)
    stand_in = FakeSpanner()
    publish(stand_in)
    return shared_finder(reader, monkeypatch), shared_finder(stand_in, monkeypatch)


def test_it_answers_like_the_stand_in(both, database):
    real, stand_in = both
    wanted = stand_in.find("shop", **QUESTION)
    assert [one["symbol"] for one in real.find("shop", **QUESTION)] == [one["symbol"] for one in wanted]
    assert real.who_uses("shop", PRICE, depth=2) == stand_in.who_uses("shop", PRICE, depth=2)
    assert real.take("shop", "shop", PRICE) == stand_in.take("shop", "shop", PRICE)
    index_meaning(database)
    assert real.find("shop", **QUESTION)[0]["symbol"] == wanted[0]["symbol"]


def test_the_links_are_a_graph(both, database):
    with database.snapshot() as snapshot:
        assert ["cartTotal"] in [list(row) for row in snapshot.execute_sql(GRAPH)]


def test_a_project_can_be_taken_out(both):
    reader, writer = open_shared()
    take_out(reader, writer, "shop")
    assert reader.repos() == [] and writer.digests("shop") == {} and writer.link_keys("shop") == set()
