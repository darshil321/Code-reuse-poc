"""New paths, and nothing else that changes."""

from testing.sample_repos.features import OLD, bring, written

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
    old = {
        "a/Stars.vue": STARS_VUE,
        "a/numbers.ts": "export const round = (value: number) => Math.round(value)\n",
        "a/x.ts": "import Stars from './Stars.vue'\nexport const x = Stars\n",
    }
    files = written(bring(old, None, "a/x.ts", ("x",), "src/numbers.ts"))
    assert (
        files["src/Stars.vue"] == STARS_VUE.replace("./numbers", "./a-numbers")
        and "from './Stars.vue'" in files["src/numbers.ts"]
    )


def test_an_import_keeps_its_comments_when_its_path_changes():
    old = {
        "tsconfig.json": '{"compilerOptions": {"paths": {"~/*": ["./a/*"]}}}',
        "a/p.ts": "export const p = 1\n",
        "a/q.ts": "export const q = 1\n",
        "a/all.ts": "export * from './p'\nexport * from './q'\n",
        "a/x.ts": "// @ts-ignore\nimport { p, q } from '~/all' // see ~/all\nexport const x = () => [p, q]\n",
    }
    code = written(bring(old, None, "a/x.ts", ("x",), "src/x.ts"))["src/x.ts"]
    assert code.startswith("// @ts-ignore\nimport { p } from './p'\nimport { q } from './q' // see ~/all\n")


def test_endings_follow_the_project():
    here = {"src/a.ts": "import { b } from './b.js'\nexport const a = b\n", "src/b.ts": "export const b = 1\n"}
    assert "from './Badge.js'" in written(bring(OLD, here))["src/cart/Cart.tsx"]
