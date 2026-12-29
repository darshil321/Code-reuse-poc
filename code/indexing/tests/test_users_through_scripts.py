"""Who uses a function, through every kind of import."""

import pickle
import sqlite3

from settings import conf
from testing.indexing import index_repo
from testing.repos import make_repo, run_git

SHORTCUTS = {
    "package.json": '{"name": "web"}',
    "tsconfig.json": '{\n  // written by the framework\n  "compilerOptions": {"paths": {"@/*": ["./src/*"]}},\n}',
    "src/lib/price.ts": "export function formatPrice(n: number) { return n.toFixed(2); }\n",
    "src/ui/Card/Card.tsx": "const Card = () => null;\nexport default memo(Card);\n",
    "src/ui/Card/index.ts": "export { default } from './Card';\n",
    "src/ui/index.ts": "export { default as Card } from '@/ui/Card';\nexport * from '@/lib/price';\n",
    "src/app/page.tsx": "import { formatPrice } from '@/lib/price';\nimport ProductCard from '@/ui/Card';\n"
    "export function Page() { return <ProductCard title={formatPrice(1)} />; }\n",
    "src/app/cart.tsx": "import { Card, formatPrice } from '@/ui';\nexport function Cart() { return <Card title={formatPrice(2)} />; }\n",
    "old/tax.js": "function tax(n) { return n; }\nmodule.exports = tax;\n",
    "old/round.js": "exports.round = (n) => Math.round(n);\n",
    "old/bill.js": "const tax = require('./tax');\nconst math = require('./round');\nfunction bill(n) { return math.round(tax(n)); }\nmodule.exports = { bill };\n",
}


def test_users_are_counted_through_shortcuts_defaults_and_require(own_home, tmp_path):
    index_repo(make_repo(tmp_path / "web", SHORTCUTS), "web")
    with sqlite3.connect(conf.db("web")) as connection:
        users = dict(connection.execute("select name,users from symbol"))
        calls = set(
            connection.execute(
                "select a.name,b.name,e.confidence from edge e join symbol a on a.id=e.src_symbol join symbol b on b.id=e.dst_symbol where e.kind='calls'"
            )
        )
    assert {name: users[name] for name in ("formatPrice", "Card", "tax", "round")} == {
        "formatPrice": 2,
        "Card": 2,
        "tax": 1,
        "round": 1,
    }
    assert {
        ("Page", "formatPrice", "resolved"),
        ("Page", "Card", "resolved"),
        ("Cart", "Card", "resolved"),
        ("bill", "tax", "resolved"),
        ("bill", "round", "resolved"),
    } <= calls


def test_a_config_kept_in_another_repo_does_not_stop_the_index(own_home, tmp_path):
    """A submodule is a link to a commit of another repo: there is nothing to read behind it."""
    root = make_repo(
        tmp_path / "web",
        {**SHORTCUTS, "tsconfig.json": '{"extends": "./shared", "compilerOptions": {"paths": {"@/*": ["./src/*"]}}}'},
    )
    run_git(root, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},shared")
    run_git(root, "commit", "-qm", "submodule")
    index_repo(root, "web")
    with sqlite3.connect(conf.db("web")) as connection:
        assert connection.execute("select users from symbol where name='formatPrice'").fetchone() == (2,)
    with open(conf.scan("web"), "rb") as handle:
        assert "shared" not in dict(pickle.load(handle)["allpaths"])
