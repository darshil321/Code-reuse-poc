"""graph.py private and share: who gets to see the code of a project."""

from settings import conf, private
from settings.locks import config_lock, write_config
from spanner.address import is_shared


def set_private(name, wanted):
    """For the repository behind `name`, so for its other names and clones as well. Prints every name that changes."""
    if wanted or name not in conf.private():
        conf.root(name)
    with config_lock():
        config = conf.load()
        before = conf.private()
        groups = private.mark(config, name) if wanted else private.share(config.get("private", []), name)
        write_config({**config, "private": groups, "private_asked": config.get("private_asked", 0) + 1})
        changed = conf.private() ^ before
    if is_shared():
        _tell_the_shared_index(None if wanted else name)
    print(
        ", ".join(sorted(changed | {name})),
        "searched only from inside" if wanted else "shown to people working on other projects",
    )


def _tell_the_shared_index(shared_again):
    from spanner.connection import bring_privacy

    bring_privacy(shared_again)
