"""Keeping many projects indexed: which repos are found, under which names, and what a second run does."""
import json
import os
import shutil
import stat
import subprocess
import threading
import time

import conf
import conftest
import fleet
import graph
import models
import numpy as np
import pytest
from conftest import FakeEmbedder, git, make_repo, write

CODE = "export function {0}() {{\n  return 1;\n}}\n"


@pytest.fixture
def pipeline(own_home, monkeypatch):
    """graph.py with the real scripts and the stand-in for the model."""
    import build_vectors

    run_script = graph.step
    monkeypatch.setattr(models, "Embedder", FakeEmbedder)
    monkeypatch.setattr(models, "installed", lambda spec: True)
    monkeypatch.setattr(graph, "step", lambda script, *rest: (
        build_vectors.build(*rest) if script == "build_vectors.py" else run_script(script, *rest)))
    return own_home


@pytest.fixture
def register_only(own_home, monkeypatch):
    """graph.py without reading any code, for what depends only on names, folders and addresses."""
    monkeypatch.setattr(models, "installed", lambda spec: True)
    monkeypatch.setattr(graph, "build", lambda name, sha: None)
    return own_home


def project(root, name, origin=None):
    make_repo(root, {"a.ts": CODE.format(name)})
    if origin:
        git(root, "remote", "add", "origin", origin)
    return root


def test_origin_reads_every_form_of_address(tmp_path):
    forms = ("git@github.com:Acme/Shop.git", "https://github.com/acme/shop", "ssh://git@github.com:22/acme/shop.git/",
             "https://user:secret@github.com/acme/shop.git")
    for i, address in enumerate(forms):
        assert fleet.origin(str(project(tmp_path / str(i), "x", address))) == "github.com/acme/shop"
    assert fleet.origin(str(project(tmp_path / "other", "x", "git@gitlab.com:acme/shop.git"))) == "gitlab.com/acme/shop"
    alone = project(tmp_path / "none", "x")
    assert fleet.origin(str(alone)) == f"local:{alone.resolve()}"
    for i, address in enumerate((str(alone), f"file://{alone}", "../none")):
        assert fleet.origin(str(project(tmp_path / f"copy{i}", "x", address))) == f"local:{alone.resolve()}"
    assert fleet.origin(str(project(tmp_path / "gone", "x", "/no/such/folder"))) == "local:/no/such/folder"


