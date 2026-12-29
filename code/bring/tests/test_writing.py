"""Changing code and writing new files."""

import pytest

from bring import writing


def test_changes_are_made_everywhere_or_refused():
    assert writing.changed(["f(a) + f(b)", "x"], [{"old": "f(", "new": "g("}, {"old": "x", "new": "y"}]) == [
        "g(a) + g(b)",
        "y",
    ]
    with pytest.raises(ValueError, match="not in the code: 'nope'"):
        writing.changed(["f(a)"], [{"old": "f", "new": "g"}, {"old": "nope", "new": ""}])
    with pytest.raises(ValueError, match="empty"):
        writing.changed(["f(a)"], [{"old": "", "new": "g"}])


def test_only_new_files_inside_the_project_are_written(tmp_path):
    root = tmp_path / "shop"
    (root / ".git").mkdir(parents=True)
    (root / "old.ts").write_text("mine")
    (root / "out").symlink_to(tmp_path)
    for bad in ("../x.ts", "/tmp/x.ts", "out/x.ts", ".git/x.ts", ".GIT/hooks/x.ts", ""):
        with pytest.raises(ValueError, match="inside this project"):
            writing.write(root, [("src/fine.ts", "code"), (bad, "code")])
    with pytest.raises(ValueError, match="is there already"):
        writing.write(root, [("src/fine.ts", "code"), ("old.ts", "code")])
    assert not (root / "src").exists()
    writing.write(root, [("src/new/x.ts", "code")])
    assert (root / "src/new/x.ts").read_text() == "code" and (root / "old.ts").read_text() == "mine"


def test_nothing_stays_behind_when_one_file_cannot_be_written(tmp_path):
    (tmp_path / "keep.ts").write_text("a file")
    with pytest.raises(ValueError, match="Nothing was written"):
        writing.write(tmp_path, [("src/a.ts", "code"), ("keep.ts/b.ts", "code")])
    with pytest.raises(ValueError, match="same place"):
        writing.write(tmp_path, [("src/a.ts", "code"), ("src/A.ts", "code")])
    assert not (tmp_path / "src/a.ts").exists()


def test_places_are_told_from_the_top_of_the_project(tmp_path):
    assert writing.inside(tmp_path, str(tmp_path / "src/x.ts")) == "src/x.ts" == writing.inside(tmp_path, "./src//x.ts")
    with pytest.raises(ValueError, match="inside this project"):
        writing.inside(tmp_path, "/etc/x.ts")
