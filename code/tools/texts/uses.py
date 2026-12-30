"""What uses a function, as text."""

from indexed.uses import MOST_USES

MOST_PER_STEP = 60


def used_in(symbol, uses):
    """uses: the answer of who_uses, nearest first."""
    if not uses:
        return f"No use of {symbol} is known. Calls of methods are often missing here: search the text for its name before you rely on this."
    parts = [_step(steps, [use for use in uses if use["steps"] == steps]) for steps in range(1, uses[-1]["steps"] + 1)]
    if len(uses) >= MOST_USES:
        parts.append(f"There are more than these {MOST_USES}.")
    return "\n\n".join([f"{symbol} is used in {_files(uses)}.", *parts])


def _step(steps, uses):
    title = "Uses it directly:" if steps == 1 else f"Uses it through {steps - 1} other{'s' if steps > 2 else ''}:"
    lines = [f"- {use['file']}:{use['line'] or 1} {_where(use)}" for use in uses[:MOST_PER_STEP]]
    left = len(uses) - len(lines)
    return "\n".join([title, *lines, *([f"- and {left} more places"] if left else [])])


def _where(use):
    """Which function the place is in; an import is in none."""
    return f"in {use['symbol'].partition('#')[2]}" if use["symbol"] else use["kind"]


def _files(uses):
    count = len({use["file"] for use in uses})
    return f"{count} file{'s' if count != 1 else ''}"
