"""Long comments tell the history of the project they come from. Only their first sentence travels."""
import extract
import pytest
import trim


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
    assert trim.comments("a.ts", text) == """/** Reads an error body. */
export function read(text: string) {
  // One KB is enough.
  return text.slice(0, 1024) // short
}
"""


@pytest.mark.parametrize("kept", [
    "// eslint-disable-next-line no-console -- because. It is so.\nf()\n",
    "// @ts-expect-error the types are wrong. Really.\nf()\n",
    "/* @vite-ignore */\nf()\n",
    "// biome-ignore lint/x: never reordered. Never.\nf()\n",
    "/*! Copyright 2020 Somebody. All rights reserved. */\nf()\n",
    "/**\n * @license MIT\n * Somebody. Something.\n */\nf()\n",
    "/// <reference types=\"vite/client\" />\nf()\n",
    "const url = 'https://a.b/c // no comment. At all.'\n",
    "f() // Short one. Two sentences.\n",
])
def test_what_a_tool_or_a_licence_needs_stays(kept):
    assert trim.comments("a.ts", kept) == kept


def test_python_and_jsx():
    assert trim.comments("a.py", "# Rounds up. As the\n# old shop did.\nx = 1  # noqa: E501\n") == "# Rounds up.\nx = 1  # noqa: E501\n"
    tag = "const a = (\n  <b>\n    {/* The price. As in the design of May,\n        which was changed twice. */}\n    {price}\n  </b>\n)\n"
    assert trim.comments("a.tsx", tag) == "const a = (\n  <b>\n    {/* The price. */}\n    {price}\n  </b>\n)\n"


def test_a_sentence_without_an_end_is_cut_at_a_word():
    out = trim.comments("a.ts", "/** " + "word " * 80 + "*/\nf()\n")
    assert out.startswith("/** word") and out.endswith("word … */\nf()\n") and len(out.split("\n")[0]) < 180


@pytest.mark.parametrize("sentence", ["Uses 1.5 as the factor, e.g. for www.shop.com.", "What is it?", "`a.b()` is called first."])
def test_a_dot_inside_a_sentence_does_not_end_it(sentence):
    assert trim.comments("a.ts", f"/**\n * {sentence} Then more.\n */\nf()\n") == f"/** {sentence} */\nf()\n"


def test_an_empty_comment_and_an_unknown_language():
    assert trim.comments("a.ts", "/**\n *\n */\nf()\n") == "f()\n"
    assert trim.comments("a.go", "// One. Two.\n// Three.\n") == "// One. Two.\n// Three.\n"


def test_the_code_itself_stays_the_same():
    text = "const a = `\n// not a comment. No.\n`\n// Yes. A\n// comment.\nconst b = /\\/\\/ x\\. y/\n"
    out = trim.comments("a.ts", text)
    without = lambda source: [node.type for node in extract.parse("a.ts", source.encode()).root_node.children if node.type != "comment"]
    assert "// not a comment. No." in out and "// Yes.\n" in out and without(text) == without(out)


def test_a_comment_that_speaks_of_its_project_stays_there():
    text = "/** For Acme only. */\nconst a = 1 // see CLAUDE.md rule 27\n// The usual price.\nconst b = 'acme.com'\n// eslint-disable-next-line acme/rule\nf()\n"
    out = trim.comments("a.ts", text, "acme-shop")
    assert out == "const a = 1 \n// The usual price.\nconst b = 'acme.com'\n// eslint-disable-next-line acme/rule\nf()\n"
    assert "For Acme only" in trim.comments("a.ts", text)
