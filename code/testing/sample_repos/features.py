"""Two projects as dictionaries, and a feature that goes from one to the other."""

import re

from bring.feature import files
from bring.feature.feature import bring_feature
from parse.extract import extract


class Files(files.Files):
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
        for symbol in (extract(file, here.text(file).encode()) or {}).get("syms", ()):
            exported.setdefault(symbol["name"], []).append(file)
    return bring_feature(Files(old), here, lambda name: exported.get(name, []), path, names, to, **options)


def written(result):
    return {part.to: part.code for part in result.parts}


def loose_ends(result, here=()):
    """Imports of own files that lead nowhere."""
    files = {**dict(here), **written(result)}
    known = Files(files)
    return [
        (path, module)
        for path in written(result)
        for module in re.findall(r"(?:from|import|\()\s*['\"]([.~@][^'\"]*)['\"]", files[path])
        if not known.resolve(path, module)
    ]
