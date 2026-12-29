"""What a script shares, in the new way and in the old one."""

import pytest

from parse.extract import extract


@pytest.mark.parametrize(
    "source, default",
    [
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
    ],
)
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
