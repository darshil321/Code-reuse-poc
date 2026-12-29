"""The shop after one of everything: a changed, a new, a renamed and a deleted file."""

import os

from testing.repos import commit, write


def change(root):
    """One of everything: a changed, a new, a renamed and a deleted file."""
    write(
        root,
        {
            "src/cart/row.ts": "import { formatPrice } from '../money/formatPrice';\nexport const cartRow = (n: number) => formatPrice(n, 'INR');\n",
            "src/cart/gift.ts": "import { cartRow } from './row';\n/** Wraps a gift. */\nexport function wrapGift() { return cartRow(1); }\n",
        },
    )
    os.rename(root / "tools/slug.py", root / "tools/links.py")
    os.remove(root / "src/async/withTimeout.ts")
    commit(root)
