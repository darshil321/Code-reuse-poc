"""What config.json says about one project."""

from settings import conf, private
from settings.locks import config_lock, write_config


def entry(name):
    """What config.json says about a project, in the form that register() takes."""
    config = conf.load()
    return {
        "root": config["roots"].get(name),
        "ready": name in config["preload"],
        "branch": conf.branch(name),
        "source": config.get("origins", {}).get(name),
    }


def register(name, root, ready, branch="HEAD", source=None, back_to=None):
    """Point `name` at the repository `source` in `root`. Only a ready project is loaded by the server. root=None forgets it.

    back_to: the privacy() from before a run that failed.
    """
    with config_lock():
        config = conf.load()
        write_config(
            {
                **config,
                "roots": _settled(config, "roots", name, root),
                "origins": _settled(config, "origins", name, source),
                "branches": _settled(config, "branches", name, None if branch == "HEAD" else branch),
                "private": _private_groups(config, name, root, source, back_to),
                "followed": [other for other in config.get("followed", []) if other != name or root is not None],
                "preload": sorted({*config["preload"], name} if ready else {*config["preload"]} - {name}),
            }
        )


def _settled(config, part, name, value):
    """One part of config.json with a new value for `name`; None takes the name out."""
    others = {other: known for other, known in config.get(part, {}).items() if other != name}
    return others if value is None else {**others, name: value}


def _private_groups(config, name, root, source, back_to):
    """After a run that failed the list from before comes back, unless somebody changed it since: then what is marked stays
    marked, because hiding too much is the smaller mistake."""
    groups, asked = privacy(config)
    if back_to:
        return back_to[0] if asked == back_to[1] else groups
    return groups if root is None else private.follow(groups, name, root, source)


def privacy(config):
    """The private list, and how often somebody changed it by hand."""
    return config.get("private", []), config.get("private_asked", 0)


def set_followed(name, wanted):
    with config_lock():
        config = conf.load()
        others = [other for other in config.get("followed", []) if other != name]
        write_config({**config, "followed": sorted([*others, name]) if wanted else others})
