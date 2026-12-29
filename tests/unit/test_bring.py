"""Taking a piece of code out of a file with everything it needs, and nothing else."""
import bring
import pytest

FILE = """'use client'

import { useState, useMemo as memo } from 'react'
import type { Money, Weight } from './types'
import cn, { clsx } from '~/lib/cn'
import './styles.css'

// A note that belongs to nothing.

/** Cents to text. */
const LOCALE = 'en-IN'
const UNUSED = 1

type Props = { amount: Money }

function helper(amount: Money) {
  return amount.toLocaleString(LOCALE)
}

/** The price tag. */
export function PriceTag({ amount }: Props) {
  const [open] = useState(false)
  return <b className={cn(open && 'open')}>{helper(amount)}</b>
}
PriceTag.displayName = 'PriceTag'

export const other = (weight: Weight) => memo(() => clsx(weight, UNUSED), [])
"""


def test_a_function_comes_with_what_it_needs_and_nothing_else():
    piece = bring.cut("src/PriceTag.tsx", FILE, "PriceTag")
    for needed in ("'use client'", "import { useState } from 'react'", "import type { Money } from './types'", "import cn from '~/lib/cn'",
                   "/** Cents to text. */\nconst LOCALE", "type Props", "function helper", "/** The price tag. */", "PriceTag.displayName", "import './styles.css'"):
        assert needed in piece.code, needed
    for foreign in ("UNUSED", "other", "Weight", "clsx", "memo", "belongs to nothing"):
        assert foreign not in piece.code, foreign
    assert piece.imports == (("react", "useState"), ("./types", "Money"), ("~/lib/cn", "default"), ("./styles.css", ""))


def test_the_order_and_the_text_stay_as_they_were():
    piece = bring.cut("src/PriceTag.tsx", FILE, "PriceTag")
    assert piece.code.index("LOCALE") < piece.code.index("type Props") < piece.code.index("function helper") < piece.code.index("export function")
    assert "  const [open] = useState(false)\n  return <b" in piece.code


def test_without_a_name_the_whole_file_comes():
    piece = bring.cut("src/PriceTag.tsx", FILE)
    assert piece.code == FILE and ("./styles.css", "") in piece.imports and ("react", "useMemo") in piece.imports


@pytest.mark.parametrize("text, name, wanted, unwanted", [
    ("const a = 1\nconst b = 2\nexport { a, b as c }\n", "a", "export { a }", "b"),
    ("export default function () { return go() }\nfunction go() { return 1 }\nfunction stay() {}\n", None, "stay", "nothing"),
    ("import * as z from 'zod'\nexport const one = z.string()\nexport const two = 2\n", "one", "import * as z from 'zod'", "two"),
    ("export class Shop { open() { return HOURS } }\nconst HOURS = 9\nconst LATE = 23\n", "Shop.open", "const HOURS", "LATE"),
    ("const { a, b: [c] } = load()\nexport const f = () => c\nfunction load() { return x }\nconst x = 1\n", "f", "const { a, b: [c] }", "nothing"),
    ("export function f() { return g() }\nfunction g() { return f() }\n", "f", "function g", "nothing"),
    
    ("enum Size { S }\ninterface Box { size: Size }\nexport const f = (box: Box) => box\n", "f", "enum Size", "nothing"),
])
def test_ways_to_write_it(text, name, wanted, unwanted):
    code = bring.cut("a.ts", text, name).code
    assert wanted in code and unwanted not in code


def test_python_pieces():
    text = 'import os\nfrom math import pi, tau\n\nRATE = 2\nOTHER = 3\n\n\n# How big.\n@cached\ndef area(r):\n    """Size."""\n    return pi * r * RATE\n\n\ndef stay():\n    return os.name, OTHER\n'
    piece = bring.cut("shape.py", text, "area")
    assert "from math import pi, tau" in piece.code and "RATE = 2" in piece.code and "# How big.\n@cached\ndef area" in piece.code
    assert "OTHER" not in piece.code and "import os" not in piece.code
    assert piece.imports == (("math", "pi"),)


def test_a_language_without_pieces_gives_the_whole_file():
    text = "package a\n\nfunc One() int { return 1 }\n\nfunc Two() int { return 2 }\n"
    assert bring.cut("a.go", text, "One").code == text


def test_a_name_that_is_not_there_is_said():
    with pytest.raises(bring.NotThere, match="nothing called 'gone' in a.ts"):
        bring.cut("a.ts", "export const a = 1\n", "gone")


def test_changes_are_made_everywhere_or_refused():
    assert bring.changed(["f(a) + f(b)", "x"], [{"old": "f(", "new": "g("}, {"old": "x", "new": "y"}]) == ["g(a) + g(b)", "y"]
    with pytest.raises(ValueError, match="not in the code: 'nope'"):
        bring.changed(["f(a)"], [{"old": "f", "new": "g"}, {"old": "nope", "new": ""}])
    with pytest.raises(ValueError, match="empty"):
        bring.changed(["f(a)"], [{"old": "", "new": "g"}])


