"""What is private here is private in the shared index."""

from commands.privacy import set_private
from spanner.publishing.entries import follow_privacy
from testing.shared_index import publish
from testing.stand_ins.spanner import FakeSpanner


def test_private_stays_private_until_somebody_shares_it(store):
    set_private("second", True)
    publish(store)
    assert store.entries["second"]["is_private"]
    set_private("second", False)
    store.entries["second"]["build"] = "older"
    publish(store)
    assert store.entries["second"]["is_private"]  # another machine may have said so
    follow_privacy(store, store, shared_again="second")
    assert not store.entries["second"]["is_private"]


def test_a_private_project_is_never_there_as_a_public_one(projects):
    set_private("second", True)
    store = FakeSpanner()
    seen, write_repo = [], store.write_repo
    store.write_repo = lambda entry: (seen.append((entry["name"], entry["is_private"])), write_repo(entry))
    publish(store)
    assert {is_private for name, is_private in seen if name == "second"} == {True}
