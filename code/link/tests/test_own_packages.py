"""The repo's own packages and their private names."""

import json

from testing.stand_ins.modules import modules


def test_own_packages():
    exports = {
        ".": "./src/index.ts",
        "./shopify": {"types": "./dist/shops/shopify.d.ts", "import": "./dist/shops/shopify.js"},
        "./ui/*": "./src/ui/*.tsx",
    }
    found = modules(
        {
            "packages/types/package.json": json.dumps({"name": "@acme/types", "exports": exports}),
            "packages/types/src/index.ts": "",
            "packages/types/src/shops/shopify.ts": "",
            "packages/types/src/ui/card.tsx": "",
            "packages/old/package.json": '{"name": "old", "main": "lib/main.js"}',
            "packages/old/lib/main.js": "",
        },
        {"@acme/types": "packages/types", "old": "packages/old"},
    )
    assert found.resolve("a.ts", "@acme/types") == "packages/types/src/index.ts"
    assert (
        found.resolve("a.ts", "@acme/types/shopify") == "packages/types/src/shops/shopify.ts"
    )  # built from src, never committed
    assert found.resolve("a.ts", "@acme/types/ui/card") == "packages/types/src/ui/card.tsx"
    assert found.resolve("a.ts", "old") == "packages/old/lib/main.js"
    assert found.is_own("@acme/types/none") and not found.is_own("react")


def test_private_names_of_a_package():
    found = modules(
        {
            "web/package.json": '{"imports": {"#db": {"default": "./src/db.ts"}, "#lib/*": "./src/lib/*.ts"}}',
            "web/src/db.ts": "",
            "web/src/lib/price.ts": "",
        }
    )
    assert found.resolve("web/src/a.ts", "#db") == "web/src/db.ts"
    assert found.resolve("web/src/a.ts", "#lib/price") == "web/src/lib/price.ts"


def test_an_export_nested_without_end_is_ignored():
    deep = '{"import": ' * 3000 + '"./src/index.ts"' + "}" * 3000
    found = modules(
        {"ui/package.json": '{"name": "ui", "exports": ' + deep + "}", "ui/src/index.ts": "", "a.ts": ""}, {"ui": "ui"}
    )
    assert found.resolve("a.ts", "ui") == "ui/src/index.ts"  # by habit, not by the exports
