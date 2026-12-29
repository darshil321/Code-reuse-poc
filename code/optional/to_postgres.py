"""python3 -m optional.to_postgres REPO "postgresql://..."    copy one indexed repo from SQLite into Postgres.

Run schema_postgres.sql once first."""

import json
import sqlite3
import sys

import psycopg

from settings import conf

TABLES = ("repo", "component", "symbol", "edge")


def main():
    repo, address = sys.argv[1:3]
    source = sqlite3.connect(conf.db(repo))
    with psycopg.connect(address) as connection, connection.cursor() as cursor:
        for table in reversed(TABLES):
            cursor.execute(f"delete from {table} where {'name' if table == 'repo' else 'repo'}=%s", (repo,))
        for table in TABLES:
            print(table, _copy(source, cursor, table))


def _copy(source, cursor, table):
    """How many rows were copied."""
    rows, copied = source.execute(f"select * from {table}"), 0
    columns = [description[0] for description in rows.description]
    with cursor.copy(f"copy {table}({','.join(columns)}) from stdin") as target:
        for row in rows:
            target.write_row(_fitting(table, columns, row))
            copied += 1
    return copied


def _fitting(table, columns, row):
    """Postgres takes no zero bytes in a text, and wants an empty JSON object instead of nothing."""
    values = [value.replace("\0", "") if isinstance(value, str) else value for value in row]
    if table == "repo":
        place = columns.index("stats")
        values[place] = json.dumps(json.loads(values[place] or "{}"))
    return values


if __name__ == "__main__":
    main()
