"""Each language: which functions and types are found, where, whether they are public, and with which comment."""
import json

import extract
import pytest

SAMPLES = {
    "a.kt": ("""/** Formats money. */
fun formatPrice(amount: Double): String { return amount.toString() }
class Cart {
  private fun secret() = 1
  // adds an item
  fun add(item: String): Boolean { return true }
}
""", [("function", "formatPrice", None, True, 2, 2, "Formats money."), ("class", "Cart", None, True, 3, 7, ""),
      ("method", "secret", "Cart", False, 4, 4, ""), ("method", "add", "Cart", True, 6, 6, "adds an item")]),
    "a.swift": ("""/// Formats money.
public func formatPrice(_ a: Double) -> String { return "" }
struct CartView: View {
  private func load() async { }
}
""", [("function", "formatPrice", None, True, 2, 2, "Formats money."), ("class", "CartView", None, True, 3, 5, ""),
      ("method", "load", "CartView", False, 4, 4, "")]),
    "a.dart": ("""/// Formats money.
String formatPrice(double a) {
  return "";
}
class CartWidget extends StatelessWidget {
  @override
  Widget build(BuildContext c) {
    return Text("x");
  }
  void _hide() {}
}
""", [("function", "formatPrice", None, True, 2, 4, "Formats money."), ("class", "CartWidget", None, True, 5, 11, ""),
      ("method", "build", "CartWidget", True, 7, 9, ""), ("method", "_hide", "CartWidget", False, 10, 10, "")]),
    "a.php": ("""<?php
/** Formats money. */
function format_price($a) { return "$a"; }
class Cart {
  private function s() {}
}
""", [("function", "format_price", None, True, 3, 3, "Formats money."), ("class", "Cart", None, True, 4, 6, ""),
      ("method", "s", "Cart", False, 5, 5, "")]),
    "a.rb": ("""# Formats money.
def format_price(a)
  a.to_s
end
module Shop
  def self.build; end
end
""", [("function", "format_price", None, True, 2, 4, "Formats money."), ("class", "Shop", None, True, 5, 7, ""),
      ("method", "build", "Shop", True, 6, 6, "")]),
    "a.rs": ("""/// Formats money.
#[inline]
pub fn format_price(a: f64) -> String { a.to_string() }
pub struct Cart { id: u32 }
impl Cart {
    fn secret(&self) {}
}
""", [("function", "format_price", None, True, 3, 3, "Formats money."), ("class", "Cart", None, True, 4, 4, ""),
      ("method", "secret", "Cart", False, 6, 6, "")]),
    "a.cs": ("""namespace Shop {
  /// <summary>Holds items.</summary>
  public class Cart {
    private bool Add(int x) { return true; }
  }
}
""", [("class", "Cart", None, True, 3, 5, "Holds items."), ("method", "Add", "Cart", False, 4, 4, "")]),
    "a.c": ("/* adds */\nchar *add(int a) { return 0; }\nstatic int hidden(void) { return 1; }\nstruct cart *mentioned;\n",
            [("function", "add", None, True, 2, 2, "adds"), ("function", "hidden", None, False, 3, 3, "")]),
    "a.h": ("template <class T> class Cart { int add(int a) { return a; } };\n",
            [("class", "Cart", None, True, 1, 1, ""), ("method", "add", "Cart", True, 1, 1, "")]),
    "a.cpp": ("// first item\nItem& first(Cart& c) { return c.items[0]; }\nconst Item& Cart::last() const { return items.back(); }\n",
              [("function", "first", None, True, 2, 2, "first item"), ("function", "last", None, True, 3, 3, "")]),
    "a.sh": ("#!/bin/bash\n# Deploys one service.\ndeploy_service() {\n  echo hi\n}\n",
             [("function", "deploy_service", None, True, 3, 5, "Deploys one service.")]),
    "a.tf": ('# Uploads.\nresource "aws_s3_bucket" "uploads" {\n  bucket = "x"\n}\nvariable "region" {}\n',
             [("class", "aws_s3_bucket.uploads", None, True, 2, 4, "Uploads.")]),
    "a.sql": ("-- monthly revenue\nCREATE VIEW revenue AS SELECT 1;\n", [("class", "revenue", None, True, 2, 2, "monthly revenue")]),
}


