"""A feature that is spread over several files comes over as a whole and fits together again."""
import re

import extract
import feature
import pytest


class Files(feature.Files):
    """The files of a project out of a dict."""

    def __init__(self, texts):
        super().__init__(texts, lambda path: texts.get(path, ""))


CART = """import { useMemo } from 'react'
import { money, type Money } from '~/lib'
import Badge from './Badge'
import * as rules from './rules'
import { cn } from '~/lib/cn'

export function Cart({ total }: { total: Money }) {
  return useMemo(() => cn(money(total), rules.free(total), Badge()), [total])
}

export const unrelated = () => 1
"""
OLD = {
    "package.json": '{"name": "old"}',
    "tsconfig.json": '{"compilerOptions": {"paths": {"~/*": ["./app/*"]}}}',
    "app/cart/Cart.tsx": CART,
    "app/cart/Badge.tsx": "import { LIMIT } from './rules'\nconst Badge = () => LIMIT\nexport default Badge\n",
    "app/cart/rules.ts": "export const LIMIT = 5\nexport const free = (total: number) => total > LIMIT\n",
    "app/lib/index.ts": "export { money } from './money'\nexport * from './types'\n",
    "app/lib/money.ts": "import type { Money } from './types'\nexport function money(value: Money) { return `Rs ${value}` }\nexport function other() { return 2 }\n",
    "app/lib/types.ts": "export type Money = number\nexport type Unused = string\n",
    "app/lib/cn.ts": "/** Joins. */\nexport function cn(...names: string[]) {\n  return names.join(' ')\n}\n",
}
CN = "export function cn(...names: string[]) { return names.join(' ') } // the same\n"


def bring(old, here=None, path="app/cart/Cart.tsx", names=("Cart",), to="src/cart/Cart.tsx", **options):
    here = Files(here or {"package.json": "{}"})
    exported = {}
    for file in sorted(here.paths):
        for symbol in (extract.extract(file, here.text(file).encode()) or {}).get("syms", ()):
            exported.setdefault(symbol["name"], []).append(file)
    return feature.Feature(Files(old), here, lambda name: exported.get(name, [])).bring(path, names, to, **options)


def written(result):
    return {part.to: part.code for part in result.parts}


def loose_ends(result, here=()):
    """Imports of own files that lead nowhere."""
    files = {**dict(here), **written(result)}
    known = Files(files)
    return [(path, module) for path in written(result) for module in re.findall(r"(?:from|import|\()\s*['\"]([.~@][^'\"]*)['\"]", files[path])
            if not known.resolve(path, module)]


def test_all_files_come_and_find_each_other():
    result = bring(OLD)
    files = written(result)
    assert set(files) == {f"src/cart/{name}" for name in ("Cart.tsx", "Badge.tsx", "rules.ts", "money.ts", "types.ts", "cn.ts")}
    cart = files["src/cart/Cart.tsx"]
    for line in ("import { useMemo } from 'react'", "import { money } from './money'", "import { type Money } from './types'",
                 "import Badge from './Badge'", "import * as rules from './rules'", "import { cn } from './cn'"):
        assert line in cart, line
    assert "unrelated" not in cart and "other" not in files["src/cart/money.ts"] and "Unused" not in files["src/cart/types.ts"]
    assert loose_ends(result) == [] and not result.left


def test_the_same_function_here_is_used_instead():
    here = {"package.json": "{}", "src/lib/cn.ts": CN}
    result = bring(OLD, here)
    assert "import { cn } from '../lib/cn'" in written(result)["src/cart/Cart.tsx"]
    assert "src/cart/cn.ts" not in written(result) and result.used_here == {"cn": "src/lib/cn.ts"} and loose_ends(result, here.items()) == []


def test_a_different_function_of_the_same_name_is_not_taken_for_it():
    result = bring(OLD, {"package.json": "{}", "src/lib/cn.ts": CN.replace("' '", "'-'")})
    assert "src/cart/cn.ts" in written(result) and result.differs == {"cn": "src/lib/cn.ts"} and not result.used_here


def test_the_way_this_project_imports_it_is_kept():
    here = {"package.json": "{}", "tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}', "src/lib/cn.ts": CN,
            "src/a.ts": "import { cn } from '@/lib/cn'\nexport const a = () => cn('a')\n"}
    assert "import { cn } from '@/lib/cn'" in written(bring(OLD, here))["src/cart/Cart.tsx"]


