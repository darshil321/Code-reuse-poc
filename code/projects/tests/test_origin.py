"""Which repository a folder is a clone of."""

import os
import stat

from projects import origin
from testing.sample_repos.small_repos import small_repo


def test_origin_reads_every_form_of_address(tmp_path):
    forms = (
        "git@github.com:Acme/Shop.git",
        "https://github.com/acme/shop",
        "ssh://git@github.com:22/acme/shop.git/",
        "https://user:secret@github.com/acme/shop.git",
    )
    for i, address in enumerate(forms):
        assert origin.origin(str(small_repo(tmp_path / str(i), "x", address))) == "github.com/acme/shop"
    assert (
        origin.origin(str(small_repo(tmp_path / "other", "x", "git@gitlab.com:acme/shop.git")))
        == "gitlab.com/acme/shop"
    )
    alone = small_repo(tmp_path / "none", "x")
    assert origin.origin(str(alone)) == f"local:{alone.resolve()}"
    for i, address in enumerate((str(alone), f"file://{alone}", "../none")):
        assert origin.origin(str(small_repo(tmp_path / f"copy{i}", "x", address))) == f"local:{alone.resolve()}"
    assert origin.origin(str(small_repo(tmp_path / "gone", "x", "/no/such/folder"))) == "local:/no/such/folder"


def test_names_from_the_ssh_settings_lead_to_the_same_repository(tmp_path, monkeypatch):
    ssh = tmp_path / "bin/ssh"
    ssh.parent.mkdir()
    ssh.write_text('#!/bin/sh\ncase "$2" in work) echo "hostname github.com";; *) echo "hostname $2";; esac\n')
    ssh.chmod(ssh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{ssh.parent}:{os.environ['PATH']}")
    origin.real_host.cache_clear()
    for i, address in enumerate(
        ("git@work:acme/shop.git", "ssh://git@ssh.github.com:443/acme/shop.git", "work:acme/shop")
    ):
        assert origin.origin(str(small_repo(tmp_path / str(i), "x", address))) == "github.com/acme/shop"
    origin.real_host.cache_clear()
