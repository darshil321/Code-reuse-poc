"""An index is made again when the code that made it changed."""

import shutil
from types import SimpleNamespace

from settings import conf, version
from testing.place import CODE


def test_the_version_follows_the_code_and_the_parsers(tmp_path, monkeypatch):
    for folder in version.READS + version.STORES:
        shutil.copytree(CODE / folder, tmp_path / folder)
    monkeypatch.setattr(conf, "HERE", str(tmp_path))
    version.look_again()
    seen = [(version.reader(), version.maker())]

    def changed(what):
        what()
        assert (version.reader(), version.maker()) == seen[-1]
        version.look_again()
        seen.append((version.reader(), version.maker()))
        return seen[-1][0] != seen[-2][0], seen[-1][1] != seen[-2][1]

    assert changed(lambda: (tmp_path / "link/modules.py").write_text("# other")) == (False, True)
    assert changed(lambda: (tmp_path / "parse/scripts/read.py").write_text("# other")) == (True, True)
    assert changed(lambda: (tmp_path / "parse/tests/test_new.py").write_text("# other")) == (False, False)
    newer = [SimpleNamespace(name="tree-sitter-go", version="99")]
    assert changed(lambda: monkeypatch.setattr(version.metadata, "distributions", lambda: newer)) == (True, True)
    version.look_again()
