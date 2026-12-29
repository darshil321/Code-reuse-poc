"""Find every package and code folder of a repo."""

import os

from indexing.inventory.inventory import Inventory
from indexing.inventory.manifests import READERS
from indexing.inventory.readme import first_lines
from link.json_text import read_json
from link.package_names import EXAMPLE, from_outside
from parse.file_kinds import FOREIGN_OR_GENERATED

FOLDER_LANGUAGES = ("go", "python", "java")  # there people import folders, so each one with code is a component


def take_inventory(repo, scan, read):
    """read: from a path to the text of the file."""
    inventory, paths = Inventory(), {path: blob for path, blob in scan["allpaths"]}
    for path in paths:
        if os.path.basename(path) in READERS and not _is_left_out(path):
            _add_package(inventory, repo, path, read(path))
    _add_folders(inventory, scan["files"])
    if "" not in inventory.components:
        inventory.add("", "root", repo)
    for root, component in inventory.components.items():
        component.readme = first_lines(root, paths, read)
    return inventory


def _is_left_out(path):
    return bool(FOREIGN_OR_GENERATED.search(path)) or ("/template" in path and path.endswith(".hbs"))


def _add_package(inventory, repo, path, text):
    folder, file = os.path.split(path)
    if file == "package.json" and not EXAMPLE.search(folder):
        inventory.from_npm |= from_outside(read_json(text))
    found = READERS[file](repo, folder, text)
    if found:
        inventory.add(folder, manifest=path, **found)


def _add_folders(inventory, files):
    for file in files:
        inventory.languages[os.path.dirname(file["path"])][file["lang"]] += 1
    for folder in list(inventory.languages):
        if inventory.language_of(folder) in FOLDER_LANGUAGES:
            inventory.add(folder, "dir", folder)
