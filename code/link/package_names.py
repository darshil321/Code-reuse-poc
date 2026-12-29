"""Which folder a package name of this repo stands for."""

import re

from link.json_text import as_dict

FROM_HERE = re.compile(
    r"(workspace|file|link|portal):|\*$"
)  # the version that a package in the same repo is asked for with
EXAMPLE = re.compile(r"(^|/)(examples?|samples?|demos?|fixtures?|templates?|__\w+__|tests?|e2e|playground)(/|$)")


def main_package(folders, comes_from_outside=False):
    """Of the folders whose package.json gives the same name, the one that an import of that name means. None when unclear.

    comes_from_outside: the repo gets a package of that name from npm, so one among its test files is a stand-in.
    """
    real = [folder for folder in folders if not EXAMPLE.search(folder)] or ([] if comes_from_outside else folders)
    if not real:
        return None
    first = min(real, key=lambda folder: (folder.count("/") + bool(folder), folder))
    inside = all(folder == first or not first or folder.startswith(first + "/") for folder in real)
    return first if inside else None


def from_outside(manifest):
    """The packages that a package.json gets from npm, not from a folder of the same repo."""
    fields = (as_dict(manifest.get(field)) for field in ("dependencies", "devDependencies", "peerDependencies"))
    return {
        name
        for field in fields
        for name, wanted in field.items()
        if isinstance(wanted, str) and not FROM_HERE.match(wanted)
    }
