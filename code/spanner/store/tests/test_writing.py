"""Rows go to Spanner in portions that it accepts."""

import base64
import threading
from contextlib import contextmanager

import pytest

pytest.importorskip("google.cloud.spanner", reason="needs spanner/requirements.txt")
from spanner.store.writing import ROWS_AT_ONCE, Writer  # noqa: E402


class Database:
    """Keeps what each batch was given."""

    def __init__(self):
        self.batches, self._lock = [], threading.Lock()

    @contextmanager
    def batch(self):
        given = Batch()
        yield given
        with self._lock:
            self.batches.append(given)


class Batch:
    def insert_or_update(self, table, columns, values):
        self.table, self.columns, self.values = table, columns, values

    def delete(self, table, keyset):
        self.table, self.values = table, keyset.keys


def test_many_rows_are_split():
    database, size = Database(), ROWS_AT_ONCE["links"]
    rows = [{"target": "shop:1", "id": str(number)} for number in range(size * 2 + 1)]
    Writer(database).write("links", rows)
    assert sorted(len(batch.values) for batch in database.batches) == [1, size, size]
    assert {row[1] for batch in database.batches for row in batch.values} == {row["id"] for row in rows}
    assert all(batch.columns == ("target", "id") for batch in database.batches)


def test_nothing_to_write_asks_nothing():
    database = Database()
    Writer(database).write("functions", [])
    Writer(database).delete("functions", [])
    assert database.batches == []


def test_the_word_counts_are_sent_as_the_library_wants_them():
    database = Database()
    Writer(database).write_repo({"name": "shop", "words": b"\x00\xff"})
    (batch,) = database.batches
    row = dict(zip(batch.columns, batch.values[0], strict=True))
    assert base64.b64decode(row["words"]) == b"\x00\xff" and row["published_at"]
