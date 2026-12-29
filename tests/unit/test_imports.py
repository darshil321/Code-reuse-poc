"""From the text of an import to the file it means."""
import json
import time

import pytest
from imports import Modules, from_outside, main_package, read_json


def modules(files, packages=None):
    code = {path for path in files if not path.endswith(".json")}
    return Modules(code, set(files), lambda path: files.get(path, ""), packages or {})


def config(**options):
    return json.dumps({"compilerOptions": options})


def test_json_with_comments_and_trailing_commas():
    text = '\ufeff{\n // note\n "a": "http://x/*y*/", /* block\n */ "b": ["p/*", ], }'
    assert read_json(text) == {"a": "http://x/*y*/", "b": ["p/*"]}
    assert read_json("not json") == {} and read_json("[1]") == {}


def test_a_relative_import():
    found = modules({"src/a.ts": "", "src/b.tsx": "", "src/c/index.ts": "", "d.ts": ""})
    assert found.resolve("src/a.ts", "./b") == "src/b.tsx"
    assert found.resolve("src/a.ts", "./b.js") == "src/b.tsx"  # written with the ending it has after the build
    assert found.resolve("src/a.ts", "./c") == "src/c/index.ts"
    assert found.resolve("src/a.ts", "../d") == "d.ts"
    assert found.resolve("src/a.ts", "./none") is None


@pytest.mark.parametrize("options, module", [
    ({"baseUrl": ".", "paths": {"@/*": ["./src/*"]}}, "@/lib/price"),
    ({"paths": {"@/*": ["./src/*"]}}, "@/lib/price"),
    ({"baseUrl": "src", "paths": {"@lib/*": ["lib/*"]}}, "@lib/price"),
    ({"baseUrl": "src"}, "lib/price"),
    ({"paths": {"price": ["./src/lib/price.ts"]}}, "price"),
    ({"paths": {"@/*": ["./generated/*", "./src/*"]}}, "@/lib/price"),
    ({"paths": {"*": ["./src/*"]}}, "lib/price"),
    ({"paths": {"@/*.js": ["./src/*.ts"]}}, "@/lib/price.js"),
])
def test_a_shortcut_from_tsconfig(options, module):
    found = modules({"tsconfig.json": config(**options), "src/lib/price.ts": "", "src/app/page.tsx": ""})
    assert found.resolve("src/app/page.tsx", module) == "src/lib/price.ts"
    assert found.resolve("src/app/page.tsx", "react") is None


def test_the_longest_shortcut_wins():
    paths = {"@/*": ["./src/*"], "@/ui/*": ["./design/*"]}
    found = modules({"tsconfig.json": config(paths=paths), "src/ui/button.ts": "", "design/button.ts": "", "a.ts": ""})
    assert found.resolve("a.ts", "@/ui/button") == "design/button.ts"


def test_each_app_of_a_monorepo_has_its_own_shortcuts():
    found = modules({
        "tsconfig.base.json": config(paths={"@/*": ["./shared/*"]}),
        "shared/price.ts": "", "shared/tax.ts": "",
        "apps/web/tsconfig.json": config(paths={"@/*": ["./src/*"]}), "apps/web/src/price.ts": "",
        "apps/bff/tsconfig.json": config(paths={"@/*": ["./src/*"]}), "apps/bff/src/price.ts": "",
        "apps/cms/tsconfig.json": '{"extends": "../../tsconfig.base"}', "apps/cms/src/price.ts": "",
    })
    assert found.resolve("apps/web/src/page.ts", "@/price") == "apps/web/src/price.ts"
    assert found.resolve("apps/bff/src/page.ts", "@/price") == "apps/bff/src/price.ts"
    assert found.resolve("apps/cms/src/page.ts", "@/price") == "shared/price.ts"


def test_a_config_can_extend_several_and_a_shared_package():
    found = modules(
        {
            "packages/config/base.json": config(paths={"~/*": ["${configDir}/app/*"]}),
            "apps/web/tsconfig.json": '{"extends": ["./strict.json", "@acme/config/base.json", "@tsconfig/node20"]}',
            "apps/web/strict.json": config(strict=True),
            "apps/web/app/price.ts": "",
        },
        {"@acme/config": "packages/config"},
    )
    assert found.resolve("apps/web/app/page.ts", "~/price") == "apps/web/app/price.ts"


