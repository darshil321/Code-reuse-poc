"""Shortcuts that nobody wrote down."""

import pytest

from testing.stand_ins.modules import config, modules


def test_a_star_alone_leaves_the_usual_shortcuts_alone():
    found = modules(
        {"package.json": "{}", "tsconfig.json": config(paths={"*": ["./types/*"]}), "src/price.ts": "", "src/a.ts": ""}
    )
    assert found.resolve("src/a.ts", "@/price") == "src/price.ts"


@pytest.mark.parametrize(
    "module, place",
    [("@/price", "web/src/price.ts"), ("~/price", "web/app/price.ts"), ("$lib/price", "web/src/lib/price.ts")],
)
def test_the_usual_shortcuts_work_without_a_config(module, place):
    """Nuxt, SvelteKit and Vite projects keep them in files that are generated or are programs."""
    found = modules({"web/package.json": "{}", place: "", "web/src/pages/a.ts": ""})
    assert found.resolve("web/src/pages/a.ts", module) == place
