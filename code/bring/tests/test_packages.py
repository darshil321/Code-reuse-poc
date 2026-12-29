"""Packages that the code needs and this project does not have."""

from bring.packages import missing_packages


def test_missing_packages(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"zod": "1"}}')
    app = tmp_path / "app"
    app.mkdir()
    (app / "package.json").write_text('{"devDependencies": {"@scope/kit": "1"}}')
    modules = [
        "zod",
        "zod/v4",
        "@scope/kit/deep",
        "node:fs",
        "fs",
        "react",
        "@other/x/y",
        "./near",
        "~/lib/cn",
        "@/lib/cn",
    ]
    assert missing_packages(app / "src/new.ts", tmp_path, modules) == ["@other/x", "react"]
    assert missing_packages(tmp_path / "a.py", tmp_path, ["requests"]) == []


def test_a_damaged_manifest_does_not_stop_anything(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"zod": "1",},}')
    assert missing_packages(tmp_path / "a.ts", tmp_path, ["zod", "react"]) == ["react"]
