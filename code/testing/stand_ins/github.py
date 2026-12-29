"""A stand-in for the `gh` program."""

import json
import os
import stat


def fake_github(tmp_path, monkeypatch):
    """Answers with the text in tmp_path/answer and clones from the folders under tmp_path. Returns that file."""
    fake, answer = tmp_path / "bin/gh", tmp_path / "answer"
    fake.parent.mkdir()
    fake.write_text(f"""#!/bin/sh
if [ "$1" = api ]; then cat "{answer}"; else shift 2; repo=$1; to=$2; shift 3; git clone "$@" "{tmp_path}/$repo" "$to"; fi
""")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    return answer


def page(owner, repos, more=False):
    """One page of GitHub's answer. repos: {name: commit, or None for an empty repo}."""
    nodes = [
        {"nameWithOwner": f"{owner}/{name}", "defaultBranchRef": oid and {"target": {"oid": oid}}}
        for name, oid in repos.items()
    ]
    return json.dumps(
        {
            "data": {
                "repositoryOwner": {
                    "repositories": {"nodes": nodes, "pageInfo": {"hasNextPage": more, "endCursor": "x"}}
                }
            }
        }
    )