def test_names_from_the_ssh_settings_lead_to_the_same_repository(tmp_path, monkeypatch):
    ssh = tmp_path / "bin/ssh"
    ssh.parent.mkdir()
    ssh.write_text('#!/bin/sh\ncase "$2" in work) echo "hostname github.com";; *) echo "hostname $2";; esac\n')
    ssh.chmod(ssh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{ssh.parent}:{os.environ['PATH']}")
    fleet.real_host.cache_clear()
    for i, address in enumerate(("git@work:acme/shop.git", "ssh://git@ssh.github.com:443/acme/shop.git", "work:acme/shop")):
        assert fleet.origin(str(project(tmp_path / str(i), "x", address))) == "github.com/acme/shop"
    fleet.real_host.cache_clear()


def test_finds_each_project_once(tmp_path):
    project(tmp_path / "shop", "a", "git@github.com:acme/shop.git")
    project(tmp_path / "shop-again", "b", "https://github.com/acme/shop")
    project(tmp_path / "other/shop", "c", "https://github.com/rival/shop")
    project(tmp_path / "shop/inner", "d")
    project(tmp_path / "shop/node_modules/dep", "e")
    git(tmp_path / "shop", "worktree", "add", "-q", str(tmp_path / "shop-branch"))
    found, nothing = list(fleet.repos_under(str(tmp_path))), {"roots": {}, "preload": []}
    assert list(fleet.choose(found, nothing, owner="Rival")) == ["shop"]
    top = os.path.realpath(tmp_path)
    assert {name: os.path.relpath(root, top) for name, root in fleet.choose(found, nothing).items()} == {
        "shop": "other/shop", "acme-shop": "shop", "inner": "shop/inner"}


def test_names_that_differ_only_in_case_are_two_names(tmp_path):
    roots = [str(project(tmp_path / str(i), "x", f"https://github.com/{owner}/{name}"))
             for i, (owner, name) in enumerate((("a", "Core"), ("b", "core"), ("b.x", "core"), ("b-x", "core")))]
    names = list(fleet.choose(roots, {"roots": {}, "preload": []}))
    assert names == ["core", "b-core", "b.x-core", "b-x-core"]
    assert list(fleet.choose(roots[:1], {"roots": {"CORE": "/elsewhere"}, "preload": []})) == ["a-core"]


def test_repos_with_the_same_folder_name_keep_their_own_index(pipeline, tmp_path, capsys):
    for client in "xyz":
        project(tmp_path / f"all/{client}/backend", f"from{client.upper()}")
    assert graph.sync(str(tmp_path / "all")) == []
    first = conf.load()
    assert len(first["roots"]) == 3 and "3 indexed" in capsys.readouterr().out
    assert graph.sync(str(tmp_path / "all")) == []
    assert "0 indexed, 3 already up to date" in capsys.readouterr().out and conf.load() == first


def shown():
    """The projects whose code people in other projects get to see."""
    return set(conf.load()["roots"]) - conf.private()


SECRET = "git@github.com:acme/secret.git"


def test_a_private_project_does_not_come_back_through_a_second_clone(register_only, tmp_path):
    from types import SimpleNamespace

    from finder import others

    graph.add(str(project(tmp_path / "one", "x", SECRET)), "secret")
    graph.set_private("secret", True)
    second = project(tmp_path / "all/clone", "x", SECRET)
    project(tmp_path / "all/open", "y")
    graph.sync(str(tmp_path / "all"))
    assert set(conf.load()["roots"]) == {"secret", "open"}
    graph.add(str(second), "again")
    assert shown() == {"open"}
    index = SimpleNamespace(projects=["secret", "again", "open"])
    assert others(index, "open") == [] and others(index, "secret") == ["open"]
    graph.set_private("again", False)
    assert shown() == {"secret", "again", "open"} and others(index, "secret") == ["open"]  # its own copy is not another project


def test_a_private_project_stays_private_when_its_name_goes_to_another_repo(register_only, tmp_path):
    first, other = project(tmp_path / "a/backend", "x", SECRET), project(tmp_path / "o/backend", "y", "git@github.com:o/backend.git")
    graph.add(str(first))
    graph.set_private("backend", True)
    graph.remove("backend")
    graph.add(str(other))
    graph.add(str(first), "again")
    assert shown() == set()
    graph.set_private("backend", False)  # says something about the repo that has the name now, not about the first one
    assert shown() == {"backend"} and conf.private() == {"again"}


def test_a_private_project_stays_private_when_folders_are_swapped(register_only, tmp_path):
    folder = tmp_path / "p"
    project(folder / "app", "x", SECRET)
    graph.sync(str(folder))
    name, = conf.load()["roots"]
    graph.set_private(name, True)
    (folder / "app").rename(folder / "app-old")
    project(folder / "app", "y", "git@github.com:o/app.git")
    for _ in range(2):
        assert graph.sync(str(folder)) == []
        assert conf.load()["roots"] == {name: str((folder / "app-old").resolve()), "app": str((folder / "app").resolve())}
        assert shown() == {"app"}


@pytest.mark.parametrize("address", [None, SECRET])
def test_a_private_project_stays_private_under_a_new_address(register_only, tmp_path, address):
    """Renamed on GitHub, or a clone of a repo that has no address itself."""
    root = project(tmp_path / "one", "x", address)
    graph.add(str(root), "secret")
    graph.set_private("secret", True)
    subprocess.run(["git", "clone", "-q", str(root), str(tmp_path / "all/new")], check=True)
    write(tmp_path / "all/new", {"b.ts": CODE.format("later")})
    git(tmp_path / "all/new", "add", "-A")
    git(tmp_path / "all/new", "commit", "-qm", "later")
    git(tmp_path / "all/new", "remote", "set-url", "origin", "git@github.com:acme/secret-v2.git")
    assert graph.sync(str(tmp_path / "all")) == []
    assert set(conf.load()["roots"]) == {"secret", "secret-v2"} == conf.private()
    graph.set_private("secret-v2", False)
    assert shown() == {"secret-v2"}
    graph.sync(str(tmp_path / "all"))
    graph.add(str(root), "secret")
    assert shown() == {"secret-v2"}
    graph.set_private("secret", False)
    assert conf.private() == frozenset() and conf.load()["private"] == []


def test_making_a_project_private_covers_the_copies_that_are_there(register_only, tmp_path):
    root = project(tmp_path / "a", "x")
    graph.add(str(root))
    subprocess.run(["git", "clone", "-q", str(root), str(tmp_path / "c")], check=True)
    git(tmp_path / "c", "remote", "set-url", "origin", SECRET)
    graph.add(str(tmp_path / "c"))
    graph.add(str(project(tmp_path / "b", "x", SECRET)))  # the same address as c, nothing in common with a
    graph.add(str(project(tmp_path / "open", "y")))
    graph.set_private("a", True)
    assert shown() == {"open"}


def from_starter(starter, folder, name, pushed):
    """A client project that began as a clone of a starter."""
    remote = folder / f"{name}.git"
    subprocess.run(["git", "clone", "-q", str(starter), str(folder / name)], check=True)
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    write(folder / name, {"b.ts": CODE.format(name)})
    git(folder / name, "add", "-A")
    git(folder / name, "commit", "-qm", name)
    git(folder / name, "remote", "set-url", "origin", str(remote))
    if pushed:
        git(folder / name, "push", "-q", "origin", "HEAD")
    git(folder / name, "remote", "set-url", "origin", f"git@github.com:acme/{name}.git")
    graph.add(str(folder / name))


@pytest.mark.parametrize("pushed", [True, False])
def test_projects_that_began_as_the_same_starter_can_be_told_apart(register_only, tmp_path, pushed):
    starter = project(tmp_path / "starter", "x")
    for name in ("one", "two"):
        from_starter(starter, tmp_path, name, pushed)
    graph.add(str(starter))
    graph.set_private("one", True)
    assert "one" not in shown()
    if not pushed:  # all that is known of `one` is the starter's commit, so better hide too much
        assert shown() == set()
        graph.set_private("two", False)
        graph.set_private("starter", False)
    assert shown() == {"two", "starter"} and conf.private() == {"one"}
    graph.add(str(tmp_path / "two"))
    assert shown() == {"two", "starter"}


def test_a_failed_add_leaves_the_private_list_as_it_was(register_only, tmp_path, monkeypatch):
    root = project(tmp_path / "one", "x", SECRET)
    graph.add(str(root), "secret")
    graph.add(str(project(tmp_path / "open", "y")))
    graph.set_private("secret", True)

    def fail(*arguments):
        assert "open" in conf.private()  # it would be this repo's code from here on
        raise subprocess.CalledProcessError(1, ["python", "scan.py"])

    monkeypatch.setattr(graph, "build", fail)
    with pytest.raises(subprocess.CalledProcessError):
        graph.add(str(root), "open")
    assert shown() == {"open"} and conf.root("open") == str((tmp_path / "open").resolve())


def test_a_failed_add_does_not_hide_the_project_that_had_the_name(register_only, tmp_path, monkeypatch):
    open_one = project(tmp_path / "open", "y", "git@github.com:acme/open.git")
    graph.add(str(project(tmp_path / "one", "x", SECRET)), "secret")
    graph.add(str(open_one))
    graph.set_private("secret", True)
    before = conf.load()["private"]
    with monkeypatch.context() as patch:
        patch.setattr(graph, "build", lambda *arguments: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            graph.add(str(tmp_path / "one"), "open")
    assert conf.load()["private"] == before
    git(open_one, "commit", "--allow-empty", "-qm", "later")
    graph.sync(str(tmp_path / "open"))
    assert shown() == {"open"}


def test_a_project_made_private_during_a_run_that_fails_stays_private(register_only, tmp_path, monkeypatch):
    """The other order of the same: somebody else asks for it while the index is being made."""
    root = project(tmp_path / "one", "x", SECRET)
    graph.add(str(root), "secret")

    def fail(*arguments):
        graph.set_private("secret", True)
        raise subprocess.CalledProcessError(1, ["python", "scan.py"])

    with monkeypatch.context() as patch:
        patch.setattr(graph, "build", fail)
        with pytest.raises(subprocess.CalledProcessError):
            graph.add(str(root), "secret")
    assert shown() == set()
    graph.add(str(root), "again")
    assert shown() == set()


@pytest.mark.parametrize("address", [None, SECRET])
def test_remove_forgets_a_project_but_not_that_it_was_private(pipeline, tmp_path, address):
    root = project(tmp_path / "all/one", "x", address)
    graph.add(str(root), "vault")
    graph.set_private("vault", True)
    graph.remove("vault")
    assert conf.load()["roots"] == conf.load()["origins"] == {} and conf.load()["preload"] == []
    assert not [file for folder in ("dbs", "scans") for file in (pipeline / folder).iterdir()] and (root / "a.ts").exists()
    assert fleet.project_at(str(root)) is None
    graph.sync(str(tmp_path / "all"))
    assert len(conf.load()["roots"]) == 1 and shown() == set()
    graph.remove(*conf.load()["roots"])
    graph.set_private("vault", False)  # possible while it is not indexed
    graph.sync(str(tmp_path / "all"))
    assert len(shown()) == 1
    with pytest.raises(conf.UnknownRepo):
        graph.remove("nope")


def test_remove_never_deletes_a_clone_that_somebody_else_made(register_only, tmp_path):
    root = project(register_only / "repos/mine", "x")
    graph.add(str(root))
    graph.remove("mine")
    assert (root / "a.ts").exists() and (root / ".git").exists()


def test_an_address_that_is_not_text_does_not_stop_the_others(pipeline, tmp_path, capsys):
    odd = project(tmp_path / "all/odd", "x", "https://github.com/acme/ADDRESS")
    settings = odd / ".git/config"
    settings.write_bytes(settings.read_bytes().replace(b"ADDRESS", b"\xff\xfe"))
    project(tmp_path / "all/good", "y")
    assert graph.sync(str(tmp_path / "all")) == [] and "2 indexed" in capsys.readouterr().out


def test_an_add_during_a_sync_waits_and_takes_nobodys_place(register_only, tmp_path, monkeypatch, capfd):
    project(tmp_path / "all/api", "x", "git@github.com:one/api.git")
    late = project(tmp_path / "other/api", "y", "git@github.com:two/api.git")
    chosen, problems, choose = threading.Event(), [], fleet.choose

    def slow_choice(*arguments):
        names = choose(*arguments)
        chosen.set()
        time.sleep(0.5)
        return names

    def add_late():
        chosen.wait()
        try:
            graph.add(str(late))
        except SystemExit as problem:
            problems.append(str(problem))

    monkeypatch.setattr(fleet, "choose", slow_choice)
    thread = threading.Thread(target=add_late)
    thread.start()
    graph.sync(str(tmp_path / "all"))
    thread.join()
    assert "already stands for" in problems[0] and "waiting for another" in capfd.readouterr().out
    assert conf.load()["origins"] == {"api": "github.com/one/api"}


def test_add_refuses_a_name_that_differs_only_in_case(register_only, tmp_path):
    graph.add(str(project(tmp_path / "x/shop", "x")))
    with pytest.raises(SystemExit, match="upper and lower case"):
        graph.add(str(project(tmp_path / "y/Shop", "y")))


def vectors_of(dbs, **changed):
    """The same file, as another run or another model would have written it."""
    with np.load(dbs / "shop.vectors.npz") as stored:
        content = {**stored, **changed}
    np.savez(dbs / "shop.vectors.npz", **content)


@pytest.mark.parametrize("damage", [
    lambda dbs: vectors_of(dbs, build="an earlier run"),
    lambda dbs: vectors_of(dbs, model="another model"),
    lambda dbs: (dbs / "shop.vectors.npz").unlink(),
    lambda dbs: (dbs / "shop.vectors.npz").write_bytes(b""),
    lambda dbs: (dbs / "shop.vectors.npz").write_bytes(b"PK half a file"),
    lambda dbs: (dbs / "shop.db").write_bytes(b"not a database, but long enough to be read as one" * 100),
])
def test_sync_repairs_an_index_that_cannot_be_loaded(pipeline, tmp_path, capsys, damage):
    project(tmp_path / "all/shop", "x")
    graph.sync(str(tmp_path / "all"))
    damage(pipeline / "dbs")
    assert graph.sync(str(tmp_path / "all")) == []
    assert "1 indexed" in capsys.readouterr().out.splitlines()[-1]
    assert graph.indexed_commit("shop", FakeEmbedder.name)


def test_two_runs_for_one_project_wait_for_each_other(register_only, tmp_path, monkeypatch):
    root, running, most = str(project(tmp_path / "shop", "x")), [], []

    def build(name, sha):
        running.append(name)
        most.append(len(running))
        time.sleep(0.05)
        running.pop()

    monkeypatch.setattr(graph, "build", build)
    threads = [threading.Thread(target=graph.add, args=(root,)) for _ in range(4)]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert most == [1] * 4 and conf.load()["preload"] == ["shop"]


def test_sync_indexes_what_changed_and_nothing_else(pipeline, tmp_path, capsys):
    first, _ = project(tmp_path / "all/first", "first"), project(tmp_path / "all/second", "second")
    (tmp_path / "all/empty").mkdir()
    git(tmp_path / "all/empty", "init", "-q")
    problems = graph.sync(str(tmp_path / "all"))
    assert len(problems) == 1 and "empty" in problems[0]
    assert "2 indexed" in capsys.readouterr().out and set(conf.load()["preload"]) == {"first", "second"}
    write(first, {"a.ts": CODE.format("changed")})
    git(first, "commit", "-qam", "later")
    graph.sync(str(tmp_path / "all"))
    assert "1 indexed" in capsys.readouterr().out


def test_sync_follows_the_main_branch_not_the_one_checked_out(pipeline, tmp_path):
    from finder import Finder

    team = project(tmp_path / "team", "shared")
    subprocess.run(["git", "clone", "-q", str(team), str(tmp_path / "work/shop")], check=True)
    mine = tmp_path / "work/shop"
    git(mine, "checkout", "-qb", "feature")
    write(mine, {"a.ts": CODE.format("unfinished")})
    git(mine, "commit", "-qam", "mine")
    assert graph.sync(str(tmp_path / "work")) == []
    name, = conf.load()["roots"]
    finder = Finder(FakeEmbedder())
    assert [hit["symbol"] for hit in finder.find(name, "x", names=["shared", "unfinished"])] == ["a.ts#shared"]
    assert finder.status(name)["commits_behind"] == 0


def page(owner, repos, more=False):
    """One page of GitHub's answer. repos: {name: commit, or None for an empty repo}."""
    nodes = [{"nameWithOwner": f"{owner}/{name}", "defaultBranchRef": oid and {"target": {"oid": oid}}} for name, oid in repos.items()]
    return json.dumps({"data": {"repositoryOwner": {"repositories": {"nodes": nodes, "pageInfo": {"hasNextPage": more, "endCursor": "x"}}}}})


@pytest.fixture
def github(tmp_path, monkeypatch):
    """A stand-in for `gh`: answers with the text in tmp_path/answer and clones from the folders under tmp_path."""
    fake, answer = tmp_path / "bin/gh", tmp_path / "answer"
    fake.parent.mkdir()
    fake.write_text(f"""#!/bin/sh
if [ "$1" = api ]; then cat "{answer}"; else shift 2; repo=$1; to=$2; shift 3; git clone "$@" "{tmp_path}/$repo" "$to"; fi
""")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    return answer


def head(root):
    return git(root, "rev-parse", "HEAD").strip()


def test_sync_from_github_mirrors_and_updates(pipeline, tmp_path, monkeypatch, capsys, github):
    team = project(tmp_path / "acme/shop", "first")

    def answer():
        github.write_text(page("acme", {"shop": head(team), "new": None}, more=True) + page("acme", {"gone": "0" * 40}))

    answer()
    problems = graph.sync(organisation="acme")
    assert len(problems) == 1 and "acme/gone" in problems[0]
    assert fleet.checkout("shop", str(tmp_path)) is None  # a mirror has no files to edit
    clone = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", conf.root("shop"), str(clone)], check=True)
    git(clone, "remote", "set-url", "origin", fleet.git(conf.root("shop"), "remote", "get-url", "origin"))
    assert fleet.checkout("shop", str(clone)) == os.path.realpath(clone)
    before = graph.indexed_commit("shop", FakeEmbedder.name)
    write(team, {"a.ts": CODE.format("second")})
    git(team, "commit", "-qam", "later")
    answer()
    graph.sync(organisation="acme")
    assert graph.indexed_commit("shop", FakeEmbedder.name) == git(team, "rev-parse", "HEAD").strip() != before
    mirror = conf.root("shop")
    assert "not in acme any more" not in capsys.readouterr().out
    monkeypatch.setattr(fleet, "github_heads", lambda organisation: {})
    graph.sync(organisation="Acme")
    assert "graph.py remove shop" in capsys.readouterr().out
    graph.remove("shop")
    assert not os.path.exists(mirror) and (team / "a.ts").exists()


def test_only_repos_with_new_commits_are_fetched(pipeline, tmp_path, monkeypatch, github):
    teams = {name: project(tmp_path / f"acme/{name}", name) for name in ("one", "two", "three")}
    github.write_text(page("acme", {name: head(root) for name, root in teams.items()}))
    assert graph.sync(organisation="acme") == []
    write(teams["two"], {"a.ts": CODE.format("later")})
    git(teams["two"], "commit", "-qam", "later")
    github.write_text(page("acme", {name: head(root) for name, root in teams.items()}))
    commands, run = [], fleet.run
    monkeypatch.setattr(fleet, "run", lambda command, timeout=None: commands.append(command) or run(command, timeout))
    assert graph.sync(organisation="acme") == []
    assert [command[2] for command in commands if "fetch" in command] == [conf.root("two")]
    assert not [command for command in commands if conf.root("one") in command]  # nothing is asked about the others
    assert fleet.newest(conf.root("two"), "HEAD") == head(teams["two"])


@pytest.mark.parametrize("answer, message", [
    ('{"data": {"repositoryOwner": null}}', "there is no acme"),
    ("<html>maintenance</html>", "cannot be read"),
    ('{"data": {}}', "cannot be read"),
])
def test_an_odd_answer_from_github_is_explained(github, answer, message):
    github.write_text(answer)
    with pytest.raises(fleet.SyncError, match=message):
        fleet.github_heads("acme")


def test_github_problems_are_explained(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(fleet.SyncError, match="not installed"):
        fleet.github_heads("acme")


def test_a_server_that_never_answers_does_not_stop_the_sync():
    with pytest.raises(fleet.SyncError, match="no answer in 0.1 seconds"):
        fleet.run(["sleep", "5"], timeout=0.1)


def test_following_the_own_clone_until_it_is_undone(register_only, tmp_path, github):
    team = project(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    graph.sync(organisation="acme")
    mirror, clone = conf.root("shop"), tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(team), str(clone)], check=True)
    git(clone, "checkout", "-qb", "idea")
    write(clone, {"a.ts": CODE.format("unmerged")})
    git(clone, "commit", "-qam", "idea")
    graph.follow(str(clone))
    assert (conf.root("shop"), conf.branch("shop"), conf.followed()) == (os.path.realpath(clone), "HEAD", {"shop"})
    graph.sync(organisation="acme")
    graph.sync(str(tmp_path))
    assert (conf.root("shop"), conf.branch("shop")) == (os.path.realpath(clone), "HEAD")
    graph.unfollow("shop")
    assert conf.branch("shop") == "origin/HEAD" and not conf.followed()
    graph.sync(organisation="acme")
    assert conf.root("shop") == mirror
    graph.follow(str(clone))
    graph.remove("shop")
    assert not conf.followed() and clone.exists()
    with pytest.raises(fleet.SyncError):
        graph.follow(str(tmp_path / "bin"))


def test_an_updated_tool_indexes_everything_again(pipeline, tmp_path, monkeypatch, capsys):
    """Also when the tool is updated while it runs: `watch` is one process for weeks."""
    import version

    project(tmp_path / "all/shop", "x")
    graph.sync(str(tmp_path / "all"))
    here = tmp_path / "code"
    shutil.copytree(conf.HERE, here, ignore=shutil.ignore_patterns("models", "__pycache__", "*.pkl", "*.db", "*.npz"))
    monkeypatch.setattr(conf, "HERE", str(here))
    graph.sync(str(tmp_path / "all"))
    assert "0 indexed, 1 already" in capsys.readouterr().out
    (here / "extract.py").write_text((here / "extract.py").read_text() + "# new\n")
    graph.sync(str(tmp_path / "all"))
    assert "1 indexed" in capsys.readouterr().out
    monkeypatch.undo()
    version.look_again()


def test_a_followed_clone_counts_wherever_it_is(register_only, tmp_path, monkeypatch):
    clone, built = project(tmp_path / "elsewhere/shop", "x"), []
    project(tmp_path / "all/other", "y")
    graph.follow(str(clone))
    monkeypatch.setattr(graph, "build", lambda name, sha: built.append((name, sha)))
    monkeypatch.setattr(graph, "indexed_commit", lambda name, model: "old")
    before = graph.look(str(tmp_path / "all"))
    write(clone, {"a.ts": CODE.format("later")})
    git(clone, "commit", "-qam", "later")
    assert graph.look(str(tmp_path / "all")) != before
    assert graph.sync(str(tmp_path / "all"), owner="nobody") == [] and built == [("shop", head(clone))]


def test_a_mirror_recovers_from_a_git_that_was_killed(pipeline, tmp_path, github):
    team = project(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    assert graph.sync(organisation="acme") == []
    mirror, branch = conf.root("shop"), git(team, "symbolic-ref", "HEAD").strip()
    for lock in ("shallow.lock", "packed-refs.lock", "HEAD.lock", f"{branch}.lock"):
        write(tmp_path, {os.path.relpath(os.path.join(mirror, lock), tmp_path): ""})
    write(team, {"a.ts": CODE.format("later")})
    git(team, "commit", "-qam", "later")
    github.write_text(page("acme", {"shop": head(team)}))
    assert graph.sync(organisation="acme") == [] and graph.indexed_commit("shop", FakeEmbedder.name) == head(team)


def test_a_mirror_that_was_deleted_or_damaged_is_cloned_again(pipeline, tmp_path, github):
    team = project(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    assert graph.sync(organisation="acme") == []
    mirror = conf.root("shop")
    for damage in (lambda: shutil.rmtree(mirror), lambda: os.remove(os.path.join(mirror, "HEAD")), lambda: shutil.rmtree(os.path.join(mirror, "refs"))):
        damage()
        write(team, {"a.ts": CODE.format("later")})
        git(team, "commit", "--allow-empty", "-qam", "later")
        github.write_text(page("acme", {"shop": head(team)}))
        assert graph.sync(organisation="acme") == [] and fleet.newest(mirror, "HEAD") == head(team)
    shutil.rmtree(mirror)
    assert graph.sync(organisation="acme") == [] and fleet.newest(mirror, "HEAD") == head(team)  # without a new commit


def test_a_folder_that_somebody_else_put_there_is_not_deleted(register_only, tmp_path, github):
    team = project(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    notes = register_only / "repos/acme/shop.git"
    write(notes, {"notes.txt": "mine"})
    problem, = graph.sync(organisation="acme")
    assert "Move it away" in problem and (notes / "notes.txt").read_text() == "mine"


def test_a_mirror_with_many_packs_is_tidied(register_only, tmp_path, monkeypatch, github):
    team = project(tmp_path / "acme/shop", "first")
    github.write_text(page("acme", {"shop": head(team)}))
    graph.sync(organisation="acme")
    monkeypatch.setattr(fleet, "MANY_PACKS", 3)
    counts = []
    for i in range(6):
        write(team, {"a.ts": CODE.format(f"later{i}")})
        git(team, "commit", "-qam", "later")
        fleet.mirror("acme/shop", head(team))
        counts.append(len([file for file in os.listdir(os.path.join(conf.root("shop"), "objects/pack")) if file.endswith(".pack")]))
    assert counts == [1, 2, 3, 1, 2, 3] and fleet.newest(conf.root("shop"), "HEAD") == head(team)


def test_private_and_share(register_only, tmp_path):
    graph.add(str(project(tmp_path / "secret", "x")))
    graph.set_private("secret", True)
    assert conf.private() == {"secret"}
    graph.set_private("secret", False)
    assert conf.private() == frozenset()
    with pytest.raises(conf.UnknownRepo):
        graph.set_private("nope", True)


def test_the_project_is_known_by_place_or_by_origin(register_only, tmp_path):
    address = "git@github.com:acme/shop.git"
    graph.add(str(project(tmp_path / "one", "x", address)), "shop")
    (tmp_path / "one/deep").mkdir()
    assert fleet.project_at(str(tmp_path / "one/deep")) == "shop"
    assert fleet.project_at(str(project(tmp_path / "two", "y", address))) == "shop"
    assert fleet.project_at(str(project(tmp_path / "three", "z"))) is None
    assert fleet.project_at(str(conftest.CODE.parents[0].parent.parent.parent)) is None


def test_a_shared_project_does_not_turn_private_again_when_it_moves(register_only, tmp_path):
    root = project(tmp_path / "one", "x", SECRET)
    graph.add(str(root))
    graph.set_private("one", True)
    for version in ("v2", "v3"):
        git(root, "remote", "set-url", "origin", f"git@github.com:acme/{version}.git")
        graph.add(str(root))
        assert ("one" in shown()) == (version == "v3")
        graph.set_private("one", False)
        assert shown() == {"one"}
