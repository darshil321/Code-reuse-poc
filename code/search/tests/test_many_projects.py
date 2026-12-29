"""One search over many projects: what is found where, and what stays private."""

import pytest

from commands.privacy import set_private
from search.finder import Finder
from testing.indexing import index_repo
from testing.repos import make_repo
from testing.sample_repos.three_projects import QUESTION, places
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.fixture
def finder(finder_of_three):
    return finder_of_three


def test_the_own_project_and_the_others_are_searched_apart(finder):
    assert places(finder.find("first", **QUESTION)) == [("first", "lib/ip.ts#clientIp")]
    assert places(finder.find("first", **QUESTION, scope="others")) == [("second", "src/net.ts#clientIp")]
    assert {project for project, _ in places(finder.find("third", **QUESTION, scope="others"))} == {"first", "second"}


def test_a_function_can_be_hidden_in_one_project_only(finder):
    found = finder.find("third", **QUESTION, scope="others", hide=[("first", "lib/ip.ts", "clientIp")])
    assert places(found) == [("second", "src/net.ts#clientIp")]


def test_a_private_project_is_searched_only_from_inside(finder):
    set_private("second", True)
    assert finder.find("first", **QUESTION, scope="others") == []
    assert places(finder.find("second", **QUESTION)) == [("second", "src/net.ts#clientIp")]


def test_twins_need_the_same_name_and_much_the_same_code(own_home, tmp_path):
    same = "export function handler(request: Request) {\n  return saveOrder(request.body);\n}\n"
    other = "export function handler(event: Event) {\n  const picture = resize(event.image);\n  upload(picture);\n}\n"
    for name, code in {"one": same, "two": same, "three": other}.items():
        index_repo(make_repo(tmp_path / name, {"a.ts": code}), name)
    finder = Finder(FakeEmbedder())
    finder.load(["one", "two", "three"])
    index = finder.index("one")
    assert [index.rows[i]["project"] for i in index.twins(0)] == ["two"]