@pytest.mark.parametrize("project, lines", [("acme-shop", [1, 3]), ("web", []), ("gmg-web", [5, 7, 8])])
def test_names_of_the_other_client_are_found(project, lines):
    assert bring.mentions("// Acme wants this\nconst a = 1\nconst url = 'acme-shop.com'\nconst web = 2\nconst gmgTheme = 1\nconst segmgent = 1\nconst useGmg = 1\nconst isGMGShop = 1\n", project) == lines


def test_only_new_files_inside_the_project_are_written(tmp_path):
    root = tmp_path / "shop"
    (root / ".git").mkdir(parents=True)
    (root / "old.ts").write_text("mine")
    (root / "out").symlink_to(tmp_path)
    for bad in ("../x.ts", "/tmp/x.ts", "out/x.ts", ".git/x.ts", ".GIT/hooks/x.ts", ""):
        with pytest.raises(ValueError, match="inside this project"):
            bring.write(root, [("src/fine.ts", "code"), (bad, "code")])
    with pytest.raises(ValueError, match="is there already"):
        bring.write(root, [("src/fine.ts", "code"), ("old.ts", "code")])
    assert not (root / "src").exists()
    bring.write(root, [("src/new/x.ts", "code")])
    assert (root / "src/new/x.ts").read_text() == "code" and (root / "old.ts").read_text() == "mine"


def test_missing_packages(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"zod": "1"}}')
    app = tmp_path / "app"
    app.mkdir()
    (app / "package.json").write_text('{"devDependencies": {"@scope/kit": "1"}}')
    modules = ["zod", "zod/v4", "@scope/kit/deep", "node:fs", "fs", "react", "@other/x/y", "./near", "~/lib/cn", "@/lib/cn"]
    assert bring.missing_packages(app / "src/new.ts", tmp_path, modules) == ["@other/x", "react"]
    assert bring.missing_packages(tmp_path / "a.py", tmp_path, ["requests"]) == []


def test_a_nameless_default_is_found_by_the_name_of_its_file():
    text = "export default () => ({ port: 1 })\nexport const b = 2\n"
    assert bring.cut("src/vite.config.ts", text, "vite.config").code == "export default () => ({ port: 1 })\n"


@pytest.mark.parametrize("line, wanted", [
    ("import { a, b } from './y' // copied from legacy", "import { a } from './y' // copied from legacy"),
    ("import {a,b}from './y'", "import { a }from './y'"),
    ("import {\n  a,\n  b,\n}\nfrom './y'", "import { a }\nfrom './y'"),
    ("// important\nimport type { a, b } from './y'", "// important\nimport type { a } from './y'"),
    ("// @ts-ignore\nimport { a, b } from './y'", "// @ts-ignore\nimport { a } from './y'"),
])
def test_an_import_loses_only_the_names_nobody_needs(line, wanted):
    assert wanted + "\n" in bring.cut("a.ts", f"{line}\nexport const x = () => a\n", "x").code


@pytest.mark.parametrize("text, wanted", [
    ("const a = 1\nconst x = 2\nexport {\n  a, // first\n  x,\n}\n", "export { x }"),
    ("const a = 1\nconst x = 2\n// a shape {\nexport { x, a }\n", "export { x }"),
    ("type X = 1\ntype x = X\nexport type { X, x }\n", "export type { x }"),
    ("let x\nif (typeof window !== 'undefined') {\n  x = new Map()\n}\nexport { x }\n", "x = new Map()"),
])
def test_what_belongs_to_a_name_stays(text, wanted):
    assert wanted in bring.cut("a.ts", text, "x").code


def test_python_names_from_blocks_come_along():
    text = "try:\n    import orjson as json\nexcept ImportError:\n    import json\nif True:\n    LIMIT = 3\nif True:\n    OTHER = 4\n\n\ndef f(x):\n    return json.dumps(x)[:LIMIT]\n"
    code = bring.cut("a.py", text, "f").code
    assert "import orjson as json" in code and "LIMIT = 3" in code and "OTHER" not in code


def test_what_the_file_does_when_it_is_loaded_is_said():
    piece = bring.cut("a.ts", "import { on } from './on'\non('start')\nwindow.a = 1\nexport const x = () => window.b\n", "x")
    assert piece.runs == ("on('start')", "window.a = 1") and "window.a" not in piece.code


def test_nothing_stays_behind_when_one_file_cannot_be_written(tmp_path):
    (tmp_path / "keep.ts").write_text("a file")
    with pytest.raises(ValueError, match="Nothing was written"):
        bring.write(tmp_path, [("src/a.ts", "code"), ("keep.ts/b.ts", "code")])
    with pytest.raises(ValueError, match="same place"):
        bring.write(tmp_path, [("src/a.ts", "code"), ("src/A.ts", "code")])
    assert not (tmp_path / "src/a.ts").exists()


def test_a_damaged_manifest_does_not_stop_anything(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"zod": "1",},}')
    assert bring.missing_packages(tmp_path / "a.ts", tmp_path, ["zod", "react"]) == ["react"]


def test_places_are_told_from_the_top_of_the_project(tmp_path):
    assert bring.inside(tmp_path, str(tmp_path / "src/x.ts")) == "src/x.ts" == bring.inside(tmp_path, "./src//x.ts")
    with pytest.raises(ValueError, match="inside this project"):
        bring.inside(tmp_path, "/etc/x.ts")
