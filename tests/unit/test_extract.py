"""What the parser takes from each language."""
import pytest
from extract import extract

SAMPLES = {
    "a.ts": ("""import def, { one as two } from './m';
import * as all from 'pkg';
export { x as y } from './z';
/** Says hi. */
export const hello = (name: string) => two(name);
class Hidden { run() { return this.go(); } private go() {} static make = () => new Hidden(); }
const later = memo(hello);
export { Hidden };
export default function () { return <any>all.thing(); }
""", {("hello", "function", True), ("Hidden", "class", True), ("run", "method", False), ("later", "value_fn", False)}),
    "a.go": ("""package a

import f "fmt"

// Hello says hi.
func Hello() { f.Println("x") }

func (s *Shop) Open() {}
func small() {}
""", {("Hello", "function", True), ("Open", "method", True), ("small", "function", False)}),
    "a.py": ('''from .m import one as two, three
import os.path as osp

@cache
def hello():
    """Says hi."""
    return two(osp.join("a"))

class Shop:
    def open(self): return self._shut()
    def _shut(self): pass

try:
    import fast
except ImportError:
    def slow(): pass
''', {("hello", "function", True), ("Shop", "class", True), ("open", "method", True), ("_shut", "method", False), ("slow", "function", True)}),
    "a.java": ("""import java.util.List;
/** A shop. */
public class Shop {
  public void open() { this.shut(); new List(); }
  private void shut() {}
}
""", {("Shop", "class", True), ("open", "method", True), ("shut", "method", False)}),
}


@pytest.mark.parametrize("path", SAMPLES)
def test_symbols(path):
    source, expected = SAMPLES[path]
    found = extract(path, source.encode())
    assert expected <= {(symbol["name"], symbol["kind"], symbol["exported"]) for symbol in found["syms"]}
    assert found["calls"] and found["imports"]


def test_docs_and_imports():
    typescript, python = (extract(path, SAMPLES[path][0].encode()) for path in ("a.ts", "a.py"))
    assert next(s for s in typescript["syms"] if s["name"] == "hello")["doc"] == "Says hi."
    assert next(s for s in python["syms"] if s["name"] == "hello")["doc"] == "Says hi."
    assert ("./m", "one", "two") in typescript["imports"] and ("pkg", "*", "all") in typescript["imports"]
    assert ("./z", [("x", "y")]) in typescript["reexports"]
    assert (".m", "one", "two") in python["imports"]


def test_other_files_are_left_alone():
    assert extract("a.zig", b"fn main() {}") is None


@pytest.mark.parametrize("source, default", [
    ("export default function Card() {}", "Card"),
    ("function Card() {}\nexport default Card;", "Card"),
    ("const Card = () => 1;\nexport default memo(withTheme(Card));", "Card"),
    ("const Card = () => 1;\nexport { Card as default };", "Card"),
    ("export default class Card {}", "Card"),
    ("export default () => 1;", "price"),
    ("export default async function () {}", "price"),
    ("export default { a: 1 };", None),
    ("export const a = () => 1;", None),
    ("const Card = () => 1;\nexport default React.memo(/* fast */ Card, same);", "Card"),
    ("const Card = () => 1;\nexport default connect(state)(observer(Card));", "Card"),
    ("const reducer = () => 1;\nexport default createStore(reducer);", None),
    ("const Card = () => 1;\nexport default render(Card);", None),
    ("const reducer = () => 1;\nexport default configure(options)(reducer);", None),
    ("const Card = () => 1;\nexport default memo();", None),
    ("const Card = () => 1;\nexport default styled(Card)`color: red`;", None),
])
def test_what_a_file_exports_by_default(source, default):
    found = extract("src/price.ts", source.encode())
    assert found["default"] == default
    assert default is None or {s["name"]: s["exported"] for s in found["syms"]}[default]


def test_the_older_way_to_share_code_between_javascript_files():
    source = """const { one, two: second } = require('./m');
const tax = require("./tax");
const app = express();
function price() { return tax(one()); }
const hidden = () => 1;
exports.round = function (n) { return n; };
module.exports.floor = (n) => n;
module.exports = { price, cut: hidden };
"""
    found = extract("a.js", source.encode())
    assert {("./m", "one", "one"), ("./m", "two", "second"), ("./tax", "=", "tax")} == set(found["imports"])
    exported = {s["name"] for s in found["syms"] if s["exported"]}
    assert exported == {"price", "hidden", "round", "floor"}
    assert "tax" not in {s["name"] for s in found["syms"]} and "app" in {s["name"] for s in found["syms"]}
    assert extract("a.js", b"function price() {}\nmodule.exports = price;")["default"] == "price"
