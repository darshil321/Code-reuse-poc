"""Fetch the model files once, and refuse one whose SHA-256 is not the expected one."""

import hashlib
import os
import tempfile
import urllib.request

from meaning.specs import FOLDER, ModelMissing

DOWNLOAD_TIMEOUT = 60


def require(spec):
    if not installed(spec):
        raise ModelMissing(f"{spec.name} is not in {FOLDER}: run python3 graph.py models")
    return (str(spec.path(file)) for file, _ in spec.files)


def installed(spec):
    return all(spec.path(file).exists() for file, _ in spec.files)


def download(spec):
    """Fetch what is missing."""
    for file, expected in spec.files:
        target = spec.path(file)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            _fetch(f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/{file}", target, expected)


def _fetch(url, target, expected):
    """The file only gets its final name after its checksum is right."""
    handle, partial = tempfile.mkstemp(dir=target.parent, suffix=".part")
    try:
        with os.fdopen(handle, "wb") as out, urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT) as response:
            found = _copy(response, out)
        if found != expected:
            raise RuntimeError(f"{url}: checksum is {found}, expected {expected}")
        os.replace(partial, target)
    finally:
        if os.path.exists(partial):
            os.remove(partial)


def _copy(response, out):
    """Write the answer to `out`. Returns its checksum."""
    digest = hashlib.sha256()
    while chunk := response.read(1 << 20):
        digest.update(chunk)
        out.write(chunk)
    return digest.hexdigest()
