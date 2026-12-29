"""Which files come along, and where they are put."""

from bring.feature.choose import MOST_FILES
from testing.sample_repos.features import OLD, bring, loose_ends, written


def test_no_file_is_written_over_another():
    old = {
        "a/x.ts": "import { b } from './index'\nimport { c } from './deep/index'\nimport { d } from './types'\nimport { e } from './deep/types'\nexport const x = () => [b, c, d, e]\n",
        "a/index.ts": "export const b = 1\n",
        "a/deep/index.ts": "export const c = 2\n",
        "a/types.ts": "export const d = 3\n",
        "a/deep/types.ts": "export const e = 4\n",
    }
    result = bring(old, {"src/Types.ts": "export const mine = 1\n"}, "a/x.ts", ("x",), "src/x.ts")
    names = list(written(result))
    assert (
        len(names) == 5 and len({name.lower() for name in [*names, "src/Types.ts"]}) == 6 and loose_ends(result) == []
    )


def test_too_much_is_not_brought():
    long = {
        f"a/{i}.ts": f"import {{ f{i + 1} }} from './{i + 1}'\nexport const f{i} = () => f{i + 1}()\n"
        for i in range(40)
    }
    result = bring({**long, "a/40.ts": "export const f40 = () => 1\n"}, None, "a/0.ts", ("f0",), "src/0.ts")
    assert len(result.parts) == MOST_FILES and [name for name, _ in result.left] == [f"f{MOST_FILES}"]


def test_tests_come_along_with_their_stand_ins():
    old = {
        **OLD,
        "tests/Cart.test.ts": "import { vi } from 'vitest'\nimport { Cart, unrelated } from '~/cart/Cart'\nvi.mock('~/lib/cn', () => ({ cn: () => '' }))\ntest('it', () => { Cart; unrelated })\n",
    }
    result = bring(old, tests=("tests/Cart.test.ts", "src/cart/tests/Cart.test.ts"))
    test = written(result)["src/cart/tests/Cart.test.ts"]
    assert (
        "from '../Cart'" in test and "vi.mock('../cn'" in test and "unrelated" in written(result)["src/cart/Cart.tsx"]
    )
    assert loose_ends(result) == []


def test_files_that_were_brought_before_are_used_again():
    old = {"a/x.ts": "import { h } from './h'\nexport const x = () => h\n", "a/h.ts": "export const h = 1\n"}
    known = {"src/h.ts": "same", "src/other.ts": "x"}
    again = bring(old, None, "a/x.ts", ("x",), "src/x.ts", near=known)
    assert set(written(again)) == {"src/x.ts", "src/h.ts"}
    other = bring(old, None, "a/x.ts", ("x",), "src/x.ts", near=known, different={"src/h.ts"})
    assert set(written(other)) == {"src/x.ts", "src/a-h.ts"} and "'./a-h'" in written(other)["src/x.ts"]
