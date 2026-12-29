"""Which Spanner database holds the shared index.

CODE_GRAPH_SPANNER names it, as project/instance/database. Google's emulator is used instead when SPANNER_EMULATOR_HOST is set.
"""

import os
import sys


def is_shared():
    return bool(os.environ.get("CODE_GRAPH_SPANNER"))


def connect(first_statements=()):
    """The database. first_statements: what it is made with, when it is not there yet."""
    project, instance, database = _parts(os.environ.get("CODE_GRAPH_SPANNER", ""))
    return _library().Client(project).instance(instance).database(database, ddl_statements=first_statements)


def make_emulated_instance():
    """The emulator starts empty. A real instance costs money, so its owner makes it."""
    if os.environ.get("SPANNER_EMULATOR_HOST"):
        project, name, _ = _parts(os.environ.get("CODE_GRAPH_SPANNER", ""))
        client = _library().Client(project)
        instance = client.instance(name, f"{client.project_name}/instanceConfigs/emulator-config", node_count=1)
        if not instance.exists():
            instance.create().result()


def _parts(address):
    parts = address.split("/")
    if len(parts) != 3 or not all(parts):
        sys.exit("set CODE_GRAPH_SPANNER to project/instance/database")
    return parts


def _library():
    try:
        from google.cloud import spanner
    except ImportError:
        sys.exit("run python3 -m pip install -r spanner/requirements.txt first")
    return spanner
