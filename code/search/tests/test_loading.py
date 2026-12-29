"""Loading projects, and loading them again when one changed."""

import pytest

from search.finder import Finder
from settings import conf
from settings.register import entry, register
from testing.indexing import index_repo
from testing.repos import run_git, write
from testing.sample_repos.three_projects import QUESTION, SLUG, places
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.fixture
def finder(finder_of_three):
    return finder_of_three


def test_loading_again_reads_only_what_changed(finder, projects):
    before = dict(finder.index("first").projects)
    write(projects / "second", {"src/net.ts": SLUG.replace("makeSlug", "shortTitle")})
    run_git(projects / "second", "commit", "-qam", "later")
    index_repo(projects / "second", "second")
    assert finder.load(["first", "second"]) == {}
    after = finder.index("first").projects
    assert (
        set(after) == {"first", "second"}
        and after["first"] is before["first"]
        and after["second"] is not before["second"]
    )
    assert places(finder.find("first", "short title", names=["shortTitle"], scope="others")) == [
        ("second", "src/net.ts#shortTitle")
    ]


@pytest.mark.parametrize(
    "file, content",
    [
        ("second.db", None),
        ("second.vectors.npz", None),
        ("second.vectors.npz", b""),
        ("second.vectors.npz", b"PK half a file"),
        ("second.db", b"no database" * 500),
    ],
)
def test_a_project_that_cannot_be_loaded_is_named_and_left_out(finder, own_home, file, content):
    if content is None:
        (own_home / "dbs" / file).unlink()
    else:
        (own_home / "dbs" / file).write_bytes(content)
    assert list(finder.load(["first", "second", "third", "never-added"])) == ["second", "never-added"]
    assert places(finder.find("first", **QUESTION)) == [("first", "lib/ip.ts#clientIp")]
    assert places(finder.find("third", **QUESTION, scope="others")) == [("first", "lib/ip.ts#clientIp")]


def test_a_question_about_a_project_that_is_not_loaded_yet_keeps_the_others(projects):
    finder = Finder(FakeEmbedder())
    for name in ("first", "second", "third"):
        assert finder.status(name)["repo"] == name
    assert set(finder.index("first").projects) == {"first", "second", "third"}


def test_a_repo_that_moved_is_read_at_its_new_place(finder, projects):
    (projects / "second").rename(projects / "moved")
    register("second", str(projects / "moved"), True, source=entry("second")["source"])
    assert finder.load(["first", "second"]) == {}
    assert finder.show("second", "src/net.ts#clientIp")[0]["code"].startswith("export function clientIp")
    assert finder.index("second").projects["second"].source.root == conf.root("second")
