"""The many ways to write a function and to share it."""

import pytest

from bring.pieces.cut import NotThere, cut


@pytest.mark.parametrize(
    "text, name, wanted, unwanted",
    [
        ("const a = 1\nconst b = 2\nexport { a, b as c }\n", "a", "export { a }", "b"),
        (
            "export default function () { return go() }\nfunction go() { return 1 }\nfunction stay() {}\n",
            None,
            "stay",
            "nothing",
        ),
        (
            "import * as z from 'zod'\nexport const one = z.string()\nexport const two = 2\n",
            "one",
            "import * as z from 'zod'",
            "two",
        ),
        (
            "export class Shop { open() { return HOURS } }\nconst HOURS = 9\nconst LATE = 23\n",
            "Shop.open",
            "const HOURS",
            "LATE",
        ),
        (
            "const { a, b: [c] } = load()\nexport const f = () => c\nfunction load() { return x }\nconst x = 1\n",
            "f",
            "const { a, b: [c] }",
            "nothing",
        ),
        ("export function f() { return g() }\nfunction g() { return f() }\n", "f", "function g", "nothing"),
        (
            "enum Size { S }\ninterface Box { size: Size }\nexport const f = (box: Box) => box\n",
            "f",
            "enum Size",
            "nothing",
        ),
    ],
)
def test_ways_to_write_it(text, name, wanted, unwanted):
    code = cut("a.ts", text, name).code
    assert wanted in code and unwanted not in code


def test_a_name_that_is_not_there_is_said():
    with pytest.raises(NotThere, match="nothing called 'gone' in a.ts"):
        cut("a.ts", "export const a = 1\n", "gone")


def test_a_nameless_default_is_found_by_the_name_of_its_file():
    text = "export default () => ({ port: 1 })\nexport const b = 2\n"
    assert cut("src/vite.config.ts", text, "vite.config").code == "export default () => ({ port: 1 })\n"
