"""What GitHub says about the repos of an organisation."""

import json
import os

from projects import git
from projects.mirror import mirrors

NEWEST_COMMITS = """
query($owner: String!, $endCursor: String) {
  repositoryOwner(login: $owner) {
    repositories(first: 100, after: $endCursor, ownerAffiliations: OWNER, isArchived: false) {
      nodes { nameWithOwner defaultBranchRef { target { oid } } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""


LIST_TIMEOUT = 60


def github_heads(organisation):
    """{owner/name: newest commit} for every repo of an organisation that the logged-in user may read and that is not
    archived or empty. One question per 100 repos, so it can be asked every minute."""
    question = ["gh", "api", "graphql", "--paginate", "-f", f"owner={organisation}", "-f", f"query={NEWEST_COMMITS}"]
    try:
        done = git.run(question, LIST_TIMEOUT)
    except FileNotFoundError as problem:
        raise git.SyncError("the GitHub command line tool `gh` is not installed") from problem
    if done.returncode:
        raise git.SyncError(f"gh could not list {organisation}: {done.stderr.strip()}")
    try:
        return _heads(organisation, done.stdout)
    except (ValueError, KeyError, TypeError) as problem:
        raise git.SyncError(f"gh gave an answer about {organisation} that cannot be read") from problem


def _heads(organisation, answer):
    owners = [page["data"]["repositoryOwner"] for page in documents(answer)]
    if None in owners:
        raise git.SyncError(f"there is no {organisation} on GitHub, or your login may not see it")
    repos = [repo for owner in owners for repo in owner["repositories"]["nodes"] if repo and repo["defaultBranchRef"]]
    return {repo["nameWithOwner"]: repo["defaultBranchRef"]["target"]["oid"] for repo in repos}


def documents(text):
    """The JSON values in a text that has one after the other: `gh --paginate` prints one per page."""
    decoder, place = json.JSONDecoder(), 0
    while text[place:].strip():
        place += len(text[place:]) - len(text[place:].lstrip())
        value, place = decoder.raw_decode(text, place)
        yield value


def left_over(organisation, repos, config):
    """Projects whose repo is not in the organisation any more: renamed, moved, archived or deleted."""
    folder = os.path.join(os.path.realpath(mirrors()), organisation).casefold() + os.sep
    current = {os.path.join(os.path.realpath(mirrors()), f"{repo}.git").casefold() for repo in repos}
    places = {name: os.path.realpath(root).casefold() for name, root in config["roots"].items()}
    return sorted(name for name, place in places.items() if place.startswith(folder) and place not in current)
