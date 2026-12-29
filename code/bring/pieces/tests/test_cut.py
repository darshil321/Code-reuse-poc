"""Taking a piece of code out of a file with everything it needs, and nothing else."""

from bring.pieces.cut import cut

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
    piece = cut("src/PriceTag.tsx", FILE, "PriceTag")
    for needed in (
        "'use client'",
        "import { useState } from 'react'",
        "import type { Money } from './types'",
        "import cn from '~/lib/cn'",
        "/** Cents to text. */\nconst LOCALE",
        "type Props",
        "function helper",
        "/** The price tag. */",
        "PriceTag.displayName",
        "import './styles.css'",
    ):
        assert needed in piece.code, needed
    for foreign in ("UNUSED", "other", "Weight", "clsx", "memo", "belongs to nothing"):
        assert foreign not in piece.code, foreign
    assert piece.imports == (("react", "useState"), ("./types", "Money"), ("~/lib/cn", "default"), ("./styles.css", ""))


def test_the_order_and_the_text_stay_as_they_were():
    piece = cut("src/PriceTag.tsx", FILE, "PriceTag")
    assert (
        piece.code.index("LOCALE")
        < piece.code.index("type Props")
        < piece.code.index("function helper")
        < piece.code.index("export function")
    )
    assert "  const [open] = useState(false)\n  return <b" in piece.code


def test_without_a_name_the_whole_file_comes():
    piece = cut("src/PriceTag.tsx", FILE)
    assert piece.code == FILE and ("./styles.css", "") in piece.imports and ("react", "useMemo") in piece.imports


def test_what_the_file_does_when_it_is_loaded_is_said():
    piece = cut("a.ts", "import { on } from './on'\non('start')\nwindow.a = 1\nexport const x = () => window.b\n", "x")
    assert piece.runs == ("on('start')", "window.a = 1") and "window.a" not in piece.code
