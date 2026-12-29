"""Answers of GitHub, also odd ones and none at all."""

import pytest

from projects import git
from projects.github import github_heads


@pytest.mark.parametrize(
    "answer, message",
    [
        ('{"data": {"repositoryOwner": null}}', "there is no acme"),
        ("<html>maintenance</html>", "cannot be read"),
        ('{"data": {}}', "cannot be read"),
    ],
)
def test_an_odd_answer_from_github_is_explained(github, answer, message):
    github.write_text(answer)
    with pytest.raises(git.SyncError, match=message):
        github_heads("acme")


def test_github_problems_are_explained(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(git.SyncError, match="not installed"):
        github_heads("acme")


def test_a_server_that_never_answers_does_not_stop_the_sync():
    with pytest.raises(git.SyncError, match="no answer in 0.1 seconds"):
        git.run(["sleep", "5"], timeout=0.1)
