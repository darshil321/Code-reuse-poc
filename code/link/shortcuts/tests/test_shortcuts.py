"""Shortcuts from a tsconfig.json."""

import pytest

from testing.stand_ins.modules import config, modules


@pytest.mark.parametrize(
    "options, module",
    [
        ({"baseUrl": ".", "paths": {"@/*": ["./src/*"]}}, "@/lib/price"),
        ({"paths": {"@/*": ["./src/*"]}}, "@/lib/price"),
        ({"baseUrl": "src", "paths": {"@lib/*": ["lib/*"]}}, "@lib/price"),
        ({"baseUrl": "src"}, "lib/price"),
        ({"paths": {"price": ["./src/lib/price.ts"]}}, "price"),
        ({"paths": {"@/*": ["./generated/*", "./src/*"]}}, "@/lib/price"),
        ({"paths": {"*": ["./src/*"]}}, "lib/price"),
        ({"paths": {"@/*.js": ["./src/*.ts"]}}, "@/lib/price.js"),
    ],
)
def test_a_shortcut_from_tsconfig(options, module):
    found = modules({"tsconfig.json": config(**options), "src/lib/price.ts": "", "src/app/page.tsx": ""})
    assert found.resolve("src/app/page.tsx", module) == "src/lib/price.ts"
    assert found.resolve("src/app/page.tsx", "react") is None


def test_the_longest_shortcut_wins():
    paths = {"@/*": ["./src/*"], "@/ui/*": ["./design/*"]}
    found = modules({"tsconfig.json": config(paths=paths), "src/ui/button.ts": "", "design/button.ts": "", "a.ts": ""})
    assert found.resolve("a.ts", "@/ui/button") == "design/button.ts"


def test_each_app_of_a_monorepo_has_its_own_shortcuts():
    found = modules(
        {
            "tsconfig.base.json": config(paths={"@/*": ["./shared/*"]}),
            "shared/price.ts": "",
            "shared/tax.ts": "",
            "apps/web/tsconfig.json": config(paths={"@/*": ["./src/*"]}),
            "apps/web/src/price.ts": "",
            "apps/bff/tsconfig.json": config(paths={"@/*": ["./src/*"]}),
            "apps/bff/src/price.ts": "",
            "apps/cms/tsconfig.json": '{"extends": "../../tsconfig.base"}',
            "apps/cms/src/price.ts": "",
        }
    )
    assert found.resolve("apps/web/src/page.ts", "@/price") == "apps/web/src/price.ts"
    assert found.resolve("apps/bff/src/page.ts", "@/price") == "apps/bff/src/price.ts"
    assert found.resolve("apps/cms/src/page.ts", "@/price") == "shared/price.ts"


def test_shortcuts_can_be_in_a_second_config():
    """Vite writes a tsconfig.json that only refers to tsconfig.app.json."""
    found = modules(
        {
            "tsconfig.json": '{"files": [], "references": [{"path": "./tsconfig.app.json"}]}',
            "tsconfig.app.json": config(paths={"#ui/*": ["./src/ui/*"]}),
            "src/ui/button.ts": "",
        }
    )
    assert found.resolve("src/main.ts", "#ui/button") == "src/ui/button.ts"
