"""From the text of an import to the file it means."""

import time

from link.modules import Modules
from testing.stand_ins.modules import config, modules


def test_a_relative_import():
    found = modules({"src/a.ts": "", "src/b.tsx": "", "src/c/index.ts": "", "d.ts": ""})
    assert found.resolve("src/a.ts", "./b") == "src/b.tsx"
    assert found.resolve("src/a.ts", "./b.js") == "src/b.tsx"  # written with the ending it has after the build
    assert found.resolve("src/a.ts", "./c") == "src/c/index.ts"
    assert found.resolve("src/a.ts", "../d") == "d.ts"
    assert found.resolve("src/a.ts", "./none") is None


def test_a_missing_file_is_not_taken_from_another_app():
    found = modules(
        {
            "package.json": "{}",
            "src/env.ts": "",
            "src/theme.ts": "",
            "env.ts": "",
            "apps/web/tsconfig.json": config(paths={"@/*": ["./src/*"]}),
            "apps/web/src/page.ts": "",
            "apps/api/package.json": "{}",
            "apps/api/src/main.ts": "",
            "tsconfig.json": config(paths={"@/*": ["./src/*"]}),
        }
    )
    assert found.resolve("apps/web/src/page.ts", "@/env") is None  # generated, or not committed
    assert found.resolve("apps/api/src/main.ts", "@/theme") == "src/theme.ts"  # says nothing about shortcuts itself
    without = modules(
        {"package.json": "{}", "src/env.ts": "", "apps/api/package.json": "{}", "apps/api/src/main.ts": ""}
    )
    assert without.resolve("apps/api/src/main.ts", "@/env") is None


def test_a_very_long_import_costs_nothing():
    found = modules({"tsconfig.json": config(baseUrl=".", paths={"@/*": ["./src/*"]}), "src/a.ts": ""})
    started = time.monotonic()
    assert found.resolve("a.ts", "@/" + "x" * 500_000) is None and time.monotonic() - started < 0.5


def test_an_absolute_folder_ends():
    assert Modules({"a.ts"}, {"a.ts"}, lambda path: "", {}).resolve("/x/y/z.ts", "~/none") is None
