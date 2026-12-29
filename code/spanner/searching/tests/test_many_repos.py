"""Several projects in the shared index: what is found where, and what stays private."""

import pytest

from spanner.publishing.entries import take_out
from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.three_projects import QUESTION, SLUG, places
from testing.shared_index import publish

FIRST, SECOND = ("first", "lib/ip.ts#clientIp"), ("second", "src/net.ts#clientIp")


def test_the_own_project_and_the_others_are_searched_apart(shared):
    assert places(shared.find("first", **QUESTION)) == [FIRST]
    assert places(shared.find("first", **QUESTION, scope="others")) == [SECOND]
    assert shared.ready() == 3 and set(places(shared.find("third", **QUESTION, scope="others"))) == {FIRST, SECOND}


def test_a_function_can_be_hidden(shared):
    found = shared.find("third", **QUESTION, scope="others", hide=[("first", "lib/ip.ts", "clientIp")])
    assert places(found) == [SECOND]


def test_a_private_project_is_open_only_from_inside(shared, store):
    store.entries["second"]["is_private"] = True
    assert shared.find("first", **QUESTION, scope="others") == []
    assert places(shared.find("second", **QUESTION)) == [SECOND]
    for ask in (shared.take, lambda *rest: shared.who_uses(rest[0], rest[2], project=rest[1])):
        with pytest.raises(LookupError, match="can be used here"):
            ask("first", *SECOND)


def test_a_project_that_is_not_complete_yet_is_not_shown(shared, store):
    store.entries["second"]["build"] = None
    assert shared.find("first", **QUESTION, scope="others") == []
    with pytest.raises(LookupError, match="shared.py publish second"):
        shared.find("second", **QUESTION)


def test_vectors_of_another_model_are_not_compared(shared, store):
    store.entries["second"]["model"] = "another"
    assert shared.find("first", **QUESTION, scope="others") == []


def test_what_is_published_while_the_server_runs_is_found(shared, store, projects):
    shared.find("first", **QUESTION)
    write(projects / "second", {"src/net.ts": SLUG.replace("makeSlug", "shortTitle")})
    run_git(projects / "second", "commit", "-qam", "later")
    index_repo(projects / "second", "second")
    publish(store)
    found = shared.find("first", "short title", names=["shortTitle"], scope="others")
    assert places(found)[0] == ("second", "src/net.ts#shortTitle")
    take_out(store, store, "second")
    assert "second" not in {
        project for project, _ in places(shared.find("first", "short title", names=["shortTitle"], scope="others"))
    }


def test_a_project_is_known_by_its_address(shared, store):
    store.entries["second"].update(origin="github.com/acme/second", build="newer")
    assert shared.named("github.com/acme/second") == "second" and shared.named("github.com/acme/none") is None
