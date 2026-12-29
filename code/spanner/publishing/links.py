"""Who calls and imports what in a project on this machine, as rows of the shared index."""

import hashlib
import json

from indexed.arrays import open_read_only
from settings import conf

LINKS = """select dst_symbol, src_symbol, kind, src_file, line, confidence from edge
           where dst_symbol is not null and kind in ('calls', 'imports') order by id"""


def links_of(repo, ids):
    """ids: {number in the local index: id in the shared one}. Links to other things than functions stay here."""
    connection = open_read_only(conf.db(repo))
    try:
        found = connection.execute(LINKS).fetchall()
    finally:
        connection.close()
    rows = (_row(ids, link) for link in found if link[0] in ids)
    return list({(row["target"], row["id"]): row for row in rows}.values())


def _row(ids, link):
    target, caller, kind, file, line, certainty = link
    made = {"caller": ids.get(caller), "kind": kind, "file": file, "line": line or 0, "certainty": certainty}
    return {"target": ids[target], "id": _hash(made), **made}


def _hash(made):
    return hashlib.sha256(json.dumps(made).encode()).hexdigest()[:32]
