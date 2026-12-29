"""Imports and exports keep only what is needed."""

import pytest

from bring.pieces.cut import cut


@pytest.mark.parametrize(
    "line, wanted",
    [
        ("import { a, b } from './y' // copied from legacy", "import { a } from './y' // copied from legacy"),
        ("import {a,b}from './y'", "import { a }from './y'"),
        ("import {\n  a,\n  b,\n}\nfrom './y'", "import { a }\nfrom './y'"),
        ("// important\nimport type { a, b } from './y'", "// important\nimport type { a } from './y'"),
        ("// @ts-ignore\nimport { a, b } from './y'", "// @ts-ignore\nimport { a } from './y'"),
    ],
)
def test_an_import_loses_only_the_names_nobody_needs(line, wanted):
    assert wanted + "\n" in cut("a.ts", f"{line}\nexport const x = () => a\n", "x").code


@pytest.mark.parametrize(
    "text, wanted",
    [
        ("const a = 1\nconst x = 2\nexport {\n  a, // first\n  x,\n}\n", "export { x }"),
        ("const a = 1\nconst x = 2\n// a shape {\nexport { x, a }\n", "export { x }"),
        ("type X = 1\ntype x = X\nexport type { X, x }\n", "export type { x }"),
        ("let x\nif (typeof window !== 'undefined') {\n  x = new Map()\n}\nexport { x }\n", "x = new Map()"),
    ],
)
def test_what_belongs_to_a_name_stays(text, wanted):
    assert wanted in cut("a.ts", text, "x").code