def test_what_the_agent_replaces_itself_is_left_alone():
    result = bring(OLD, leave=["import { cn } from '~/lib/cn'"])
    assert "import { cn } from '~/lib/cn'" in written(result)["src/cart/Cart.tsx"] and "src/cart/cn.ts" not in written(result)


def test_no_file_is_written_over_another():
    old = {
        "a/x.ts": "import { b } from './index'\nimport { c } from './deep/index'\nimport { d } from './types'\nimport { e } from './deep/types'\nexport const x = () => [b, c, d, e]\n",
        "a/index.ts": "export const b = 1\n", "a/deep/index.ts": "export const c = 2\n", "a/types.ts": "export const d = 3\n", "a/deep/types.ts": "export const e = 4\n",
    }
    result = bring(old, {"src/Types.ts": "export const mine = 1\n"}, "a/x.ts", ("x",), "src/x.ts")
    names = list(written(result))
    assert len(names) == 5 and len({name.lower() for name in [*names, "src/Types.ts"]}) == 6 and loose_ends(result) == []


def test_too_much_is_not_brought():
    long = {f"a/{i}.ts": f"import {{ f{i + 1} }} from './{i + 1}'\nexport const f{i} = () => f{i + 1}()\n" for i in range(40)}
    result = bring({**long, "a/40.ts": "export const f40 = () => 1\n"}, None, "a/0.ts", ("f0",), "src/0.ts")
    assert len(result.parts) == feature.MOST_FILES and [name for name, _ in result.left] == [f"f{feature.MOST_FILES}"]


def test_tests_come_along_with_their_stand_ins():
    old = {**OLD, "tests/Cart.test.ts": "import { vi } from 'vitest'\nimport { Cart, unrelated } from '~/cart/Cart'\nvi.mock('~/lib/cn', () => ({ cn: () => '' }))\ntest('it', () => { Cart; unrelated })\n"}
    result = bring(old, tests=("tests/Cart.test.ts", "src/cart/tests/Cart.test.ts"))
    test = written(result)["src/cart/tests/Cart.test.ts"]
    assert "from '../Cart'" in test and "vi.mock('../cn'" in test and "unrelated" in written(result)["src/cart/Cart.tsx"]
    assert loose_ends(result) == []


def test_endings_follow_the_project():
    here = {"src/a.ts": "import { b } from './b.js'\nexport const a = b\n", "src/b.ts": "export const b = 1\n"}
    assert "from './Badge.js'" in written(bring(OLD, here))["src/cart/Cart.tsx"]


@pytest.mark.parametrize("files, wanted", [
    ({"x.ts": "import { default as go } from './y'\nexport const x = () => go()\n", "y.ts": "export default function run() {}\nexport const z = 1\n"}, "import { default as go } from './y'"),
    ({"x.ts": "import type Go from './y'\nexport const x = (go: Go) => go\n", "y.ts": "type Go = 1\nexport default Go\n"}, "import type Go from './y'"),
    ({"x.ts": "import { Card } from './all'\nexport const x = () => Card\n", "all/index.ts": "export { default as Card } from './Card'\n", "all/Card.ts": "const Card = 1\nexport default Card\n"}, "import Card from './Card'"),
    ({"x.ts": "import { b as c } from './y'\nexport const x = () => c\n", "y.ts": "const a = 1\nexport { a as b }\n"}, "import { b as c } from './y'"),
    ({"x.ts": "import { a } from './y'\nexport const x = () => a\n", "y.ts": "import { a } from './z'\nexport { a }\n", "z.ts": "export const a = 1\n"}, "import { a } from './z'"),
    ({"x.ts": "export const x = () => import('./y')\n", "y.ts": "export const y = 1\n"}, "import('./y')"),
    ({"x.ts": "import cfg from './y'\nexport const x = () => cfg\n", "y.ts": "export default { a: 1 }\n"}, "import cfg from './y'"),
    ({"x.ts": "import { x as again } from './y'\nexport const x = () => again\n", "y.ts": "export * from './x'\nexport * from './z'\n", "z.ts": "export const z = 1\n"}, "again"),
    ({"x.js": "const { y } = require('./y')\nmodule.exports = { x: () => y }\n", "y.js": "module.exports = { y: 1 }\n"}, "require('./y')"),
])
def test_ways_to_share(files, wanted):
    root = next(iter(files))
    whole = root.endswith(".js") or "again" in files[root]
    result = bring({f"a/{path}": text for path, text in files.items()}, None, f"a/{root}", None if whole else ("x",), f"src/{root}")
    assert wanted in written(result)[f"src/{root}"] and loose_ends(result) == []