@pytest.mark.parametrize("path", SAMPLES)
def test_functions_and_types(path):
    code, expected = SAMPLES[path]
    found = extract.extract(path, code.encode())["syms"]
    assert [(s["kind"], s["name"], s["parent"], s["exported"], s["line"], s["end"], s["doc"]) for s in found] == expected


def test_calls_are_read():
    called = [name for name, _, _ in extract.extract("a.kt", b"fun a() { b(); x.c() }\n")["calls"]]
    assert called == ["b", "x.c"]


@pytest.mark.parametrize("path, name", [("ui/CartRow.vue", "CartRow"), ("ui/cart-row/index.svelte", "cart-row")])
def test_a_component_file_is_a_component_and_its_script_keeps_its_lines(path, name):
    code = '<template>\n  <div>é</div>\n</template>\n<script lang="ts">\nexport function addItem(x: string) { return x }\n</script>\n'
    found = {s["name"]: (s["kind"], s["line"], s["exported"]) for s in extract.extract(path, code.encode())["syms"]}
    assert found == {"addItem": ("function", 5, True), name: ("class", 1, True)}


def test_a_notebook_is_read_as_its_code_cells():
    cells = [{"cell_type": "markdown", "source": ["def no(): pass"]},
             {"cell_type": "code", "source": ["%matplotlib inline\n", "!pip install x\n", "def clean(rows):\n", '    """Drop empty rows."""\n', "    return rows"]}]
    found = extract.extract("a.ipynb", json.dumps({"cells": cells}).encode())["syms"]
    assert [(s["name"], s["doc"], s["line"]) for s in found] == [("clean", "Drop empty rows.", 3)]
    assert extract.extract("broken.ipynb", b"{")["syms"] == [] == extract.extract("list.ipynb", b"[]")["syms"]


def test_every_new_language_goes_through_the_whole_pipeline(own_home, tmp_path):
    from conftest import FakeEmbedder, add, make_repo
    from finder import Finder

    add(make_repo(tmp_path / "repo", {path: code for path, (code, _) in SAMPLES.items()}), "mixed")
    finder = Finder(FakeEmbedder())
    for path, names, wanted in (("x.kt", ["formatPrice"], "a.kt#formatPrice"), ("x.rs", ["formatPrice"], "a.rs#format_price"),
                                ("x.sh", ["deployService"], "a.sh#deploy_service"), ("x.tf", ["uploads bucket"], "a.tf#aws_s3_bucket.uploads")):
        assert [hit["symbol"] for hit in finder.find("mixed", "x", file=path, names=names)][0] == wanted
    assert finder.show("mixed", "a.dart#formatPrice")[0]["code"].endswith("}")


def test_component_files_and_notebooks_go_through_the_whole_pipeline(own_home, tmp_path):
    """Their code is cut out of the file first, once. Cutting twice leaves nothing."""
    from conftest import FakeEmbedder, add, make_repo
    from finder import Finder

    script = "export function {0}(rows: string[]) {{\n  return rows;\n}}\n"
    cells = [{"cell_type": "code", "source": ["def drop_empty(rows):\n", '    """Drop empty rows."""\n', "    return rows"]}]
    add(make_repo(tmp_path / "repo", {
        "ui/CartRow.vue": f"<template><b>x</b></template>\n<script lang=\"ts\">\n{script.format('addItem')}</script>\n",
        "ui/PriceTag.svelte": f"<script lang=\"ts\">\n{script.format('showPrice')}</script>\n<b>x</b>\n",
        "train.ipynb": json.dumps({"cells": cells}),
    }), "mixed")
    finder = Finder(FakeEmbedder())
    for name, symbol, code in (
        ("addItem", "ui/CartRow.vue#addItem", "export function addItem"), ("CartRow", "ui/CartRow.vue#CartRow", ""),
        ("showPrice", "ui/PriceTag.svelte#showPrice", "export function showPrice"), ("PriceTag", "ui/PriceTag.svelte#PriceTag", ""),
        ("dropEmpty", "train.ipynb#drop_empty", "def drop_empty(rows):"),
    ):
        assert finder.find("mixed", "x", names=[name])[0]["symbol"] == symbol
        assert finder.show("mixed", symbol)[0]["code"].startswith(code)
