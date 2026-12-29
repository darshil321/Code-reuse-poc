"""What is taken from a script."""

from parse.extract import extract

SOURCE = """import def, { one as two } from './m';
import * as all from 'pkg';
export { x as y } from './z';
/** Says hi. */
export const hello = (name: string) => two(name);
class Hidden { run() { return this.go(); } private go() {} static make = () => new Hidden(); }
const later = memo(hello);
export { Hidden };
export default function () { return <any>all.thing(); }
"""


def test_functions_and_classes():
    found = extract("a.ts", SOURCE.encode())
    expected = {
        ("hello", "function", True),
        ("Hidden", "class", True),
        ("run", "method", False),
        ("later", "value_fn", False),
    }
    assert expected <= {(symbol["name"], symbol["kind"], symbol["exported"]) for symbol in found["syms"]}
    assert found["calls"]


def test_docs_and_imports():
    found = extract("a.ts", SOURCE.encode())
    assert next(symbol for symbol in found["syms"] if symbol["name"] == "hello")["doc"] == "Says hi."
    assert ("./m", "one", "two") in found["imports"] and ("pkg", "*", "all") in found["imports"]
    assert ("./z", [("x", "y")]) in found["reexports"]
