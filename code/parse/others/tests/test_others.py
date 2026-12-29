"""What is taken from Go, Python and Java files."""

import pytest

from parse.extract import extract

# fmt: off
SAMPLES = {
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
# fmt: on


@pytest.mark.parametrize("path", SAMPLES)
def test_symbols(path):
    source, expected = SAMPLES[path]
    found = extract(path, source.encode())
    assert expected <= {(symbol["name"], symbol["kind"], symbol["exported"]) for symbol in found["syms"]}
    assert found["calls"] and found["imports"]


def test_python_docs_and_imports():
    found = extract("a.py", SAMPLES["a.py"][0].encode())
    assert next(s for s in found["syms"] if s["name"] == "hello")["doc"] == "Says hi."
    assert (".m", "one", "two") in found["imports"]


def test_other_files_are_left_alone():
    assert extract("a.zig", b"fn main() {}") is None
