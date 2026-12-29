"""Which repository a folder is a clone of, whatever the form of its address."""

import os
import re
from functools import lru_cache

from projects import git

LOCAL = "local:"


def origin(root, hops=5):
    """`host/owner/name`, or `local:/folder` for a repo without an address."""
    address = git.ask(root, "remote", "get-url", "origin") if hops else None
    if not address:
        return LOCAL + os.path.realpath(root)
    folder = os.path.join(root, address.removeprefix("file://"))
    if os.path.isdir(folder):
        return origin(folder, hops - 1)
    return _of_address(address) or LOCAL + os.path.realpath(folder)


def _of_address(address):
    """`host/owner/name` for an address on a server, or None."""
    over_ssh = not re.match(r"(?!ssh)\w+://", address)
    plain = re.sub(r"^\w+://", "", re.sub(r"(\.git)?/*$", "", address))
    plain = re.sub(r"^[^/@]*@", "", plain)  # user or token
    host, _, path = plain.partition("/")
    if not host:
        return None
    if ":" in host:  # git@host:owner/name, or host:port/owner/name
        host, _, first = host.partition(":")
        path = path if first.isdigit() else f"{first}/{path}" if path else first
    return f"{real_host(host) if over_ssh else host}/{path.lstrip('/')}".lower()


@lru_cache(maxsize=None)
def real_host(host):
    """The server behind a name in ~/.ssh/config: people with two accounts use such names. Asks no server."""
    try:
        settings = git.run(["ssh", "-G", host]).stdout if re.fullmatch(r"\w[\w.-]*", host) else ""
    except OSError:
        settings = ""
    found = re.search(r"^hostname (\S+)$", settings, re.M)
    return re.sub(r"^ssh\.(?=github\.com$)", "", found.group(1) if found else host)
