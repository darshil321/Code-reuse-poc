"""Long comments tell the history of the project they come from. Only their first sentence travels."""

import pytest

from bring.trim import shortened
from parse.trees import parse


def test_a_long_comment_becomes_its_first_sentence():
    text = """/**
 * Reads an error body. Written after the prod review of 21 August,
 * where this blocked two diagnoses.
 *
 * @param text the body
 */
export function read(text: string) {
  // One KB is enough. The review asked for one to two,
  // see the notes.
  return text.slice(0, 1024) // short
}
"""
    assert (
        shortened("a.ts", text)
        == """/** Reads an error body. */
export function read(text: string) {
  // One KB is enough.
  return text.slice(0, 1024) // short
}
"""
    )


@pytest.mark.parametrize(
    "kept",
    [
        "// eslint-disable-next-line no-console -- because. It is so.\nf()\n",
        "// @ts-expect-error the types are wrong. Really.\nf()\n",
        "/* @vite-ignore */\nf()\n",
        "// biome-ignore lint/x: never reordered. Never.\nf()\n",
        "/*! Copyright 2020 Somebody. All rights reserved. */\nf()\n",
        "/**\n * @license MIT\n * Somebody. Something.\n */\nf()\n",
        '/// <reference types="vite/client" />\nf()\n',
        "const url = 'https://a.b/c // no comment. At all.'\n",
        "f() // Short one. Two sentences.\n",
    ],
)
def test_what_a_tool_or_a_licence_needs_stays(kept):
    assert shortened("a.ts", kept) == kept


def test_python_and_jsx():
    assert (
        shortened("a.py", "# Rounds up. As the\n# old shop did.\nx = 1  # noqa: E501\n")
        == "# Rounds up.\nx = 1  # noqa: E501\n"
    )
    tag = "const a = (\n  <b>\n    {/* The price. As in the design of May,\n        which was changed twice. */}\n    {price}\n  </b>\n)\n"
    assert shortened("a.tsx", tag) == "const a = (\n  <b>\n    {/* The price. */}\n    {price}\n  </b>\n)\n"


def test_the_code_itself_stays_the_same():
    text = "const a = `\n// not a comment. No.\n`\n// Yes. A\n// comment.\nconst b = /\\/\\/ x\\. y/\n"
    out = shortened("a.ts", text)
    without = lambda source: [
        node.type for node in parse("a.ts", source.encode()).root_node.children if node.type != "comment"
    ]
    assert "// not a comment. No." in out and "// Yes.\n" in out and without(text) == without(out)