def test_configs_that_extend_each_other_do_not_hang():
    found = modules({"tsconfig.json": '{"extends": "./b.json"}', "b.json": '{"extends": "./tsconfig.json"}', "a.ts": ""})
    assert found.resolve("a.ts", "@/x") is None


def test_many_configs_that_extend_each_other_take_no_time():
    names = [f"c{i}.json" for i in range(40)]
    found = modules({"a.ts": "", **{name: json.dumps({"extends": [f"./{other}" for other in names]}) for name in names},
                     "tsconfig.json": '{"extends": ["./c1.json", "./c2.json"]}'})
    started = time.monotonic()
    assert found.resolve("a.ts", "@/x") is None and time.monotonic() - started < 1


@pytest.mark.parametrize("text", ['"' + '\\"' * 200_000, "/*" * 200_000, '{"a": "' + "\\\\" * 200_000, "[" * 400_000, '{"a":' * 100_000, "," * 400_000,
                                  "," + " " * 400_000, "{" + '"' * 400_000, "x" * 3_000_000])
def test_a_config_made_to_cost_time_does_not(text):
    started = time.monotonic()
    assert read_json(text) == {} and read_json("// c\n" + text) == {} and time.monotonic() - started < 2


def test_a_missing_file_is_not_taken_from_another_app():
    found = modules({
        "package.json": "{}", "src/env.ts": "", "src/theme.ts": "", "env.ts": "",
        "apps/web/tsconfig.json": config(paths={"@/*": ["./src/*"]}), "apps/web/src/page.ts": "",
        "apps/api/package.json": "{}", "apps/api/src/main.ts": "",
        "tsconfig.json": config(paths={"@/*": ["./src/*"]}),
    })
    assert found.resolve("apps/web/src/page.ts", "@/env") is None  # generated, or not committed
    assert found.resolve("apps/api/src/main.ts", "@/theme") == "src/theme.ts"  # says nothing about shortcuts itself
    without = modules({"package.json": "{}", "src/env.ts": "", "apps/api/package.json": "{}", "apps/api/src/main.ts": ""})
    assert without.resolve("apps/api/src/main.ts", "@/env") is None


def test_a_star_alone_leaves_the_usual_shortcuts_alone():
    found = modules({"package.json": "{}", "tsconfig.json": config(paths={"*": ["./types/*"]}), "src/price.ts": "", "src/a.ts": ""})
    assert found.resolve("src/a.ts", "@/price") == "src/price.ts"


@pytest.mark.parametrize("folders, wanted", [
    (["packages/ui"], "packages/ui"), (["examples/ui"], "examples/ui"), (["packages/ui", "examples/shop/ui"], "packages/ui"),
    (["", "packages/cli/template"], ""), (["packages/ui", "packages/ui/legacy"], "packages/ui"), (["packages/ui", "other/ui"], None),
    (["packages/ui", "packages/ui-2"], None), (["tests/a", "tests/b"], None),
])
def test_of_two_packages_with_one_name_the_real_one_counts(folders, wanted):
    assert main_package(folders) == main_package(folders[::-1]) == wanted


def test_a_stand_in_among_the_tests_is_not_the_package_from_npm():
    assert main_package(["test/fixtures/react"], comes_from_outside=True) is None
    assert main_package(["packages/ui", "test/fixtures/ui"], comes_from_outside=True) == "packages/ui"
    manifest = {"dependencies": {"react": "^19.0.0", "@acme/ui": "workspace:*", "own": "*"}, "devDependencies": {"@acme/lint": "file:../lint", "vite": "7"}, "peerDependencies": []}
    assert from_outside(manifest) == {"react", "vite"}


def test_a_very_long_import_costs_nothing():
    found = modules({"tsconfig.json": config(baseUrl=".", paths={"@/*": ["./src/*"]}), "src/a.ts": ""})
    started = time.monotonic()
    assert found.resolve("a.ts", "@/" + "x" * 500_000) is None and time.monotonic() - started < 0.5


