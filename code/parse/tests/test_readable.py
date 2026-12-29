"""Files that hold more than code."""

import json

import pytest

from parse.extract import extract
from search.finder import Finder
from testing.indexing import index_repo
from testing.repos import make_repo
from testing.stand_ins.fake_embedder import FakeEmbedder


@pytest.mark.parametrize("path, name", [("ui/CartRow.vue", "CartRow"), ("ui/cart-row/index.svelte", "cart-row")])
def test_a_component_file_is_a_component_and_its_script_keeps_its_lines(path, name):
    code = '<template>\n  <div>é</div>\n</template>\n<script lang="ts">\nexport function addItem(x: string) { return x }\n</script>\n'
    found = {s["name"]: (s["kind"], s["line"], s["exported"]) for s in extract(path, code.encode())["syms"]}
    assert found == {"addItem": ("function", 5, True), name: ("class", 1, True)}


def test_a_notebook_is_read_as_its_code_cells():
    cells = [
        {"cell_type": "markdown", "source": ["def no(): pass"]},
        {
            "cell_type": "code",
            "source": [
                "%matplotlib inline\n",
                "!pip install x\n",
                "def clean(rows):\n",
                '    """Drop empty rows."""\n',
                "    return rows",
            ],
        },
    ]
    found = extract("a.ipynb", json.dumps({"cells": cells}).encode())["syms"]
    assert [(s["name"], s["doc"], s["line"]) for s in found] == [("clean", "Drop empty rows.", 3)]
    assert extract("broken.ipynb", b"{")["syms"] == [] == extract("list.ipynb", b"[]")["syms"]


def test_component_files_and_notebooks_go_through_the_whole_pipeline(own_home, tmp_path):
    """Their code is cut out of the file first, once. Cutting twice leaves nothing."""
    script = "export function {0}(rows: string[]) {{\n  return rows;\n}}\n"
    cells = [
        {"cell_type": "code", "source": ["def drop_empty(rows):\n", '    """Drop empty rows."""\n', "    return rows"]}
    ]
    index_repo(
        make_repo(
            tmp_path / "repo",
            {
                "ui/CartRow.vue": f'<template><b>x</b></template>\n<script lang="ts">\n{script.format("addItem")}</script>\n',
                "ui/PriceTag.svelte": f'<script lang="ts">\n{script.format("showPrice")}</script>\n<b>x</b>\n',
                "train.ipynb": json.dumps({"cells": cells}),
            },
        ),
        "mixed",
    )
    finder = Finder(FakeEmbedder())
    for name, symbol, code in (
        ("addItem", "ui/CartRow.vue#addItem", "export function addItem"),
        ("CartRow", "ui/CartRow.vue#CartRow", ""),
        ("showPrice", "ui/PriceTag.svelte#showPrice", "export function showPrice"),
        ("PriceTag", "ui/PriceTag.svelte#PriceTag", ""),
        ("dropEmpty", "train.ipynb#drop_empty", "def drop_empty(rows):"),
    ):
        assert finder.find("mixed", "x", names=[name])[0]["symbol"] == symbol
        assert finder.show("mixed", symbol)[0]["code"].startswith(code)
