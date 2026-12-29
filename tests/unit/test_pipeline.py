import pickle
import sqlite3
import subprocess
import threading

import numpy as np
import pytest
from conftest import FILES, FakeEmbedder, add, git, make_repo, write

TIMEOUT = "src/async/withTimeout.ts#withTimeout"
PRICE = "src/money/formatPrice.ts#formatPrice"


def symbols(results):
    return [result["symbol"] for result in results]


def test_finds_by_agent_terms(finder):
    found = finder.find("shop", "checkout must not hang", names=["promiseWithDeadline", "withTimeout"],
                        phrases=["stop waiting for a promise after a deadline"],
                        draft="Promise.race([promise, new Promise((_, reject) => setTimeout(reject, ms))])")
    assert symbols(found)[0] == TIMEOUT
    assert found[0]["match"] == "strong" and all(result["match"] is None for result in found[1:])


def test_finds_by_the_request_alone_but_never_calls_it_strong(finder):
    found = finder.find("shop", "stop waiting for a promise after a deadline")
    assert symbols(found)[0] == TIMEOUT and found[0]["match"] == "weak"


def test_describes_a_result(finder):
    result = finder.find("shop", "format price", file="src/cart/other.ts", names=["formatPrice"])[0]
    assert result["symbol"] == PRICE and result["used_by_files"] == 2 and result["exported"]
    assert result["example_call"].startswith("src/cart/") and result["package"] == "shop"


def test_hidden_functions_and_other_languages_stay_out(finder):
    found = finder.find("shop", "format price", file="a.ts", names=["formatPrice", "makeSlug"], hide=[PRICE.split("#")])
    assert PRICE not in symbols(found) and not any("slug" in symbol for symbol in symbols(found))
    assert "tools/slug.py#make_slug" in symbols(finder.find("shop", "slug", file="a.py", names=["make_slug"]))


def test_a_question_that_matches_nothing(finder):
    assert finder.find("shop", "zzz", file="x.java", names=["qqq"]) == []


def test_blank_terms_count_as_no_terms(finder):
    assert finder.find("shop", "deadline promise", names=[" "], phrases=[""]) == finder.find("shop", "deadline promise")


def test_reranker_can_change_the_order(shop):
    from finder import Finder

    class LikesPrices:
        def score(self, request, passages, patience):
            return np.array([float("formatPrice.ts" in passage.splitlines()[0]) for passage in passages])

    question = {"repo": "shop", "todo": "promise deadline price"}
    assert symbols(Finder(FakeEmbedder()).find(**question))[0] != PRICE
    assert symbols(Finder(FakeEmbedder(), LikesPrices()).find(**question))[0] == PRICE


def test_near_copy_sees_a_renamed_function(finder):
    copy = FILES["src/async/withTimeout.ts"].replace("withTimeout", "raceDeadline")
    share, symbol = finder.near_copy("shop", copy, "typescript")[0]
    assert symbol == TIMEOUT and share > 0.8
    assert finder.near_copy("shop", "x", "typescript") == []


def test_show_reads_the_indexed_commit_not_the_edited_file(shop, finder):
    root, _ = shop
    path = root / "src/async/withTimeout.ts"
    before = path.read_text()
    try:
        path.write_text("// a new first line\n" * 5 + before)
        code = finder.show("shop", TIMEOUT)[0]["code"]
    finally:
        path.write_text(before)
    assert code.startswith("export async function withTimeout") and code.endswith("}")
    assert finder.show("shop", "no/such.ts#thing") == []


def test_an_unknown_repo_is_refused_before_it_becomes_a_path(finder):
    import conf

    with pytest.raises(conf.UnknownRepo, match="graph.py add"):
        finder.find("../../etc", "x")


def test_status_counts_commits_made_since(shop, finder):
    root, _ = shop
    assert finder.status("shop")["commits_behind"] == 0
    git(root, "commit", "-q", "--allow-empty", "-m", "later")
    try:
        assert finder.status("shop")["commits_behind"] == 1
    finally:
        git(root, "reset", "-q", "--soft", "HEAD~1")


