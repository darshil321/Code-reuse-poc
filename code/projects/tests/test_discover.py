"""Finding the repo around a folder."""

from commands.add import add
from projects.discover import project_at
from testing.place import CODE
from testing.sample_repos.small_repos import small_repo


def test_the_project_is_known_by_place_or_by_origin(register_only, tmp_path):
    address = "git@github.com:acme/shop.git"
    add(str(small_repo(tmp_path / "one", "x", address)), "shop")
    (tmp_path / "one/deep").mkdir()
    assert project_at(str(tmp_path / "one/deep")) == "shop"
    assert project_at(str(small_repo(tmp_path / "two", "y", address))) == "shop"
    assert project_at(str(small_repo(tmp_path / "three", "z"))) is None
    assert project_at(str(CODE.parents[0].parent.parent.parent)) is None
