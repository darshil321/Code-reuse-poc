"""Write everything into a new SQLite file. schema_postgres.sql has the same tables for Postgres."""

import json
import os
import sqlite3

from indexing.rows import component_rows, edge_rows, symbol_rows

SCHEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema_sqlite.sql")
EDGE_COLUMNS = "kind,repo,sha,lang,src_component,src_file,src_symbol,dst_symbol,dst_component,how,confidence,line"


def write_database(target, graph, owners, usage):
    connection = sqlite3.connect(target)
    with open(SCHEMA) as handle:
        connection.executescript(handle.read())
    connection.execute("insert into repo values(?,?,?,?)", _repo_row(graph))
    _insert(connection, "component", component_rows(graph, owners))
    _insert(connection, "symbol", symbol_rows(graph, owners, usage))
    _insert(connection, f"edge({EDGE_COLUMNS})", edge_rows(graph))
    connection.commit()
    connection.close()


def _repo_row(graph):
    scan = graph.scan
    stats = {**graph.outcomes, "excluded_files": scan["excluded"], "failed": len(scan["failed"])}
    return scan["repo"], scan["base"], len(scan["files"]), json.dumps(stats)


def _insert(connection, table, rows):
    if rows:
        connection.executemany(f"insert into {table} values({','.join('?' * len(rows[0]))})", rows)