STARS_VUE = """<template>
  <b class="★">{{ round(score) }}</b>
</template>

<script setup lang="ts">
import { round } from './numbers'
const props = defineProps<{ score: number }>()
</script>

<style scoped>
b { color: gold }
</style>
"""


def test_a_vue_component_comes_with_template_and_styles():
    old = {"a/Stars.vue": STARS_VUE, "a/numbers.ts": "export const round = (value: number) => Math.round(value)\n", "a/x.ts": "import Stars from './Stars.vue'\nexport const x = Stars\n"}
    files = written(bring(old, None, "a/x.ts", ("x",), "src/numbers.ts"))
    assert files["src/Stars.vue"] == STARS_VUE.replace("./numbers", "./a-numbers") and "from './Stars.vue'" in files["src/numbers.ts"]


@pytest.mark.parametrize("there, here", [
    ("export const h = (a: string[]) => a.join(' ')\n", "export const h = (a: string[]) => a.join('')\n"),
    ("export const h = () => fetch('https://old.example/api')\n", "export const h = () => fetch('https://new.example/pay')\n"),
    ("import { U } from './u'\nexport const h = () => U\n", "import { U } from './v'\nexport const h = () => U\n"),
    ("import { U } from 'one'\nexport const h = () => U\n", "import { U } from 'two'\nexport const h = () => U\n"),
    ("export function h() {\n  return\n  1\n}\n", "export function h() {\n  return 1\n}\n"),
])
def test_nearly_the_same_is_not_the_same(there, here):
    old = {"a/x.ts": "import { h } from './h'\nexport const x = () => h\n", "a/h.ts": there, "a/u.ts": "export const U = 1\n"}
    new = {"lib/h.ts": here, "lib/v.ts": "export const U = 2\n"}
    result = bring(old, new, "a/x.ts", ("x",), "src/x.ts")
    assert not result.used_here and result.differs["h"] == "lib/h.ts" and "src/h.ts" in written(result)


def test_the_same_in_another_style_is_the_same():
    old = {"a/x.ts": "import { h } from './h'\nexport const x = () => h\n", "a/h.ts": "import { U } from './u'\n// why\nexport const h = (a: string, b: string) =>\n  go(a, \"b\", U)\nconst go = (...all: unknown[]) => all\n", "a/u.ts": "export const U = 1\n"}
    new = {"lib/h.ts": "import { U } from '../v'\nexport const h = (\n  a: string,\n  b: string,\n) => go(a, 'b', U);\nconst go = (...all: unknown[]) => all;\n", "v.ts": "export const U = 1;\n"}
    result = bring(old, new, "a/x.ts", ("x",), "src/x.ts")
    assert result.used_here == {"h": "lib/h.ts"} and list(written(result)) == ["src/x.ts"]


def test_an_import_keeps_its_comments_when_its_path_changes():
    old = {"tsconfig.json": '{"compilerOptions": {"paths": {"~/*": ["./a/*"]}}}', "a/p.ts": "export const p = 1\n", "a/q.ts": "export const q = 1\n", "a/all.ts": "export * from './p'\nexport * from './q'\n",
           "a/x.ts": "// @ts-ignore\nimport { p, q } from '~/all' // see ~/all\nexport const x = () => [p, q]\n"}
    code = written(bring(old, None, "a/x.ts", ("x",), "src/x.ts"))["src/x.ts"]
    assert code.startswith("// @ts-ignore\nimport { p } from './p'\nimport { q } from './q' // see ~/all\n")


def test_files_that_were_brought_before_are_used_again():
    old = {"a/x.ts": "import { h } from './h'\nexport const x = () => h\n", "a/h.ts": "export const h = 1\n"}
    known = {"src/h.ts": "same", "src/other.ts": "x"}
    again = bring(old, None, "a/x.ts", ("x",), "src/x.ts", near=known)
    assert set(written(again)) == {"src/x.ts", "src/h.ts"}
    other = bring(old, None, "a/x.ts", ("x",), "src/x.ts", near=known, different={"src/h.ts"})
    assert set(written(other)) == {"src/x.ts", "src/a-h.ts"} and "'./a-h'" in written(other)["src/x.ts"]


def test_an_absolute_folder_ends():
    from imports import Modules

    assert Modules({"a.ts"}, {"a.ts"}, lambda path: "", {}).resolve("/x/y/z.ts", "~/none") is None
