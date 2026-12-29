"""Make the tables, and the indexes for the search by meaning."""

from pathlib import Path

FOLDER = Path(__file__).parent
MEANING_INDEXES = "select count(*) from information_schema.indexes where index_type = 'VECTOR'"


def make_tables(connect):
    """connect(statements): the database, made with these statements when it is not there yet."""
    database = connect(statements("tables"))
    if not database.exists():
        database.create().result()


def index_meaning(database):
    """The first time after the first repos are in: Spanner sorts the vectors into groups that it finds at that moment.
    Later again, when much of the code is new: the groups stay as they were found."""
    wanted = statements("meaning")
    if has_meaning_indexes(database):
        names = [statement.split()[3] for statement in wanted]
        wanted = [f"ALTER VECTOR INDEX {name} REBUILD" for name in names]
    database.update_ddl(wanted).result()


def has_meaning_indexes(database):
    with database.snapshot() as snapshot:
        return bool(list(snapshot.execute_sql(MEANING_INDEXES))[0][0])


def statements(name):
    parts = (FOLDER / f"{name}.sql").read_text().split(";\n")
    return [part.strip() for part in parts if part.strip()]
