"""graph.py watch with real repos and as a command."""

import os
import subprocess
import sys

from commands.upkeep.look import look
from testing.place import CODE
from testing.repos import make_repo, run_git, write
from testing.sample_repos.shop import FILES


def test_look_sees_commits_and_branches(tmp_path):
    root = make_repo(tmp_path / "all/shop", FILES)
    before = look(str(tmp_path / "all"))
    assert look(str(tmp_path / "all")) == before
    write(root, {"new.ts": "export const a = () => 1;\n"})
    assert look(str(tmp_path / "all")) == before  # not committed
    run_git(root, "add", "-A")
    run_git(root, "commit", "-qm", "new")
    assert look(str(tmp_path / "all")) != before


def test_it_does_not_start_without_the_models(tmp_path):
    """The real command, without models: it says so and does not start."""
    environment = {**os.environ, "CODE_GRAPH_HOME": str(tmp_path / "home"), "CODE_GRAPH_MODELS": str(tmp_path / "none")}
    command = [sys.executable, str(CODE / "graph.py"), "watch", str(tmp_path)]
    done = subprocess.run(command, capture_output=True, text=True, env=environment)
    assert done.returncode and "graph.py models" in done.stderr
    assert subprocess.run([*command, "--every", "1"], capture_output=True, text=True, env=environment).returncode == 2