def test_vectors_of_another_run_are_refused(finder, tmp_path):
    from project import IndexOutdated, load_arrays, word_arrays

    index = finder.index("shop")
    stored = {
        **word_arrays([{**row, "idents": ""} for row in index.rows]), "ids": np.array([row["id"] for row in index.rows]),
        "about": np.zeros((len(index.rows), 2)), "code": np.zeros((len(index.rows), 2)),
    }
    with pytest.raises(IndexOutdated, match="missing"):
        load_arrays(str(tmp_path / "none.npz"), index.rows, FakeEmbedder.name, "run1")
    np.savez(tmp_path / "v.npz", build="run1", model=FakeEmbedder.name, **stored)
    assert load_arrays(str(tmp_path / "v.npz"), index.rows, FakeEmbedder.name, "run1")["about"].shape == (len(index.rows), 2)
    for rows, model, run in ((index.rows, FakeEmbedder.name, "run2"), (index.rows, "other", "run1"), (index.rows[1:], FakeEmbedder.name, "run1")):
        with pytest.raises(IndexOutdated, match="does not belong"):
            load_arrays(str(tmp_path / "v.npz"), rows, model, run)


def test_an_index_of_the_old_version_is_refused(shop, monkeypatch):
    import project

    monkeypatch.setattr(project, "SCHEMA_VERSION", 99)
    with pytest.raises(project.IndexOutdated, match="graph.py add"):
        project.Project("shop", FakeEmbedder.name)


@pytest.mark.parametrize("failing", ["scan.py", "build_db.py", "build_vectors.py"])
def test_a_failed_reindex_keeps_the_old_index(own_home, tmp_path, failing):
    from finder import Finder

    root = make_repo(tmp_path / "repo", {"a.ts": "export function loadOrders() {\n  return 1;\n}\n"})
    add(root, "r")
    write(root, {"a.ts": "export function retryPayment() {\n  return 2;\n}\n"})
    git(root, "commit", "-qam", "second")
    with pytest.raises(subprocess.CalledProcessError):
        add(root, "r", failing=failing)
    assert symbols(Finder(FakeEmbedder()).find("r", "load orders")) == ["a.ts#loadOrders"]
    assert not list(own_home.rglob("*.part*"))
    add(root, "r")
    assert symbols(Finder(FakeEmbedder()).find("r", "retry payment")) == ["a.ts#retryPayment"]


def test_a_first_index_that_fails_leaves_no_trace(own_home, tmp_path):
    import conf

    root = make_repo(tmp_path / "repo", {"a.ts": "export function a() {}\n"})
    with pytest.raises(subprocess.CalledProcessError):
        add(root, "r", failing="build_db.py")
    assert conf.load()["roots"] == {} and conf.load()["preload"] == []


def test_a_second_repo_with_the_same_folder_name_needs_its_own_name(own_home, tmp_path):
    import conf

    first, second = (make_repo(tmp_path / side / "backend", {"a.ts": f"export function {side}() {{}}\n"}) for side in ("x", "y"))
    add(first)
    with pytest.raises(SystemExit, match="already stands for"):
        add(second)
    add(second, "backend2")
    assert conf.load()["roots"] == {"backend": str(first.resolve()), "backend2": str(second.resolve())}


def test_in_house_vendor_code_is_indexed_and_the_rest_is_not(own_home, tmp_path):
    function = "package {0}\n\n// {1} reads a list.\nfunc {1}(s string) string {{\n\treturn s\n}}\n"
    add(make_repo(tmp_path / "repo", {
        "go.mod": "module k8s.io/kubernetes\n",
        "vendor/k8s.io/utils/cpuset/cpuset.go": function.format("cpuset", "Parse"),
        "vendor/github.com/other/lib/lib.go": function.format("lib", "Foreign"),
        "pkg/a/a.go": 'package a\n\nimport "k8s.io/utils/cpuset"\n\nfunc Use() string {\n\treturn cpuset.Parse("1")\n}\n',
    }), "kube")
    rows = dict(sqlite3.connect(own_home / "dbs/kube.db").execute("select name,users from symbol"))
    assert rows == {"Parse": 1, "Use": 0}


def test_names_made_of_stop_words_are_told_apart(own_home, tmp_path):
    from finder import Finder

    names = ["isString", "isNumber", "isNull", "toString"]
    add(make_repo(tmp_path / "repo", {"guards.ts": "".join(f"export function {name}(x: any) {{\n  return x;\n}}\n" for name in names)}), "g")
    finder = Finder(FakeEmbedder())
    for name in names:
        assert symbols(finder.find("g", "guard", names=[name]))[0] == f"guards.ts#{name}"


