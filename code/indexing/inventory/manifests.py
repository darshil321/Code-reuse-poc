"""What the package files of each language say. Every reader gives the kind, name and needs of a component, or None."""

import re

from link.json_text import as_dict, read_json

NEEDS = ("dependencies", "devDependencies", "peerDependencies")


def _npm(repo, folder, text):
    manifest = read_json(text)
    if not manifest.get("name") and folder:
        return None
    return {
        "kind": "npm",
        "name": manifest.get("name") or repo,
        "needs": [name for field in NEEDS for name in as_dict(manifest.get(field))],
        "description": str(manifest.get("description") or ""),
    }


def _kibana_plugin(repo, folder, text):
    manifest = read_json(text)
    owner, plugin = manifest.get("owner"), manifest.get("plugin") or {}
    return {
        "kind": "npm",
        "name": manifest.get("id") or folder,
        "owner": ",".join(owner) if isinstance(owner, list) else owner,
        "description": str(manifest.get("description") or plugin.get("description") or ""),
    }


def _go_module(repo, folder, text):
    needs = re.findall(r"^\s*(?:require\s+)?([\w.-]+\.[\w./-]+)\s+v", text, re.M)
    return {"kind": "gomod", "name": _first(r"^module\s+(\S+)", text) or folder, "needs": needs}


def _python_project(repo, folder, text):
    needs = re.findall(r"""^\s*["']([A-Za-z][\w.-]+)[^"']*["'],?\s*$""", text, re.M)
    description = _first(r"""^description\s*=\s*["']([^"']+)""", text) or ""
    name = _first(r"""^name\s*=\s*["']([^"']+)""", text) or folder or repo
    return {"kind": "py", "name": name, "needs": needs, "description": description}


def _gradle_project(repo, folder, text):
    needs = re.findall(r"""project\([^)]*?["'](:[\w:.-]+)["']""", text)
    return {"kind": "gradle", "name": ":" + folder.replace("/", ":"), "needs": needs}


def _first(pattern, text):
    found = re.search(pattern, text, re.M)
    return found.group(1) if found else None


READERS = {
    "package.json": _npm,
    "kibana.jsonc": _kibana_plugin,
    "go.mod": _go_module,
    "pyproject.toml": _python_project,
    "build.gradle": _gradle_project,
}
