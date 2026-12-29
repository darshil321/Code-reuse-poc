"""Which imports mean a file of the project itself, and which packages are missing."""

from pathlib import Path

from bring.pieces.kinds import SCRIPTS
from link.json_text import read_json

OWN_FILES = (".", "/", "~/", "@/", "#")
NODE = set(
    "assert buffer child_process crypto dns events fs http https net os path process stream timers url util worker_threads zlib".split()
)


def missing_packages(target, root, modules):
    """Packages the code imports that no package.json around `target` names."""
    target, root = Path(target), Path(root)
    if target.suffix not in SCRIPTS:
        return []
    folders = [folder for folder in target.parents if folder == root or root in folder.parents]
    known = {name for folder in folders for name in _named_in(folder / "package.json")}
    from_outside = [
        module for module in modules if module and not is_own_file(module) and not module.startswith("node:")
    ]
    return sorted({_package(module) for module in from_outside} - known - NODE)


def is_own_file(module):
    """Whether an import means a file of the project itself, as far as the text can tell."""
    return module.startswith(OWN_FILES)


def _named_in(manifest):
    if not manifest.exists():
        return set()
    content = read_json(manifest.read_text(encoding="utf8", errors="replace"))
    lists = [
        names for part, names in content.items() if part.lower().endswith("dependencies") and isinstance(names, dict)
    ]
    return {name for names in lists for name in names}


def _package(module):
    return "/".join(module.split("/")[: 2 if module.startswith("@") else 1])