def test_an_export_nested_without_end_is_ignored():
    deep = '{"import": ' * 3000 + '"./src/index.ts"' + "}" * 3000
    found = modules({"ui/package.json": '{"name": "ui", "exports": ' + deep + "}", "ui/src/index.ts": "", "a.ts": ""}, {"ui": "ui"})
    assert found.resolve("a.ts", "ui") == "ui/src/index.ts"  # by habit, not by the exports


def test_a_shared_config_can_mean_the_folder_of_the_one_that_uses_it():
    found = modules({"base.json": config(baseUrl="${configDir}/src"), "app/tsconfig.json": '{"extends": "../base.json"}', "app/src/lib/price.ts": ""})
    assert found.resolve("app/src/page.ts", "lib/price") == "app/src/lib/price.ts"


def test_shortcuts_can_be_in_a_second_config():
    """Vite writes a tsconfig.json that only refers to tsconfig.app.json."""
    found = modules({
        "tsconfig.json": '{"files": [], "references": [{"path": "./tsconfig.app.json"}]}',
        "tsconfig.app.json": config(paths={"#ui/*": ["./src/ui/*"]}), "src/ui/button.ts": "",
    })
    assert found.resolve("src/main.ts", "#ui/button") == "src/ui/button.ts"


@pytest.mark.parametrize("module, place", [
    ("@/price", "web/src/price.ts"), ("~/price", "web/app/price.ts"), ("$lib/price", "web/src/lib/price.ts"),
])
def test_the_usual_shortcuts_work_without_a_config(module, place):
    """Nuxt, SvelteKit and Vite projects keep them in files that are generated or are programs."""
    found = modules({"web/package.json": "{}", place: "", "web/src/pages/a.ts": ""})
    assert found.resolve("web/src/pages/a.ts", module) == place


def test_own_packages():
    exports = {".": "./src/index.ts", "./shopify": {"types": "./dist/shops/shopify.d.ts", "import": "./dist/shops/shopify.js"}, "./ui/*": "./src/ui/*.tsx"}
    found = modules(
        {
            "packages/types/package.json": json.dumps({"name": "@acme/types", "exports": exports}),
            "packages/types/src/index.ts": "", "packages/types/src/shops/shopify.ts": "", "packages/types/src/ui/card.tsx": "",
            "packages/old/package.json": '{"name": "old", "main": "lib/main.js"}', "packages/old/lib/main.js": "",
        },
        {"@acme/types": "packages/types", "old": "packages/old"},
    )
    assert found.resolve("a.ts", "@acme/types") == "packages/types/src/index.ts"
    assert found.resolve("a.ts", "@acme/types/shopify") == "packages/types/src/shops/shopify.ts"  # built from src, never committed
    assert found.resolve("a.ts", "@acme/types/ui/card") == "packages/types/src/ui/card.tsx"
    assert found.resolve("a.ts", "old") == "packages/old/lib/main.js"
    assert found.is_own("@acme/types/none") and not found.is_own("react")


def test_private_names_of_a_package():
    found = modules({"web/package.json": '{"imports": {"#db": {"default": "./src/db.ts"}, "#lib/*": "./src/lib/*.ts"}}',
                     "web/src/db.ts": "", "web/src/lib/price.ts": ""})
    assert found.resolve("web/src/a.ts", "#db") == "web/src/db.ts"
    assert found.resolve("web/src/a.ts", "#lib/price") == "web/src/lib/price.ts"


@pytest.mark.parametrize("broken", ["[]", '{"compilerOptions": 3}', '{"compilerOptions": {"paths": ["x"], "baseUrl": 4}}',
                                    '{"extends": 5}', '{"compilerOptions": {"paths": {"@/*": "src", "a": [1]}}}'])
def test_a_config_with_the_wrong_shape_is_ignored(broken):
    found = modules({"tsconfig.json": broken, "package.json": broken, "src/a.ts": ""})
    assert found.resolve("src/b.ts", "a") is None
