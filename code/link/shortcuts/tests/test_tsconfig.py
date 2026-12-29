"""Configs that extend others, and configs that are broken."""

import json
import time

import pytest

from testing.stand_ins.modules import config, modules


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
    found = modules(
        {"tsconfig.json": '{"extends": "./b.json"}', "b.json": '{"extends": "./tsconfig.json"}', "a.ts": ""}
    )
    assert found.resolve("a.ts", "@/x") is None


def test_many_configs_that_extend_each_other_take_no_time():
    names = [f"c{i}.json" for i in range(40)]
    found = modules(
        {
            "a.ts": "",
            **{name: json.dumps({"extends": [f"./{other}" for other in names]}) for name in names},
            "tsconfig.json": '{"extends": ["./c1.json", "./c2.json"]}',
        }
    )
    started = time.monotonic()
    assert found.resolve("a.ts", "@/x") is None and time.monotonic() - started < 1


def test_a_shared_config_can_mean_the_folder_of_the_one_that_uses_it():
    found = modules(
        {
            "base.json": config(baseUrl="${configDir}/src"),
            "app/tsconfig.json": '{"extends": "../base.json"}',
            "app/src/lib/price.ts": "",
        }
    )
    assert found.resolve("app/src/page.ts", "lib/price") == "app/src/lib/price.ts"


@pytest.mark.parametrize(
    "broken",
    [
        "[]",
        '{"compilerOptions": 3}',
        '{"compilerOptions": {"paths": ["x"], "baseUrl": 4}}',
        '{"extends": 5}',
        '{"compilerOptions": {"paths": {"@/*": "src", "a": [1]}}}',
    ],
)
def test_a_config_with_the_wrong_shape_is_ignored(broken):
    found = modules({"tsconfig.json": broken, "package.json": broken, "src/a.ts": ""})
    assert found.resolve("src/b.ts", "a") is None
