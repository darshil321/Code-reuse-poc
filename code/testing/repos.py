"""Make small git repos."""

import subprocess


def run_git(root, *arguments):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run(
        ["git", "-C", str(root), *identity, *arguments], check=True, capture_output=True, text=True
    ).stdout


def write(root, files):
    for path, content in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(content)


def make_repo(root, files):
    write(root, files)
    run_git(root, "init", "-q")
    run_git(root, "add", "-Af")
    run_git(root, "commit", "-qm", "first")
    return root


def commit(root, message="next"):
    run_git(root, "add", "-A")
    run_git(root, "commit", "-qm", message)


def head(root):
    return run_git(root, "rev-parse", "HEAD").strip()
