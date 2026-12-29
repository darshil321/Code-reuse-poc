"""Where a sentence ends, and which ones stay at home."""

import pytest

from bring.trim import shortened


def test_a_sentence_without_an_end_is_cut_at_a_word():
    out = shortened("a.ts", "/** " + "word " * 80 + "*/\nf()\n")
    assert out.startswith("/** word") and out.endswith("word … */\nf()\n") and len(out.split("\n")[0]) < 180


@pytest.mark.parametrize(
    "sentence", ["Uses 1.5 as the factor, e.g. for www.shop.com.", "What is it?", "`a.b()` is called first."]
)
def test_a_dot_inside_a_sentence_does_not_end_it(sentence):
    assert shortened("a.ts", f"/**\n * {sentence} Then more.\n */\nf()\n") == f"/** {sentence} */\nf()\n"


def test_an_empty_comment_and_an_unknown_language():
    assert shortened("a.ts", "/**\n *\n */\nf()\n") == "f()\n"
    assert shortened("a.go", "// One. Two.\n// Three.\n") == "// One. Two.\n// Three.\n"


def test_a_comment_that_speaks_of_its_project_stays_there():
    text = "/** For Acme only. */\nconst a = 1 // see CLAUDE.md rule 27\n// The usual price.\nconst b = 'acme.com'\n// eslint-disable-next-line acme/rule\nf()\n"
    out = shortened("a.ts", text, "acme-shop")
    assert (
        out == "const a = 1 \n// The usual price.\nconst b = 'acme.com'\n// eslint-disable-next-line acme/rule\nf()\n"
    )
    assert "For Acme only" in shortened("a.ts", text)
