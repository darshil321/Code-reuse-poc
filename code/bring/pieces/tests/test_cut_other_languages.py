"""Pieces of files that are no scripts."""

from bring.pieces.cut import cut


def test_python_pieces():
    text = 'import os\nfrom math import pi, tau\n\nRATE = 2\nOTHER = 3\n\n\n# How big.\n@cached\ndef area(r):\n    """Size."""\n    return pi * r * RATE\n\n\ndef stay():\n    return os.name, OTHER\n'
    piece = cut("shape.py", text, "area")
    assert (
        "from math import pi, tau" in piece.code
        and "RATE = 2" in piece.code
        and "# How big.\n@cached\ndef area" in piece.code
    )
    assert "OTHER" not in piece.code and "import os" not in piece.code
    assert piece.imports == (("math", "pi"),)


def test_python_names_from_blocks_come_along():
    text = "try:\n    import orjson as json\nexcept ImportError:\n    import json\nif True:\n    LIMIT = 3\nif True:\n    OTHER = 4\n\n\ndef f(x):\n    return json.dumps(x)[:LIMIT]\n"
    code = cut("a.py", text, "f").code
    assert "import orjson as json" in code and "LIMIT = 3" in code and "OTHER" not in code


def test_a_language_without_pieces_gives_the_whole_file():
    text = "package a\n\nfunc One() int { return 1 }\n\nfunc Two() int { return 2 }\n"
    assert cut("a.go", text, "One").code == text
