"""A repo as a dictionary of files, asked what an import means."""

import json

from link.modules import Modules


def modules(files, packages=None):
    code = {path for path in files if not path.endswith(".json")}
    return Modules(code, set(files), lambda path: files.get(path, ""), packages or {})


def config(**options):
    return json.dumps({"compilerOptions": options})
