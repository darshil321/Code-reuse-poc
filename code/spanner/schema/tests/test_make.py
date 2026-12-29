"""The tables fit what is written to them."""

import re
from contextlib import contextmanager

import pytest

from spanner.publishing.functions import functions_of
from spanner.publishing.links import links_of
from spanner.schema.make import index_meaning, statements


def columns(table):
    made = next(text for text in statements("tables") if text.startswith(f"CREATE TABLE {table} "))
    names = re.findall(r"^  (\w+) (?!TOKENLIST)", made, re.M)
    return set(names)


def test_every_column_is_filled(shop):
    functions, ids = functions_of("shop")
    links = links_of("shop", ids)
    assert functions and links
    assert all(set(row) == columns("functions") for row in functions)
    assert all(set(row) == columns("links") for row in links)
    assert len({row["id"] for row in functions}) == len(functions)


class Database:
    def __init__(self, vector_indexes):
        self._found, self.asked = vector_indexes, []

    @contextmanager
    def snapshot(self):
        yield self

    def execute_sql(self, sql):
        return [[self._found]]

    def update_ddl(self, wanted):
        self.asked = wanted
        return self

    def result(self):
        return None


@pytest.mark.parametrize("there, first_word", [(0, "CREATE"), (2, "ALTER")])
def test_vector_indexes_are_made_once_and_sorted_again_later(there, first_word):
    database = Database(there)
    index_meaning(database)
    assert len(database.asked) == 2 and all(statement.startswith(first_word) for statement in database.asked)