def test_unusual_line_ends_do_not_shift_the_code(own_home, tmp_path):
    from finder import Finder

    text = "export const s = 'a\u2028b\u2028c\x0c';\r\n\r\nexport function after(x: number) {\r\n  return x + 1;\r\n}\r\n"
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.ts").write_bytes(text.encode())
    add(make_repo(root, {}), "r")
    assert Finder(FakeEmbedder()).show("r", "a.ts#after")[0]["code"] == "export function after(x: number) {\n  return x + 1;\n}"


def test_threads_do_not_mix_up_their_example_calls(finder):
    from finder import example_call

    index = finder.index("shop")
    shop = index.projects["shop"]
    expected = {row["id"]: example_call(shop, row["id"], "") for row in index.rows}
    assert len(set(expected.values())) > 1
    wrong = []

    def ask():
        for _ in range(300):
            for symbol, call in expected.items():
                try:
                    if example_call(shop, symbol, "") != call:
                        wrong.append(symbol)
                except Exception as problem:
                    wrong.append(problem)

    threads = [threading.Thread(target=ask) for _ in range(6)]
    [thread.start() for thread in threads], [thread.join() for thread in threads]
    assert wrong == []


@pytest.mark.parametrize("name", ["../up", "a/b", "-x", ".."])
def test_a_repo_name_cannot_leave_the_folder(shop, name):
    with pytest.raises(SystemExit, match="cannot be used"):
        add(shop[0], name)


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
    import conf

    add(make_repo(tmp_path / "web", SHORTCUTS), "web")
    with sqlite3.connect(conf.db("web")) as connection:
        users = dict(connection.execute("select name,users from symbol"))
        calls = set(connection.execute(
            "select a.name,b.name,e.confidence from edge e join symbol a on a.id=e.src_symbol join symbol b on b.id=e.dst_symbol where e.kind='calls'"))
    assert {name: users[name] for name in ("formatPrice", "Card", "tax", "round")} == {"formatPrice": 2, "Card": 2, "tax": 1, "round": 1}
    assert {("Page", "formatPrice", "resolved"), ("Page", "Card", "resolved"), ("Cart", "Card", "resolved"),
            ("bill", "tax", "resolved"), ("bill", "round", "resolved")} <= calls


def test_a_config_kept_in_another_repo_does_not_stop_the_index(own_home, tmp_path):
    """A submodule is a link to a commit of another repo: there is nothing to read behind it."""
    import conf

    root = make_repo(tmp_path / "web", {**SHORTCUTS, "tsconfig.json": '{"extends": "./shared", "compilerOptions": {"paths": {"@/*": ["./src/*"]}}}'})
    git(root, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},shared")
    git(root, "commit", "-qm", "submodule")
    add(root, "web")
    with sqlite3.connect(conf.db("web")) as connection:
        assert connection.execute("select users from symbol where name='formatPrice'").fetchone() == (2,)
    with open(conf.scan("web"), "rb") as handle:
        assert "shared" not in dict(pickle.load(handle)["allpaths"])


def test_users_go_to_the_real_package_not_to_an_example_of_the_same_name(own_home, tmp_path):
    import conf

    ui = {f"{folder}/{file}": text for folder in ("packages/ui", "examples/ui") for file, text in (
        ("package.json", '{"name": "@acme/ui", "main": "index.ts"}'), ("index.ts", "export function button() { return 1; }\n"))}
    add(make_repo(tmp_path / "web", {**ui, "app/page.ts": "import { button } from '@acme/ui';\nexport const page = () => button();\n"}), "web")
    with sqlite3.connect(conf.db("web")) as connection:
        users = dict(connection.execute("select path,users from symbol where name='button'"))
    assert users == {"packages/ui/index.ts": 1, "examples/ui/index.ts": 0}


def test_a_stand_in_for_react_gets_no_users(own_home, tmp_path):
    import conf

    files = {"package.json": '{"name": "web", "dependencies": {"react": "^19.0.0"}}', "test/fixtures/react/package.json": '{"name": "react"}',
             "test/fixtures/react/index.js": "exports.useState = function () {};\n", "src/c.tsx": "import { useState } from 'react';\nexport const Counter = () => useState(0);\n"}
    add(make_repo(tmp_path / "web", files), "web")
    with sqlite3.connect(conf.db("web")) as connection:
        assert connection.execute("select users from symbol where name='useState'").fetchall() == [(0,)]


def test_a_busy_reranker_costs_order_not_the_answer(shop):
    from finder import Finder

    class Busy:
        def score(self, request, passages, patience):
            return None

    found = Finder(embedder=FakeEmbedder(), reranker=Busy()).find("shop", "format an amount", names=["formatPrice"])
    assert symbols(found)[0] == PRICE
