"""When two functions are the same, and when only nearly."""

import pytest

from testing.sample_repos.features import bring, written


@pytest.mark.parametrize(
    "there, here",
    [
        ("export const h = (a: string[]) => a.join(' ')\n", "export const h = (a: string[]) => a.join('')\n"),
        (
            "export const h = () => fetch('https://old.example/api')\n",
            "export const h = () => fetch('https://new.example/pay')\n",
        ),
        ("import { U } from './u'\nexport const h = () => U\n", "import { U } from './v'\nexport const h = () => U\n"),
        ("import { U } from 'one'\nexport const h = () => U\n", "import { U } from 'two'\nexport const h = () => U\n"),
        ("export function h() {\n  return\n  1\n}\n", "export function h() {\n  return 1\n}\n"),
    ],
)
def test_nearly_the_same_is_not_the_same(there, here):
    old = {
        "a/x.ts": "import { h } from './h'\nexport const x = () => h\n",
        "a/h.ts": there,
        "a/u.ts": "export const U = 1\n",
    }
    new = {"lib/h.ts": here, "lib/v.ts": "export const U = 2\n"}
    result = bring(old, new, "a/x.ts", ("x",), "src/x.ts")
    assert not result.used_here and result.differs["h"] == "lib/h.ts" and "src/h.ts" in written(result)


def test_the_same_in_another_style_is_the_same():
    old = {
        "a/x.ts": "import { h } from './h'\nexport const x = () => h\n",
        "a/h.ts": "import { U } from './u'\n// why\nexport const h = (a: string, b: string) =>\n  go(a, \"b\", U)\nconst go = (...all: unknown[]) => all\n",
        "a/u.ts": "export const U = 1\n",
    }
    new = {
        "lib/h.ts": "import { U } from '../v'\nexport const h = (\n  a: string,\n  b: string,\n) => go(a, 'b', U);\nconst go = (...all: unknown[]) => all;\n",
        "v.ts": "export const U = 1;\n",
    }
    result = bring(old, new, "a/x.ts", ("x",), "src/x.ts")
    assert result.used_here == {"h": "lib/h.ts"} and list(written(result)) == ["src/x.ts"]
